"""Confirmed transactions -> the profile the Scenario agent reads (Agents/02 Scenario Agent/docs/profile_schema.md).
All arithmetic is plain code. Names, account numbers and payees are left out."""
import re
from collections import Counter
from datetime import date

from . import config as C


def _months(start, end):
    a, b = date.fromisoformat(start), date.fromisoformat(end)
    return (b.year - a.year) * 12 + b.month - a.month + 1


def _clean_name(desc):
    parts = [p.strip() for p in re.split(r"[/]", desc) if p.strip()]
    keep = [p for p in parts if not re.fullmatch(r"(ACH|NEFT|IMPS|RTGS|UPI|NACH|SIP|EMI|SAL|PAYROLL|CARD)", p, re.I)]
    return (keep[0] if keep else desc)[:60]


def build(header: dict, lines: list, goals: list | None = None, language="en", problems=()):
    dates = sorted(l["date"] for l in lines)
    start = header.get("period_start") or (dates[0] if dates else date.today().isoformat())
    end = header.get("period_end") or (dates[-1] if dates else start)
    months = max(1, _months(start, end))
    tot = Counter()
    for l in lines:
        tot[l["category"]] += abs(l["amount"])
    per = lambda c: round(tot[c] / months, 2)

    emis = sorted({_clean_name(l["description"]) for l in lines if l["category"] == "emi"})
    sips = sorted((l for l in lines if l["category"] == "sip"), key=lambda l: l["date"])
    if not sips:
        sip = {"status": "none", "monthly": 0}
    else:
        recent = (date.fromisoformat(end) - date.fromisoformat(sips[-1]["date"])).days <= 45
        last_month = sips[-1]["date"][:7]
        sip = {"status": "active" if recent else "paused",
               "monthly": round(sum(abs(l["amount"]) for l in sips if l["date"][:7] == last_month), 2)}
    salaries = [l for l in lines if l["category"] == "salary"]
    employer = Counter(_clean_name(l["description"]) for l in salaries).most_common(1)

    closing = header.get("closing_balance")
    if closing is None:
        bal = [l["balance"] for l in sorted(lines, key=lambda l: l["date"]) if l.get("balance") is not None]
        closing = bal[-1] if bal else (header.get("opening_balance") or 0) + sum(l["amount"] for l in lines)
    flags = ["balance_mismatch"] if problems else []
    if header.get("statement_type") == "credit_card":
        flags.append("credit_card_statement")
        closing = 0                                   # amount due is not money in the bank
    if closing < 0:
        flags.append("negative_balance")
    if (header.get("currency") or "INR") != "INR":
        flags.append("currency_not_inr")

    spend = {c: per(c) for c in C.SPEND}
    outflow = sum(spend.values()) + per("rent") + per("emi") + per("family") + per("credit_card_bill")
    return {
        "case_id": "upload",
        "period": {"start": start[:7], "end": end[:7], "months": months},
        "flags": flags,
        "reconciles": not problems,
        "balances": {"opening": header.get("opening_balance") or 0, "closing": round(max(closing, 0), 2)},
        "income": {"salary_monthly": per("salary"), "salary_employer": employer[0][0] if employer else "",
                   "other_income_monthly": per("other_income")},
        "fixed": {"rent_monthly": per("rent"), "emi_count": len(emis), "emi_monthly_total": per("emi"),
                  "emi_details": ", ".join(emis), "family_monthly_total": per("family"),
                  "credit_card_bill_monthly": per("credit_card_bill")},
        "spending": {"monthly_total": round(sum(spend.values()), 2), "by_category": spend},
        "sip": sip,
        "investments": {"mf_total_value": 0, "holdings_count": 0},
        "goals": goals or [{"name": "Emergency fund (6 months of expenses)",
                            "target_amount": round(outflow * 6, -3),
                            "target_date": f"{int(end[:4]) + 1}-{end[5:7]}"}],
        "question": "",
        "language": "hi" if language == "hi" else "en",
    }
