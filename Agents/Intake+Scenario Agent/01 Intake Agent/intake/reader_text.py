"""Reader A: deterministic reading of a statement's text, no AI.

Used only when Claude can't be reached: reads the PDF's own text layer (scans need Claude).
"""
import io
import re
from datetime import date

import pypdf

from .config import CREDIT_RULES


class PasswordRequired(Exception):
    pass


class WrongPassword(Exception):
    pass


def open_pdf(data: bytes, password: str | None = None):
    """Returns (decrypted PDF bytes, layout text of all pages). Text is "" for a scanned PDF."""
    reader = pypdf.PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        if not password:
            raise PasswordRequired()
        if not reader.decrypt(password):
            raise WrongPassword()
        out = io.BytesIO()
        writer = pypdf.PdfWriter(clone_from=reader)
        writer.write(out)
        data = out.getvalue()
    text = "\n".join((p.extract_text(extraction_mode="layout") or "") for p in reader.pages)
    return data, text if re.search(r"\d", text) else ""


# ---------- parsing ----------
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
                                      "nov", "dec"], 1)}
DATE = r"(?:\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|\d{1,2}[ -](?:%s)[a-z]*[ -,]*\d{2,4})" % "|".join(MONTHS)
DATE_RE = re.compile(DATE, re.I)
ROW_RE = re.compile(r"^\s*(%s)\s+(?:(%s)\s+)?(.*)$" % (DATE, DATE), re.I)
MONEY_RE = re.compile(
    r"(?<![\w.,@])([+-])?\s?(?:Rs\.?\s?|[A-Z]{3}\s|₹\s?|\$\s?|£\s?|€\s?)?((?:\d{1,3}(?:,\d{2,3})+|\d+)\.\d{2})(?![\d.])"
    r"(?:\s?(Dr|Cr)\b)?", re.I)
DRCR_RE = re.compile(r"(?<!\w)(Dr|Cr)(?!\w)", re.I)


def _money(s):
    return float(s.replace(",", ""))


def _parse_date(s, order):
    s = s.strip().replace(",", " ")
    m = re.match(r"(\d{1,2})[ -]([a-z]{3})[a-z]*[ -]+(\d{2,4})$", s, re.I)
    if m:
        d, mo, y = int(m[1]), MONTHS[m[2].lower()], int(m[3])
    else:
        a, b, y = (int(x) for x in re.split(r"[-/.]", s))
        d, mo = (b, a) if order == "mdy" else (a, b)
    y += 2000 if y < 100 else 0
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def _date_order(rows, currency):
    firsts, seconds = [], []
    for r in rows:
        parts = re.split(r"[-/.]", r)
        if len(parts) == 3 and all(p.isdigit() for p in parts):
            firsts.append(int(parts[0])); seconds.append(int(parts[1]))
    if any(x > 12 for x in firsts):
        return "dmy"
    if any(x > 12 for x in seconds) or currency == "USD":
        return "mdy"
    return "dmy"


def _header(lines):
    h = {"holder": None, "currency": None, "period_start": None, "period_end": None, "opening_balance": None,
         "closing_balance": None, "statement_type": "bank", "period_raw": None}
    for i, line in enumerate(lines):
        cols = re.split(r"\s{2,}", line.strip())
        for k, v in zip(cols, cols[1:]):
            if k.lower() == "account holder":
                h["holder"] = v
            elif k.lower() == "currency" and re.fullmatch(r"[A-Z]{3}", v):
                h["currency"] = v
            elif k.lower() == "statement period":
                h["period_raw"] = v
        if ROW_RE.match(line) is None and re.search(r"credit card statement|card number|total amount due", line, re.I):
            h["statement_type"] = "credit_card"
        low = line.lower()
        if ("opening balance" in low or "previous balance" in low) and h["opening_balance"] is None:
            heads = [c.lower() for c in re.split(r"\s{2,}", line.strip())]
            nxt = next((l for l in lines[i + 1:i + 4] if l.strip()), "")
            vals = re.split(r"\s{2,}", re.sub(r"\b(Rs\.?|[A-Z]{3})\s+(?=[\d+-])", r"\1 ", nxt.strip()))
            for k, v in zip(heads, vals):
                m = MONEY_RE.search(v)
                if not m:
                    continue
                x = _money(m[2]) * (-1 if (m[1] == "-" or (m[3] or "").lower() == "dr") else 1)
                if k in ("opening balance", "previous balance"):
                    h["opening_balance"] = x
                elif k in ("closing balance", "total amount due"):
                    h["closing_balance"] = x
    for line in lines:   # "Opening Balance: Rs. 12,000.00" with the figure on the label's own line
        low = line.lower()
        for key, labels in (("opening_balance", ("opening balance", "previous balance", "balance b/f", "balance brought forward")),
                            ("closing_balance", ("closing balance", "balance c/f", "balance carried forward"))):
            at = next((low.index(w) + len(w) for w in labels if w in low), None)
            if h[key] is not None or at is None or h["statement_type"] != "bank":
                continue
            m = MONEY_RE.search(re.sub(r"\b(Rs\.?|[A-Z]{3})\s+(?=[\d+-])", r"\1 ", line[at:]))
            if m and not re.search(r"balance", line[at:m.start() + at], re.I):
                h[key] = _money(m[2]) * (-1 if (m[1] == "-" or (m[3] or "").lower() == "dr") else 1)
    if h["currency"] is None:
        text = "\n".join(lines)
        h["currency"] = "USD" if "$" in text else "GBP" if "£" in text else "INR"
    return h


def _columns(line):
    """x-positions of the debit and credit headings if this is a table header with separate columns.
    Checked on every page: the positions shift from page to page."""
    low = line.lower()
    for d, c in (("debit", "credit"), ("withdrawals", "deposits"), ("withdrawal", "deposit")):
        if re.search(r"\b%s\b" % d, low) and re.search(r"\b%s\b" % c, low) and "balance" in low:
            end = lambda w: re.search(r"\b%s\b" % w, low).end()
            return end(d), end(c)
    return None


def _amount_tokens(rest):
    """Money tokens in the amount columns, not ones inside the description ("USD 9.99", "@83.10")."""
    found = list(MONEY_RE.finditer(rest))
    if "  " in rest.strip():   # layout text: columns are separated by 2+ spaces
        return [m for m in found if m.start() == 0 or rest[m.start() - 2:m.start()] == "  "]
    run = []                   # OCR text: only the run of money tokens at the end of the line
    for m in reversed(found):
        gap = rest[m.end():run[0].start()] if run else rest[m.end():]
        if DRCR_RE.sub("", gap).strip():
            break
        run.insert(0, m)
    return run


def _continues(line, row):
    """Is this line the rest of the row's narration? In layout text it starts exactly under the narration column
    and holds no amount, date or page furniture. Page footers and headers between are skipped, not joined."""
    body = line.strip()
    if not body or len(body) > 60 or MONEY_RE.search(body) or DATE_RE.search(body) or PAGE_RE.search(body):
        return False
    return len(line) - len(line.lstrip(" ")) == row[4]


PAGE_RE = re.compile(r"\bpage\s+\d+|\bof\s+\d+\s*$|statement|balance|narration|continued", re.I)


def parse(text: str) -> dict:
    """Statement text -> {"header": {...}, "transactions": [{date, description, amount, balance}]}.
    amount is signed: money in is positive, money out negative."""
    text = re.sub(r"(?<=\d)\.(?=\d{3}[.,]\d{2}(?!\d))", ",", text)   # OCR: "21.023.22" -> "21,023.22"
    lines = text.splitlines()
    h = _header(lines)
    cols, raw = None, []
    for line in lines:
        cols = _columns(line) or cols
        m = ROW_RE.match(line)
        if not m:
            if raw and _continues(line, raw[-1]):     # a narration wrapped onto the next line (or the next page)
                d = raw[-1][1]
                raw[-1] = (raw[-1][0], d + ("" if d.endswith("/") else " ") + line.strip()) + raw[-1][2:]
            continue
        rest_start = m.start(3)
        rest = m[3]
        money = _amount_tokens(rest)
        if not money:
            continue
        desc = rest[:money[0].start()]
        desc = re.sub(r"\s\d{6,}\s*$", "", desc.strip())            # ref / cheque numbers
        desc = re.sub(r"\s{2,}", " ", desc).strip().lstrip("=—–-_|~ ")      # OCR junk before the text
        if not desc or re.search(r"\bto\b", desc) and DATE_RE.search(desc):   # "Statement Period ... to ..."
            continue
        raw.append((m[1], desc, money, rest, rest_start, cols))
    order = _date_order([r[0] for r in raw], h["currency"])
    if h["period_raw"]:
        ds = DATE_RE.findall(h["period_raw"])
        if len(ds) == 2:
            a, b = _parse_date(ds[0], order), _parse_date(ds[1], order)
            h["period_start"], h["period_end"] = a and a.isoformat(), b and b.isoformat()
    del h["period_raw"]

    out, prev = [], h["opening_balance"] if h["statement_type"] == "bank" else None
    for ds, desc, money, rest, rest_start, cols in raw:
        d = _parse_date(ds, order)
        if not d:
            continue
        amt_m = money[0]
        amt = _money(amt_m[2])
        bal = None
        if len(money) >= 2:
            b = money[-1]
            bal = _money(b[2]) * (-1 if (b[1] == "-" or (b[3] or "").lower() == "dr") else 1)
        after = rest[amt_m.end():money[1].start()] if len(money) >= 2 else rest[amt_m.end():]
        drcr = (amt_m[3] or (DRCR_RE.search(after)[1] if DRCR_RE.search(after) else "")).lower()
        if amt_m[1]:
            sign = 1 if amt_m[1] == "+" else -1
        elif drcr:
            sign = 1 if drcr == "cr" else -1
        elif cols and len(money) >= 2:
            x = rest_start + amt_m.end()
            sign = -1 if abs(x - cols[0]) < abs(x - cols[1]) else 1
        elif prev is not None and bal is not None:
            sign = 1 if abs(prev + amt - bal) < abs(prev - amt - bal) else -1
        else:                       # no balance to check against: money in only if it reads like income
            sign = 1 if any(k in desc.upper() for _, ks in CREDIT_RULES for k in ks) else -1
        out.append({"date": d.isoformat(), "description": desc, "amount": round(sign * amt, 2),
                    "balance": bal})
        if bal is not None:
            prev = bal
    return {"header": h, "transactions": out}


def check_balances(header, txns):
    """Deterministic consistency checks. Returns a list of problems found (empty = reconciles)."""
    problems = []
    prev = header.get("opening_balance")
    bad_rows = 0
    for t in txns:
        if t.get("balance") is not None and prev is not None and abs(prev + t["amount"] - t["balance"]) > 0.05:
            bad_rows += 1
        if t.get("balance") is not None:
            prev = t["balance"]
    if bad_rows:
        problems.append(f"{bad_rows} running balance(s) don't follow from the line before")
    o, c = header.get("opening_balance"), header.get("closing_balance")
    if o is not None and c is not None and header.get("statement_type") == "bank":
        if abs(o + sum(t["amount"] for t in txns if not t.get("manual")) - c) > 0.05:   # lines the user added aren't on the statement
            problems.append("opening balance + transactions doesn't equal the closing balance")
    return problems
