"""Statement quality: does what we read add up to what the bank printed? Deterministic, no AI.

Status (one of):
- reconciled        opening + credits − debits = closing, and every printed running balance follows from the row before
- unreconciled      the figures don't add up: an amount was misread, a row is missing or duplicated
- incomplete        the opening or closing balance, or the statement period, could not be found, so the
                    statement can't be checked
- extraction_error  no transactions could be read
A draft is also `awaiting_confirmation` until the user confirms it (see pipeline.draft / snapshot.build).

Nothing here changes a transaction. Problems become questions the user answers; the statement's own running
balances are offered as evidence ("the balance went from X to Y, so this row is probably ₹Z").
"""
from datetime import date

TOL = 0.05   # paise rounding on printed figures


def _r(x):
    return round(x, 2)


def row_breaks(header, lines):
    """Rows whose printed running balance does not follow from the previous printed balance.
    Each: {line, expected_amount, read_amount, kind}. kind: sign (only the direction is wrong), amount (the
    figure was misread, or rows are missing just before this one: the balances alone can't tell which), or
    balance (this row's printed balance is off and the next row's cancels it: the amounts are fine, the printed
    balance was misprinted or edited)."""
    out, prev, last = [], header.get("opening_balance"), None   # last: previous balance-bearing row
    after = {}   # break line -> the balance row before it
    dup = {d["line"] for d in duplicates(lines)}
    for i, l in enumerate(lines):
        if l.get("manual") or i in dup:   # user-added lines aren't on the statement; a duplicate is reported once
            continue
        bal = l.get("balance")
        if bal is None:
            continue
        if prev is not None and abs(prev + l["amount"] - bal) > TOL:
            implied = _r(bal - prev)
            kind = "sign" if abs(implied + l["amount"]) <= TOL else "amount"
            out.append({"line": i, "expected_amount": implied, "read_amount": l["amount"], "kind": kind})
            after[i] = last
        prev, last = bal, i
    for a, b in zip(out, out[1:]):
        if after[b["line"]] == a["line"] and abs((a["expected_amount"] - a["read_amount"]) +
                                                  (b["expected_amount"] - b["read_amount"])) <= TOL:
            a["kind"] = b["kind"] = "balance"
    return out


def duplicates(lines):
    """Pairs of rows with the same date, amount, description and printed balance. A running balance can't stay
    the same after a non-zero transaction, so two identical rows with the same balance are one row read twice."""
    seen, out = {}, []
    for i, l in enumerate(lines):
        if l.get("manual") or l.get("balance") is None or not l["amount"]:
            continue
        key = (l["date"], round(l["amount"], 2), l["description"].strip().upper(), round(l["balance"], 2))
        if key in seen:
            out.append({"line": i, "duplicate_of": seen[key]})
        else:
            seen[key] = i
    return out


def assess(header, lines, pages=None):
    """Statement-level figures and a quality status. Lines the user added (`manual`) are reported but not
    part of the reconciliation, because they are not on the statement."""
    stmt = [l for l in lines if not l.get("manual")]
    credits = _r(sum(l["amount"] for l in stmt if l["amount"] > 0))
    debits = _r(-sum(l["amount"] for l in stmt if l["amount"] < 0))
    o, c = header.get("opening_balance"), header.get("closing_balance")
    is_card = header.get("statement_type") == "credit_card"
    source = "printed"   # where the opening and closing balances come from
    if not is_card and o is None and c is None and stmt and all(l.get("balance") is not None for l in stmt):
        # neither could be read (a layout we don't know, not a missing page: then one of them would still be
        # there): the first and last running balances pin them down. Only one missing stays "incomplete".
        o, c = _r(stmt[0]["balance"] - stmt[0]["amount"]), stmt[-1]["balance"]
        header, source = {**header, "opening_balance": o}, "running_balances"
    expected = None if o is None else _r(o + credits - debits)
    diff = None if (expected is None or c is None or is_card) else _r(c - expected)
    breaks, dups = row_breaks(header, lines), duplicates(lines)
    start, end = header.get("period_start"), header.get("period_end")
    issues = []
    if not stmt:
        status = "extraction_error"
        issues.append("No transactions could be read from this statement.")
    elif is_card:
        status = "reconciled" if not breaks and not dups else "unreconciled"
        issues.append("Credit card statement: it shows card spending, not your salary or bank balance.")
    elif o is None or c is None:
        status = "incomplete"
        missing = [n for n, v in (("opening balance", o), ("closing balance", c)) if v is None]
        issues.append(f"The {' and '.join(missing)} could not be found, so the statement can't be checked. "
                      "A page may be missing.")
    elif abs(diff) > TOL or breaks or dups:
        status = "unreconciled"
    else:
        status = "reconciled"
    if source == "running_balances":
        issues.append("The opening and closing balances weren't printed in a form FinSight could read, so they were "
                      "worked out from the statement's running balances.")
    if diff is not None and abs(diff) > TOL:
        issues.append(f"Opening balance + credits − debits = {expected:,.2f}, but the statement's closing balance "
                      f"is {c:,.2f} (a difference of {diff:,.2f}).")
    pair_open = False   # balance breaks come in pairs; report each pair once, on its first row
    for b in breaks:
        l = lines[b["line"]]
        if b["kind"] == "balance":
            pair_open = not pair_open
            if not pair_open:
                continue
            issues.append(f"{l['date']} “{l['description'][:40]}”: the printed balance on this row doesn't follow from "
                          "the rows around it, although the amounts do. It may have been misprinted or edited.")
            continue
        what = {"sign": "money in and out look swapped",
                "amount": "the amount looks misread, or a row is missing just before it"}[b["kind"]]
        issues.append(f"{l['date']} “{l['description'][:40]}”: read as {l['amount']:,.2f}, but the printed balances "
                      f"change by {b['expected_amount']:,.2f}; {what}.")
    for d in dups:
        l = lines[d["line"]]
        issues.append(f"{l['date']} “{l['description'][:40]}” {l['amount']:,.2f} appears twice with the same balance.")
    if not (start and end):
        issues.append("The statement period could not be found; it is taken from the first and last transaction.")
        if status == "reconciled":
            status = "incomplete"
    days = None
    s = start or min((l["date"] for l in stmt), default=None)
    e = end or max((l["date"] for l in stmt), default=None)
    if s and e:
        days = (date.fromisoformat(e) - date.fromisoformat(s)).days + 1
    return {
        "status": status,
        "opening_balance": o, "closing_balance": c, "balances_from": source, "total_credits": credits, "total_debits": debits,
        "expected_closing": expected, "difference": diff,
        "period_start": s, "period_end": e, "days": days, "pages": pages,
        "transactions": len(stmt), "added_by_user": len(lines) - len(stmt),
        "row_breaks": breaks, "duplicates": dups, "issues": issues,
    }


def questions(header, lines):
    """User questions for the problems found: a misread amount, a reversed sign, a duplicate row.
    The default always keeps what was read: FinSight never changes a figure to make the statement balance."""
    qs = []
    for b in row_breaks(header, lines):
        if b["kind"] == "balance":
            continue   # the amounts are consistent; there is nothing for the user to pick
        qs.append({"kind": "amount", "line": b["line"], "default": b["read_amount"],
                   "text": "The statement's running balance doesn't match this amount. Which is right? "
                           "(If a row is missing just before it, keep this one and add the missing line.)",
                   "options": [{"label": f"{b['expected_amount']:,.2f} (from the printed balances)", "value": b["expected_amount"]},
                               {"label": f"{b['read_amount']:,.2f} (as read)", "value": b["read_amount"]}]})
    for d in duplicates(lines):
        qs.append({"kind": "duplicate", "line": d["line"], "default": "keep",
                   "text": "This row appears twice with the same balance. Is it the same transaction read twice?",
                   "options": [{"label": "Yes, remove the copy", "value": "remove"}, {"label": "No, keep both", "value": "keep"}]})
    return qs
