"""Turn one case of the Intake test set into the profile JSON the Intake agent hands over.
Schema: docs/profile_schema.md."""
from collections import defaultdict
from functools import lru_cache

import openpyxl

from . import config as C

SPEND_CATEGORIES = ["food_delivery", "groceries", "dining", "shopping", "transport", "fuel", "bills_utilities",
                    "subscriptions", "health", "education", "cash_withdrawal", "other"]


@lru_cache(maxsize=None)
def _sheets(path=C.DATA_PATH):
    wb = openpyxl.load_workbook(path, read_only=True)
    out = {}
    for ws in wb:
        rows = list(ws.iter_rows(values_only=True))
        if ws.title == "README":
            continue
        head = rows[0]
        out[ws.title] = [dict(zip(head, r)) for r in rows[1:] if r[0] is not None]
    return out


def case_ids(path=C.DATA_PATH):
    return [r["case_id"] for r in _sheets(path)["Cases"]]


def _monthly_from_transactions(txns):
    """Per-month totals from the rows the statement actually shows; used when Monthly_Truth has no rows."""
    months = defaultdict(lambda: defaultdict(float))
    for t in txns:
        if not t["on_statement"]:
            continue
        m, typ = t["date"][:7], t["true_type"]
        key = {"other_income": "other_income", "cc_bill": "credit_card_bill_payments"}.get(typ)
        if key:
            months[m][key] += (t["credit"] or 0) if typ == "other_income" else (t["debit"] or 0)
        elif typ == "spend":
            months[m][t["true_category"]] += t["debit"] or 0
            months[m]["total_spending"] += t["debit"] or 0
    return [dict(v, month=k) for k, v in sorted(months.items())]


def load_profile(case_id, path=C.DATA_PATH):
    s = _sheets(path)
    case = next((r for r in s["Cases"] if r["case_id"] == case_id), None)
    if case is None:
        raise KeyError(f"unknown case {case_id}")
    monthly = [r for r in s["Monthly_Truth"] if r["case_id"] == case_id]
    if not monthly:
        monthly = _monthly_from_transactions([t for t in s["Transactions"] if t["case_id"] == case_id])
    n = len(monthly)
    avg = lambda k: round(sum(r.get(k) or 0 for r in monthly) / n, 2)
    goals = [r for r in s["Goals"] if r["case_id"] == case_id]
    holdings = [r for r in s["Investments"] if r["case_id"] == case_id]
    flags = [f for f in (case["flags"] or "").split(";") if f]

    return {
        "case_id": case_id,
        "period": {"start": monthly[0]["month"], "end": monthly[-1]["month"], "months": n},
        "flags": flags,
        "reconciles": bool(case["reconciles"]),
        "balances": {"opening": case["opening_balance"], "closing": case["closing_balance"]},
        "income": {
            "salary_monthly": case["salary_monthly"] or 0,
            "salary_employer": case["salary_employer"],
            "other_income_monthly": avg("other_income"),
        },
        "fixed": {
            "rent_monthly": case["rent_monthly"] or 0,
            "emi_count": case["emi_count"] or 0,
            "emi_monthly_total": case["emi_monthly_total"] or 0,
            "emi_details": case["emi_details"],
            "family_monthly_total": case["family_monthly_total"] or 0,
            "credit_card_bill_monthly": avg("credit_card_bill_payments"),
        },
        "spending": {
            "monthly_total": avg("total_spending"),
            "by_category": {c: avg(c) for c in SPEND_CATEGORIES},
        },
        "sip": {"status": case["sip_status"], "monthly": case["sip_monthly"] or 0},
        "investments": {
            "mf_total_value": case["mf_total_value"] or 0,
            # scheme names stay with Intake so later agents cannot repeat a fund name
            "holdings_count": len(holdings),
        },
        "goals": [{"name": g["goal"], "target_amount": g["target_amount"], "target_date": g["target_date"]}
                  for g in goals],
        "question": goals[0]["question"] if goals else None,
        "language": goals[0]["language"] if goals else "en",
    }


if __name__ == "__main__":  # python -m scenario.profile > public/profiles.json  (sample profiles for the site)
    import json
    print(json.dumps([load_profile(c) for c in case_ids()], ensure_ascii=False))
