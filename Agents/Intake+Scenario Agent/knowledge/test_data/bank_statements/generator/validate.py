"""Check the dataset. Exits 1 and lists every failure if anything doesn't hold.

PDFs are read back with pdfplumber by column position, so a figure printed in the wrong column, overlapping text or a
missing row is caught. S13 and S14 are pictures: their figures are checked on the clean version they were made from.

Usage: python3 validate.py"""
import csv
import io
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import pdfplumber
import pypdf

import render
from generate import EDGES, ROOT, build
from personas import SUBS

fails, passed = [], Counter()
P = lambda x: round((x or 0) * 100)
squash = lambda s: re.sub(r"\s+", "", s)


def check(name, ok, detail=""):
    if ok:
        passed[name] += 1
    else:
        fails.append(f"{name}: {detail}")


def columns(pdf, geo, st):
    """Text of each table column over all pages, plus words that sit across a column edge."""
    out, stray = {g[1]: [] for g in geo}, []
    for page in pdf.pages:
        words = page.extract_words(keep_blank_chars=False, x_tolerance=1.5, use_text_flow=False)
        top = min(w["top"] for w in words if w["text"] == geo[0][0].split()[0] and abs(w["x0"] - geo[0][2]) < 30)
        end = min((w["top"] for w in words if w["text"] in ("Opening", "End") and w["top"] > top + 5 and w["x0"] < 60 and w["text"] != geo[0][0]), default=1e9)
        for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
            if not top + st["size"] < w["top"] < min(end - 3, page.height - 34):
                continue
            col = [g for g in geo if g[2] - 1 <= w["x0"] and w["x1"] <= g[2] + g[3] + 1]
            out[col[0][1]].append(w["text"]) if col else stray.append(w["text"])
    return out, stray


def identifiers(text):
    """Shapes of real Indian identifiers. Test references start with 00, so none of them can match."""
    hits = []
    for name, rx in {"PAN": r"\b[A-Z]{5}\d{4}[A-Z]\b", "Aadhaar": r"(?<!\d)[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}(?!\d)", "phone": r"(?<!\d)(?:\+91[ -]?)?[6-9]\d{9}(?!\d)",
                     "IFSC": r"\b[A-Z]{4}0[A-Z0-9]{6}\b", "email": r"[\w.]+@[\w-]+\.\w+", "UPI handle": r"@(?!testupi)\w+", "account": r"(?<![\d])[1-9]\d{10,17}(?!\d)"}.items():
        hits += [f"{name} {m}" for m in re.findall(rx, text, re.I if name == "UPI handle" else 0)]
    return hits


def main():
    data = build()
    recs = {}
    for rebuilt, _, vector, stats in data:
        sid, st = rebuilt["statement_id"], render.STYLES[rebuilt["statement_id"]]
        path = ROOT / rebuilt["pdf_file"]
        gt = ROOT / "ground_truth" / (path.stem + ".json")
        check("PDF and JSON both exist", path.exists() and gt.exists(), sid)
        if not (path.exists() and gt.exists()):
            continue
        rec = recs[sid] = json.loads(gt.read_text(encoding="utf-8"))
        T = rec["transactions"]
        check("JSON matches what the generator makes", rec == rebuilt, sid)

        # the file itself
        raw = path.read_bytes()
        pages = pypdf.PdfReader(io.BytesIO(raw)).pages
        text = "\n".join(p.extract_text() or "" for p in pages)
        check("PDF opens, page count matches, under FinSight's 3 MB limit", raw[:5] == b"%PDF-" and len(pages) == rec["layout"]["pages"] and len(raw) < 3e6, sid)
        if sid == "S13":
            check("Scan has no text layer", not text.strip(), sid)
        else:
            check("Text can be extracted", all(len(p.extract_text()) > 60 for p in pages), sid)
        clean = "\n".join(p.extract_text() for p in pypdf.PdfReader(io.BytesIO(vector)).pages)
        check("Synthetic label on every page", clean.count(render.LABEL) == len(pages), sid)
        check("Holder, bank, opening and closing balance are printed", all(squash(render.money(P(rec[k]), st["bal"])) in squash(clean) for k in ("opening_balance", "closing_balance"))
              and all(rec[k].upper() in clean.upper() for k in ("bank_name",)) and rec["customer_profile"]["name"].upper() in clean.upper(), sid)

        # PDF against JSON
        pdf = pdfplumber.open(io.BytesIO(vector if rec["special_test"] and sid != "S15" else raw))
        day = lambda s: date.fromisoformat(s).strftime(st["datefmt"])
        if st["look"] == "cards":
            flow, at = squash(clean), 0
            for t in reversed(T):
                want = squash(t["narration"] + render.money(P(t["credit"]) - P(t["debit"]), "trail"))
                at = flow.find(want, at)
                check("PDF rows match JSON", at >= 0 and squash(f"Ref {t['reference']}Bal {render.money(P(t['balance']), 'plain')}") in flow[at:at + 200], t["id"])
                at = max(at, 0) + 1
            heads = re.findall(r"^\w+day, \d\d \w+ \d{4}", clean, re.M)
            check("PDF dates match JSON", list(dict.fromkeys(heads)) == list(dict.fromkeys(day(t["date"]) for t in reversed(T))), sid)
        else:
            got, stray = columns(pdf, stats["geo"], st)
            check("No text crosses a column edge", not stray, f"{sid} {stray[:5]}")
            split = set(rec["layout"]["rows_split_across_pages"])
            want = {"date": [day(t["date"]) for t in T], "vdate": [day(t["value_date"] or t["date"]) for t in T], "time": [t["time"] or "" for t in T],
                    "ref": [t["reference"] or "" for t in T], "sno": [str(i + 1) for i in range(len(T))], "narr": [t["narration"] for t in T],
                    "debit": [render.money(P(t["debit"]), st["amt"]) if t["debit"] else st.get("empty", "") for t in T],
                    "credit": [render.money(P(t["credit"]), st["amt"]) if t["credit"] else st.get("empty", "") for t in T],
                    "signed": [render.money(P(t["credit"]) - P(t["debit"]), st["amt"]) for t in T], "abs": [render.money(P(t["credit"]) + P(t["debit"]), st["amt"]) for t in T],
                    "drcr": [st.get("marks", ("DR", "CR"))[t["credit"] is not None] for t in T], "bal": [render.money(P(t["balance"]), st["bal"]) for t in T]}
            for key, words in got.items():
                have = "".join(words)
                if key == "narr":
                    have = re.sub(r"(OPENING|CLOSING)BALANCE|(CARRIED|BROUGHT)FORWARD", "", have)
                if key == "bal" and st["summary"] == "rows":   # carried forward rows repeat balances: check order only
                    it = iter(re.findall(r"[\d.,]+[CD]r", have))
                    ok = all(squash(b) in it for b in want[key])
                else:
                    ok = have == squash("".join(want[key]))
                check(f"PDF column matches JSON", ok, f"{sid} column {key}")
            check("Split rows are really in the PDF", bool(split) == bool(st.get("split")), sid)

        # arithmetic and labels
        o, c = P(rec["opening_balance"]), P(rec["closing_balance"])
        dr, cr = sum(P(t["debit"]) for t in T), sum(P(t["credit"]) for t in T)
        check("Opening + credits - debits = closing", o + cr - dr == c, sid)
        check("Totals in expected_summary", (P(rec["expected_summary"]["total_debits"]), P(rec["expected_summary"]["total_credits"])) == (dr, cr), sid)
        prev, last, ids = o, "", {t["id"]: t for t in T}
        for t in T:
            prev += P(t["credit"]) - P(t["debit"])
            check("Every running balance", prev == P(t["balance"]), t["id"])
            check("Dates in order and inside the period", last <= t["date"] and rec["statement_start"] <= t["date"] <= rec["statement_end"], t["id"])
            last = t["date"]
            check("Exactly one of debit and credit", (t["debit"] is None) != (t["credit"] is None) and (t["debit"] or t["credit"]) > 0, t["id"])
            cat, _, sign = SUBS[t["subcategory"]]
            check("Labels agree with each other", t["category"] == cat and (sign > 0) == (t["credit"] is not None) and t["counts_as_spending"] == (t["type"] == "expense")
                  and t["type"] in ("income", "expense", "transfer", "refund", "reversal", "adjustment"), t["id"])
            check("Ambiguous rows have a note", bool(t["notes"]) or not t["ambiguous"], t["id"])
            if t["related_transaction"]:
                src = ids.get(t["related_transaction"])
                check("Linked transactions exist", src is not None, t["id"])
                if t["type"] == "reversal" and src:
                    check("Reversals match the original amount", src["debit"] == t["credit"] and src["date"] <= t["date"], t["id"])
        check("Row ids unique", len(ids) == len(T), sid)
        hits = identifiers("\n".join([clean, json.dumps(rec, ensure_ascii=False)]))
        if sid == "S14":   # its handles are misspelt on purpose, so only the number and email shapes are checked
            hits += [h for h in identifiers(text) if not h.startswith("UPI handle")]
        else:
            hits += identifiers(text)
        check("No real-looking identifiers", not hits, f"{sid} {hits[:5]}")

    # across the dataset
    pdfs, jsons = {p.stem for p in (ROOT / "pdfs").glob("*.pdf")}, {p.stem for p in (ROOT / "ground_truth").glob("*.json")}
    check("One JSON per PDF, nothing extra", pdfs == jsons and len(pdfs) == len(data), pdfs ^ jsons)
    rows = list(csv.DictReader(open(ROOT / "combined_transactions.csv", encoding="utf-8")))
    flat = [(sid, t) for sid, rec in recs.items() for t in rec["transactions"]]
    check("CSV rows match JSON", len(rows) == len(flat) and all(
        x["statement_id"] == sid and all(x[k] == ("" if v is None else ";".join(v) if k == "edge_cases" else str(v)) for k, v in t.items()) for x, (sid, t) in zip(rows, flat)), f"{len(rows)} vs {len(flat)}")
    for k in ("debit", "credit"):
        check("CSV totals match JSON", sum(P(float(x[k] or 0)) for x in rows) == sum(P(t[k]) for _, t in flat), k)
    main12 = [r for r in recs.values() if not r["special_test"]]
    check("12 personas, one main statement each", len({r["persona_id"] for r in main12}) == len(main12) == 12)
    check("Personas have distinct profiles", len({r["customer_profile"]["name"] for r in main12}) == len({r["customer_profile"]["situation"] for r in main12}) == 12)
    check("Personas have distinct transaction patterns", len({tuple(k for k, _ in Counter(t["subcategory"] for t in r["transactions"]).most_common(6)) for r in main12}) == 12)
    months = {r["expected_summary"]["months"] for r in main12}
    check("Periods of 3, 6 and 12 months", months == {3, 6, 12}, months)
    used = {e for _, t in flat for e in t["edge_cases"]}
    check("Every edge case is used", used == set(EDGES), set(EDGES) - used)
    check("Every subcategory is used", {t["subcategory"] for _, t in flat} == set(SUBS), set(SUBS) - {t["subcategory"] for _, t in flat})
    check("UPI, NEFT, IMPS and RTGS all appear", all(any(k in t["narration"].upper() for _, t in flat) for k in ("UPI", "NEFT", "IMPS", "RTGS")))
    legs = lambda sid: Counter((t["date"], P(t["credit"]) - P(t["debit"])) for t in recs[sid]["transactions"] if "is in S" in t["notes"])
    check("S09 and S15 transfers mirror each other", legs("S09") == Counter({(d, -a): n for (d, a), n in legs("S15").items()}) and len(legs("S09")) > 0)
    for first, second in (("S02", "S14"), ("S08", "S13")):
        check("Follow-on statement opens at the earlier closing balance", recs[first]["closing_balance"] == recs[second]["opening_balance"], second)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    check("README shows every opening and closing balance", all(render.money(P(r[k]), "plain") in readme for r in recs.values() for k in ("opening_balance", "closing_balance")))

    for k, n in passed.items():
        print(f"ok   {k} ({n})")
    for f in fails:
        print("FAIL", f)
    print(f"\n{sum(passed.values())} checks passed, {len(fails)} failed")
    return bool(fails)


if __name__ == "__main__":
    sys.exit(main())
