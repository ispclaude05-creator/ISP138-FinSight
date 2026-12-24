"""Confirmed transactions -> the profile the Scenario agent reads (../02 Scenario Agent/docs/profile_schema.md).
All arithmetic is plain code. Names, account numbers and payees are left out."""
import re
from collections import Counter
from datetime import date, timedelta

from . import config as C
from . import quality as Q

DAYS_PER_MONTH = 365.25 / 12


def _months(start, end):
    """(months, method). Whole calendar months (1st to last day) count as that many months; any other span is
    days / 30.44, so a 10-day statement is not stretched to a month and 25 Sep - 5 Oct is not two months."""
    a, b = date.fromisoformat(start), date.fromisoformat(end)
    whole = a.day == 1 and (b + timedelta(days=1)).day == 1
    if whole:
        return (b.year - a.year) * 12 + b.month - a.month + 1, "calendar_months"
    return round(((b - a).days + 1) / DAYS_PER_MONTH, 2), "days_over_30.44"


def _clean_name(desc):
    parts = [p.strip() for p in re.split(r"[/]", desc) if p.strip()]
    keep = [p for p in parts if not re.fullmatch(r"(ACH|NEFT|IMPS|RTGS|UPI|NACH|SIP|EMI|SAL|PAYROLL|CARD|POS|BILLPAY|DR|CR)(\s(CR|DR|D|C))?"
                                                 r"|TESTN\d+|\d{5,}|XX\d*", p, re.I)]   # "NEFT CR/TESTN000/ORBITRON DEMO SOFTWARE/..."
    return (keep[0] if keep else desc)[:60]


def build(header: dict, lines: list, goals: list | None = None, language="en", problems=(), ef_saved=None):
    """ef_saved: emergency savings the user confirmed they hold (all accounts); None if not given."""
    dates = sorted(l["date"] for l in lines)
    start = header.get("period_start") or (dates[0] if dates else date.today().isoformat())
    end = header.get("period_end") or (dates[-1] if dates else start)
    months, method = _months(start, end)
    months = max(months, 0.03)   # a one-day statement still divides safely
    tot, one_off = Counter(), Counter()
    for l in lines:   # one-off lines are kept out of the monthly averages and listed separately
        (one_off if l.get("one_off") else tot)[l["category"]] += abs(l["amount"])
    paid_in = {}   # calendar months in which each category was paid
    for l in lines:
        if not l.get("one_off"):
            paid_in.setdefault(l["category"], set()).add(l["date"][:7])

    def per(c):
        """Monthly figure. Day-to-day spending and other income: total / months. Salary and fixed payments
        happen once a month, so a 10-day statement with one rent payment is one month's rent, not three:
        divide by the months they were paid in, but never by fewer than the whole months covered."""
        if c in C.RECURRING:
            return round(tot[c] / max(len(paid_in.get(c, ())), round(months), 1), 2)
        return round(tot[c] / months, 2)

    emis = sorted({_clean_name(l["description"]) for l in lines if l["category"] == "emi"})
    sips = sorted((l for l in lines if l["category"] == "sip"), key=lambda l: l["date"])
    if not sips:
        sip = {"status": "none", "monthly": 0}
    else:
        recent = (date.fromisoformat(end) - date.fromisoformat(sips[-1]["date"])).days <= 45
        last_month = sips[-1]["date"][:7]
        sip = {"status": "active" if recent else "paused",
               "monthly": round(sum(abs(l["amount"]) for l in sips if l["date"][:7] == last_month), 2)}
    salaries = [l for l in lines if l["category"] == "salary" and not l.get("one_off")]
    employer = Counter(_clean_name(l["description"]) for l in salaries).most_common(1)
    pay_months = Counter(l["date"][:7] for l in salaries)

    q = Q.assess(header, lines, header.get("pages"))
    closing = q["closing_balance"]   # printed, or worked out from the running balances
    if closing is None:
        bal = [l["balance"] for l in sorted(lines, key=lambda l: l["date"]) if l.get("balance") is not None]
        closing = bal[-1] if bal else (header.get("opening_balance") or 0) + sum(l["amount"] for l in lines)
    flags = ["balance_mismatch"] if problems else []
    if q["status"] == "incomplete":
        flags.append("statement_incomplete")
    if header.get("statement_type") == "credit_card":
        flags.append("credit_card_statement")
        closing = 0                                   # amount due is not money in the bank
    closing_actual = closing
    if closing < 0:
        flags.append("negative_balance")
    if (header.get("currency") or "INR") != "INR":
        flags.append("currency_not_inr")

    spend = {c: per(c) for c in C.SPEND}
    outflow = sum(spend.values()) + per("rent") + per("emi") + per("family") + per("credit_card_bill")

    notes = []   # limitations the user should see next to the numbers
    if method != "calendar_months":
        notes.append(f"The statement covers {q['days']} days, so monthly figures are the totals divided by {months}.")
    if any(n > 1 for n in pay_months.values()):
        notes.append("Salary was paid more than once in a month; the monthly salary is an average, please check it.")
    if tot["credit_card_bill"]:
        notes.append("Credit-card bills count as one outflow; what was bought on the card is not broken down.")
    if tot["cash_withdrawal"]:
        notes.append("Cash withdrawals count as spending. If you also added cash expenses by hand, they are counted twice.")
    if tot["refund"]:
        notes.append("Refunds are not counted as income, and are not subtracted from spending.")
    if tot["transfer"]:
        notes.append("Transfers between your own accounts and loan credits are not counted as income or spending.")
    if tot["reversed"] or one_off["reversed"]:
        notes.append("Failed payments and the reversals that returned them are left out: no money moved.")
    if sum(one_off.values()):
        notes.append("One-off items you marked are left out of the monthly figures.")
    unclear = sum(1 for l in lines if l.get("basis") == "guess")   # no rule and no AI reading: unknown, filed under Other
    inferred = sum(1 for l in lines if l.get("basis") == "ai")     # the AI reader's suggestion: inferred, not known
    return {
        "case_id": "upload",
        "period": {"start": start[:7], "end": end[:7], "months": months, "days": q["days"], "method": method,
                   "first_day": start, "last_day": end},
        "flags": flags,
        "reconciles": q["status"] == "reconciled" and not problems,
        "quality": {**{k: q[k] for k in ("status", "opening_balance", "closing_balance", "balances_from", "total_credits", "total_debits",
                                         "expected_closing", "difference", "days", "pages", "transactions",
                                         "added_by_user", "issues")},
                    "confirmed_by_user": True, "provisional": q["status"] != "reconciled",
                    "unclassified_lines": unclear, "inferred_lines": inferred,
                    "other_lines": sum(1 for l in lines if l.get("category") == "other")},   # the count the upload page's filter shows
        "notes": notes,
        "one_off": {"spending_total": round(sum(v for c, v in one_off.items() if c in C.SPEND), 2),
                    "income_total": round(one_off["salary"] + one_off["other_income"], 2),
                    "lines": sum(1 for l in lines if l.get("one_off"))},
        "balances": {"opening": q["opening_balance"] or 0, "closing": round(max(closing, 0), 2),
                     "closing_actual": round(closing_actual, 2), "overdrawn_by": round(max(-closing_actual, 0), 2)},
        "emergency_fund": {"amount": ef_saved, "source": "user" if ef_saved is not None else "not_confirmed"},
        "income": {"salary_monthly": per("salary"), "salary_employer": employer[0][0] if employer else "",
                   "other_income_monthly": per("other_income")},
        "fixed": {"rent_monthly": per("rent"), "emi_count": len(emis), "emi_monthly_total": per("emi"),
                  "emi_details": ", ".join(emis), "family_monthly_total": per("family"),
                  "credit_card_bill_monthly": per("credit_card_bill")},
        "spending": {"monthly_total": round(sum(spend.values()), 2), "by_category": spend},
        "sip": sip,
        "investments": {"mf_total_value": 0, "holdings_count": 0},
        # no goal list sent (no account): suggest an emergency fund; a list sent, even empty, is the user's own
        "goals": goals if goals is not None else [{"name": "Emergency fund (6 months of expenses)",
                            "target_amount": round(outflow * 6, -3),
                            "target_date": f"{int(end[:4]) + 1}-{end[5:7]}"}],
        "question": "",
        "language": "hi" if language == "hi" else "en",
    }
