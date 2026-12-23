"""Build the whole dataset: PDFs, ground-truth JSON, combined CSV, coverage matrix and the README tables.

Usage: python3 generate.py     (then: python3 validate.py)"""
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

import render
from personas import PERSONAS, statements

ROOT = Path(__file__).resolve().parent.parent
SLUG = {"S01": "young_salaried", "S02": "lives_with_parents", "S03": "freelancer_irregular", "S04": "multiple_incomes", "S05": "high_discretionary",
        "S06": "high_emi_overdraft", "S07": "saver_investor", "S08": "low_balance_gig", "S09": "own_account_transfers", "S10": "subscriptions_digital",
        "S11": "family_remittances", "S12": "mixed_refunds_cash", "S13": "OCR_scanned_low_balance_gig", "S14": "OCR_poor_quality_lives_with_parents",
        "S15": "OCR_unusual_format_second_account"}
SPECIAL = {"S13": "Special OCR test: scanned, image only, no text layer", "S14": "Special OCR test: poor photocopy with an error-filled text layer",
           "S15": "Special OCR test: unusual format, no table, newest first"}

# edge case -> what it means. Keys used in transactions[].edge_cases and in coverage_matrix.csv.
EDGES = {
    "duplicate_looking": "Same-looking payments that are separate purchases (S10 has one true double charge, later refunded)",
    "identical_amounts_different_dates": "Same amount and payee on different dates",
    "same_day_debit_credit": "Money in and out on the same day",
    "reversal": "Reversed transactions", "refund_linked": "Refunds linked to an earlier purchase", "partial_refund": "Refund smaller than the purchase",
    "failed_upi": "Failed UPI payment, then reversal", "own_transfer": "Transfers between the customer's own accounts",
    "own_transfer_lookalike": "Same surname, but not an own account", "credit_card_bill": "Card bill that could be read as new spending",
    "cash_withdrawal": "Cash withdrawals", "cash_deposit": "Cash deposits (income or own cash?)", "emi": "EMI payments",
    "loan_credit": "Loan money received", "salary_variation": "Salary with changing narration or a bonus", "irregular_income": "Irregular income",
    "reimbursement": "Work or insurance money returned", "missing_narration": "Blank or meaningless narration",
    "misleading_keyword": "A word in the narration points to the wrong category", "large_one_off": "Very large or yearly one-off amount",
    "zero_balance": "Balance exactly 0.00", "low_balance": "Balance under 500", "overdraft": "Negative balance or overdraft interest",
    "adjustment": "Bank correction or waived charge", "price_change": "Subscription price rise", "subscription_cancelled": "Subscription that stops",
    "midnight": "Within minutes of midnight", "month_boundary": "At a month boundary",
}
LAYOUT = {"multi_page": "More than one page", "wrapped_narration": "Narration wraps over lines", "row_split_across_pages": "One row continues on the next page",
          "carried_forward_rows": "Carried/brought forward rows (not transactions)", "separate_debit_credit_columns": "Separate debit and credit columns",
          "credit_column_before_debit": "Credit column printed before debit", "drcr_indicator": "One amount column with DR/CR", "signed_amounts": "Amounts with + or -",
          "value_date_column": "Value date next to transaction date", "days_without_transactions": "Days with no transactions",
          "busy_day_6_plus": "Six or more transactions on one day", "date_without_year": "Date column without a year", "newest_first": "Newest transaction first",
          "image_only": "No text layer", "noisy_text_layer": "Text layer with OCR errors"}


def r(paise):
    return round(paise / 100, 2)


def auto_edges(txns):
    """Tags that follow from the figures themselves."""
    same = defaultdict(list)
    signs = defaultdict(set)
    for t in txns:
        same[(re.sub(r"\d{6,}", "", t["narration"]), t["amount"])].append(t)
        signs[t["dt"].date()].add(t["amount"] > 0)
    for t in txns:
        group = same[(re.sub(r"\d{6,}", "", t["narration"]), t["amount"])]
        tags = {"identical_amounts_different_dates": len({x["dt"].date() for x in group}) > 1, "same_day_debit_credit": len(signs[t["dt"].date()]) == 2,
                "zero_balance": t["balance"] == 0, "low_balance": 0 <= t["balance"] < 50000, "overdraft": t["balance"] < 0}
        t["edge"] = sorted(set(t["edge"]) | {k for k, v in tags.items() if v})
        assert set(t["edge"]) <= set(EDGES), t["edge"]


def summary(a):
    """Expected figures for the snapshot, using FinSight's own definitions (salary per payday, one-offs left out)."""
    T, n = a.txns, 3 if a.sid == "S12" else len(a.months)
    amount = lambda f: r(sum(abs(t["amount"]) for t in T if f(t)))
    monthly = lambda *cats: round(amount(lambda t: t["category"] in cats and not t["one_off"] and t["type"] != "reversal") / n, 2)
    pay = [t["amount"] for t in T if t["subcategory"] == "salary"]
    last = max((t["dt"].strftime("%Y-%m") for t in T if t["category"] == "sip"), default=None)
    fixed = {"rent": monthly("rent"), "emi": monthly("emi"), "family": monthly("family"), "credit_card_bill": monthly("credit_card_bill"),
             "sip": amount(lambda t: t["category"] == "sip" and t["dt"].strftime("%Y-%m") == last)}
    income = {"salary_monthly": r(sum(pay) / len(pay)) if pay else 0, "other_income_monthly": monthly("other_income")}
    by = Counter()
    for t in T:
        if t["counts"]:
            by[t["category"]] -= t["amount"]
    groups = defaultdict(list)
    for t in T:
        if t["rec"]:
            groups[t["rec"]].append(t)
    day = [t for t in T if t["counts"] and not t["one_off"] and t["category"] not in ("rent", "emi", "family")]
    return {
        "months": n, "transaction_count": len(T), "total_debits": amount(lambda t: t["amount"] < 0), "total_credits": amount(lambda t: t["amount"] > 0),
        "income_total": amount(lambda t: t["type"] == "income"), "spending_total": amount(lambda t: t["counts"]),
        "spending_by_category": {k: r(v) for k, v in sorted(by.items())}, "refunds_total": amount(lambda t: t["type"] == "refund"),
        "own_account_and_non_spending_out": amount(lambda t: t["type"] == "transfer" and t["amount"] < 0),
        "monthly_excluding_one_offs": {**income, "fixed": fixed, "day_to_day_spending": r(-sum(t["amount"] for t in day) / n)},
        "left_after_fixed_monthly": round(sum(income.values()) - sum(fixed.values()), 2),
        "recurring": [{"id": k, "subcategory": v[0]["subcategory"], "count": len(v), "typical_amount": r(median(abs(t["amount"]) for t in v)),
                       "first": str(v[0]["dt"].date()), "last": str(v[-1]["dt"].date())} for k, v in sorted(groups.items()) if len(v) > 1]}


def build(write=True):
    """Returns [(json record, pdf bytes, clean vector pdf bytes, stats)]."""
    out = []
    for a, pid, bank, acct_type in statements():
        auto_edges(a.txns)
        sid, st, prof = a.sid, render.STYLES[a.sid], PERSONAS[pid]
        acct = f"TEST-XXXX-{ {'S13': '0801', 'S14': '0201', 'S15': '0902'}.get(sid, pid[1:] + '01') }"
        f = "%d %b %Y" if st["look"] == "cards" else st["datefmt"] if "y" in st["datefmt"].lower() else "%d %b %Y"
        meta = dict(sid=sid, bank=bank, name=prof["name"], acct=acct, type=acct_type, period=f"{a.start.strftime(f)} to {a.end.strftime(f)}", opening=a.opening,
                    closing=a.closing, debits=-sum(t["amount"] for t in a.txns if t["amount"] < 0), credits=sum(t["amount"] for t in a.txns if t["amount"] > 0))
        vector, stats = render.draw(sid, meta, a.txns)
        pdf = vector
        if sid in ("S13", "S14"):
            pdf, stats["ocr_errors"] = render.scan(vector, sid, rough=sid == "S14")
        keys = [c[1] for c in st["cols"]]
        per_day = Counter(t["dt"].date() for t in a.txns)
        layout = {"multi_page": stats["pages"] > 1, "wrapped_narration": stats["wrapped"], "row_split_across_pages": len(stats["split_rows"]),
                  "carried_forward_rows": bool(st.get("carry")), "separate_debit_credit_columns": "debit" in keys,
                  "credit_column_before_debit": "debit" in keys and keys.index("credit") < keys.index("debit"), "drcr_indicator": "drcr" in keys,
                  "signed_amounts": "signed" in keys or st["look"] == "cards", "value_date_column": "vdate" in keys,
                  "days_without_transactions": (a.end - a.start).days + 1 - len(per_day), "busy_day_6_plus": sum(n >= 6 for n in per_day.values()),
                  "date_without_year": "y" not in st["datefmt"].lower(), "newest_first": st["look"] == "cards", "image_only": sid == "S13", "noisy_text_layer": sid == "S14"}
        cards, timed = st["look"] == "cards", "time" in keys or st["look"] == "cards"
        rec = {
            "statement_id": sid, "pdf_file": f"pdfs/{sid}_{SLUG[sid]}.pdf", "synthetic": True, "label": render.LABEL, "special_test": SPECIAL.get(sid),
            "persona_id": pid, "customer_profile": {**prof, "fictional": True}, "bank_name": bank, "account_type": acct_type, "account_number_masked": acct, "currency": "INR",
            "statement_start": str(a.start), "statement_end": str(a.end), "opening_balance": r(a.opening), "closing_balance": r(a.closing),
            "layout": {"pages": stats["pages"], "print_order": "newest_first" if cards else "oldest_first", "date_example": a.txns[0]["dt"].strftime(st["datefmt"]),
                       "amount_example": render.money(a.txns[0]["amount"] if cards or "signed" in keys else abs(a.txns[0]["amount"]), st["amt"]),
                       "balance_example": render.money(a.txns[0]["balance"], st["bal"]), "rows_split_across_pages": stats["split_rows"],
                       **({"text_layer_words_with_ocr_errors": stats["ocr_errors"]} if sid == "S14" else {})},
            "expected_summary": summary(a), "layout_edge_cases": [k for k, v in layout.items() if v],
            "transactions": [{
                "id": t["id"], "date": str(t["dt"].date()), "time": t["dt"].strftime("%H:%M") if timed else None,
                "value_date": str(t["value_date"]) if "vdate" in keys else None, "narration": t["narration"], "reference": t["ref"] if "ref" in keys or cards else None,
                "debit": r(-t["amount"]) if t["amount"] < 0 else None, "credit": r(t["amount"]) if t["amount"] > 0 else None, "balance": r(t["balance"]),
                "category": t["category"], "subcategory": t["subcategory"], "type": t["type"], "counts_as_spending": t["counts"], "one_off": t["one_off"],
                "ambiguous": t["ambiguous"], "recurring_id": t["rec"], "related_transaction": t["link"], "edge_cases": t["edge"], "notes": t["note"]} for t in a.txns]}
        out.append((rec, pdf, vector, {**stats, "layout": layout}))
    return out


def table(rows):
    return "\n".join("| " + " | ".join(map(str, x)) + " |" for x in [rows[0], ["---"] * len(rows[0])] + rows[1:])


def main():
    data = build()
    for old in [*(ROOT / "pdfs").glob("*.pdf"), *(ROOT / "ground_truth").glob("*.json")]:
        old.unlink()
    for rec, pdf, _, _ in data:
        (ROOT / rec["pdf_file"]).write_bytes(pdf)
        (ROOT / "ground_truth" / (Path(rec["pdf_file"]).stem + ".json")).write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    recs = [d[0] for d in data]
    with open(ROOT / "combined_transactions.csv", "w", newline="", encoding="utf-8") as f:
        head = ["statement_id", "persona_id", "bank_name", *recs[0]["transactions"][0]]
        w = csv.DictWriter(f, head, lineterminator="\n")
        w.writeheader()
        for rec in recs:
            for t in rec["transactions"]:
                w.writerow({**{k: rec[k] for k in head[:3]}, **t, "edge_cases": ";".join(t["edge_cases"])})
    with open(ROOT / "coverage_matrix.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["group", "case", "description", *(x["statement_id"] for x in recs), "statements_covering"])
        def row(kind, key, text, vals):
            w.writerow([kind, key, text, *[int(v) or "" for v in vals], sum(bool(v) for v in vals)])
        for k, text in EDGES.items():
            row("transaction", k, text, [sum(k in t["edge_cases"] for t in x["transactions"]) for x in recs])
        for k, text in LAYOUT.items():
            row("layout", k, text, [d[3]["layout"][k] for d in data])
        for k in sorted({t["subcategory"] for x in recs for t in x["transactions"]}):
            row("subcategory", k, "Transactions of this kind", [sum(t["subcategory"] == k for t in x["transactions"]) for x in recs])
        for k in ("UPI", "NEFT", "IMPS", "RTGS"):
            row("channel", k, f"Narration mentions {k}", [sum(k in t["narration"].upper() for t in x["transactions"]) for x in recs])
    money = lambda v: render.money(round(v * 100), "plain")
    rows = [["ID", "Persona", "Bank", "Period", "Pages", "Rows", "Opening ₹", "Closing ₹", "Dates like"]]
    for x in recs:
        rows.append([f"[{x['statement_id']}]({x['pdf_file']})", f"{x['persona_id']} {x['customer_profile']['name']}", x["bank_name"], f"{x['statement_start']} to {x['statement_end']}",
                     x["layout"]["pages"], len(x["transactions"]), money(x["opening_balance"]), money(x["closing_balance"]), f"`{x['layout']['date_example']}`"])
    readme = ROOT / "README.md"
    if readme.exists():
        text = re.sub(r"(<!-- statements -->\n).*?(\n<!-- /statements -->)", lambda m: m[1] + table(rows) + m[2], readme.read_text(encoding="utf-8"), flags=re.S)
        readme.write_text(text, encoding="utf-8")
    print(f"{len(recs)} statements, {sum(len(x['transactions']) for x in recs)} transactions, "
          f"{sum(d[3]['pages'] for d in data)} pages, largest PDF {max(len(d[1]) for d in data) / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
