"""Questions about the confirmed transactions ("How much did I spend on food last month?").
Plain code over the lines the user confirmed in this browser tab; the lines are never stored on the server
(ADR-0008). Every result says which period it covers, what was left out and why.

Money rules, the same as the snapshot (snapshot.py):
- own-account transfers and loan credits are neither income nor spending;
- refunds are not income, and are not subtracted from spending;
- SIP and investments are saving, not spending;
- a line nobody could classify (basis "guess") is reported as unclassified, never as a confident category."""
import re
from collections import Counter, defaultdict
from datetime import date

from . import config as C

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december"]
# What people call a group of categories -> the categories. Checked longest phrase first.
GROUPS = {
    "food": ["food_delivery", "groceries", "dining"], "food delivery": ["food_delivery"], "groceries": ["groceries"],
    "grocery": ["groceries"], "eating out": ["dining"], "restaurants": ["dining"], "dining": ["dining"],
    "shopping": ["shopping"], "travel": ["transport"], "transport": ["transport"], "commute": ["transport"],
    "cabs": ["transport"], "fuel": ["fuel"], "petrol": ["fuel"], "bills": ["bills_utilities"],
    "utilities": ["bills_utilities"], "electricity": ["bills_utilities"], "subscriptions": ["subscriptions"],
    "subscription": ["subscriptions"], "health": ["health"], "medical": ["health"], "medicines": ["health"],
    "education": ["education"], "cash": ["cash_withdrawal"], "atm": ["cash_withdrawal"],
    "bank charges": ["bank_charges"], "charges": ["bank_charges"], "rent": ["rent"], "emi": ["emi"], "emis": ["emi"],
    "loan": ["emi"], "loans": ["emi"], "family": ["family"], "home": ["family"], "sip": ["sip"],
    "credit card": ["credit_card_bill"], "card bill": ["credit_card_bill"], "investments": ["investment", "sip"],
    "entertainment": ["subscriptions"],
}
FIXED = ["rent", "emi", "family", "credit_card_bill"]
SPENDING = FIXED + C.SPEND                       # money out that is spending (not saving, not a transfer)
SAVING = ["sip", "investment"]
INCOME = ["salary", "other_income"]


def _ym(d):
    return d[:7]


def label(ym):
    return f"{MONTHS[int(ym[5:]) - 1].title()} {ym[:4]}"


def nice(d):
    """A date for people: "2026-11-30" -> "30 Nov 2026". Data stays ISO; only shown text uses this."""
    x = date.fromisoformat(d)
    return f"{x.day} {MONTHS[x.month - 1][:3].title()} {x.year}"


def coverage(lines, stated=None):
    """Months with data, first and last day. stated: the statement's printed period ({first_day, last_day}); when it holds
    every transaction it is the coverage (a statement to 31 Oct covers 31 Oct even if the last payment was on the 29th)."""
    days = sorted(l["date"] for l in lines)
    if not days:
        return None
    a, b = (stated or {}).get("first_day"), (stated or {}).get("last_day")
    if not (a and b and a <= days[0] and days[-1] <= b):
        a, b = days[0], days[-1]
    return {"first_day": a, "last_day": b, "months": sorted({_ym(d) for d in days})}


def period(text, lines, today=None, stated=None):
    """The months a question is about: {months: [...], label, asked} or {unavailable: ...}.
    No period named: the whole statement."""
    cov = coverage(lines, stated)
    t = text.lower()
    today = today or date.today()
    asked = None
    if re.search(r"\blast month\b|\bprevious month\b|पिछले महीने", t):
        y, m = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
        asked = [f"{y}-{m:02d}"]
    elif re.search(r"\bthis month\b|इस महीने", t):
        asked = [f"{today.year}-{today.month:02d}"]
    else:
        for i, name in enumerate(MONTHS):
            if mt := re.search(rf"\b(?:{name}|{name[:3]})\b(?:\s*'?(\d{{2,4}}))?", t):
                yr = mt.group(1)
                yr = int(yr) + (2000 if yr and len(yr) == 2 else 0) if yr else None
                cands = [ym for ym in (cov or {}).get("months", []) if int(ym[5:]) == i + 1 and (yr is None or int(ym[:4]) == yr)]
                asked = cands[-1:] or [f"{yr or today.year}-{i + 1:02d}"]
                break
    if asked is None:
        return {"months": cov["months"] if cov else [], "label": f"{nice(cov['first_day'])} to {nice(cov['last_day'])}" if cov else "",
                "whole_statement": True}
    have = [ym for ym in asked if cov and ym in cov["months"]]
    if not have:
        return {"unavailable": asked, "label": label(asked[0]),
                "covered": f"{nice(cov['first_day'])} to {nice(cov['last_day'])}" if cov else None}
    last = date.fromisoformat(cov["last_day"])
    part = (cov["first_day"][:7] in have and not cov["first_day"].endswith("-01")) or (
        cov["last_day"][:7] in have and date.fromordinal(last.toordinal() + 1).day != 1)
    return {"months": have, "label": label(have[0]), "partial_month": part}


def _in(lines, months):
    return [l for l in lines if _ym(l["date"]) in months]


def _top(ls, n=5):
    return [{"date": l["date"], "description": l["description"][:60], "amount": round(abs(l["amount"]), 2),
             "category": l["category"]} for l in sorted(ls, key=lambda l: l["amount"])[:n]]


def spending(lines, months, cats=None, weekends=False, term=None):
    """Money out in the months: total, by category, the largest lines. cats: only these categories."""
    ls = [l for l in _in(lines, months) if l["amount"] < 0 and l["category"] in SPENDING and not l.get("one_off")]
    if cats:
        ls = [l for l in ls if l["category"] in cats]
    if term:
        ls = [l for l in ls if term.lower() in l["description"].lower()]
    if weekends:
        ls = [l for l in ls if date.fromisoformat(l["date"]).weekday() >= 5]
    by = Counter()
    for l in ls:
        by[l["category"]] += -l["amount"]
    all_out = [l for l in _in(lines, months) if l["amount"] < 0]
    left_out = Counter(l["category"] for l in all_out if l["category"] in ("transfer", "reversed", *SAVING) or l.get("one_off"))
    return {"total": round(sum(by.values()), 2), "count": len(ls),
            "by_category": {k: round(v, 2) for k, v in by.most_common()},
            "largest": _top(ls),
            "unclassified": {"count": sum(1 for l in ls if l.get("basis") == "guess"),
                             "total": round(sum(-l["amount"] for l in ls if l.get("basis") == "guess"), 2)},
            "not_counted": {"transfers": round(sum(-l["amount"] for l in all_out if l["category"] == "transfer"), 2),
                            "saving": round(sum(-l["amount"] for l in all_out if l["category"] in SAVING), 2),
                            "one_off": round(sum(-l["amount"] for l in all_out if l.get("one_off")), 2),
                            "lines": sum(left_out.values())}}


def income(lines, months):
    """Money in that is income. Refunds and own-account transfers are listed apart, never added."""
    ins = [l for l in _in(lines, months) if l["amount"] > 0]
    inc = [l for l in ins if l["category"] in INCOME]
    by = Counter()
    for l in inc:
        by[l["category"]] += l["amount"]
    return {"total": round(sum(by.values()), 2), "by_category": {k: round(v, 2) for k, v in by.items()},
            "salary_credits": [{"date": l["date"], "amount": l["amount"]} for l in inc if l["category"] == "salary"],
            "unclear": round(sum(l["amount"] for l in inc if l.get("basis") == "guess"), 2),
            "refunds": round(sum(l["amount"] for l in ins if l["category"] == "refund"), 2),
            "transfers_in": round(sum(l["amount"] for l in ins if l["category"] == "transfer"), 2)}


def _payee(desc):
    """A stable name for a payee: the description without channel prefixes, reference numbers and dates."""
    d = re.sub(r"\b(UPI|NEFT|IMPS|RTGS|ACH|NACH|POS|CARD|BILLPAY|ATM)\b", " ", desc.upper())
    d = re.sub(r"[^A-Z ]+", " ", d)
    return " ".join(w for w in d.split() if len(w) > 2)[:40] or desc[:40]


def recurring(lines):
    """Payments that repeat: the same payee once a month in two or more months at a similar amount (within 15%). With one
    month of data nothing can be shown to repeat; fixed-type payments are then listed as 'likely'."""
    cov = coverage(lines) or {"months": []}
    groups = defaultdict(list)
    for l in lines:
        if l["amount"] < 0 and l["category"] not in ("transfer",):
            groups[_payee(l["description"])].append(l)
    seen, likely = [], []
    for name, ls in groups.items():
        months = sorted({_ym(l["date"]) for l in ls})
        amts = [-l["amount"] for l in ls]
        if len(months) >= 2 and len(ls) == len(months) and max(amts) <= 1.15 * min(amts):   # once a month, steady
            seen.append({"payee": ls[0]["description"][:60], "category": ls[0]["category"],
                         "monthly": round(sum(amts) / len(months), 2), "months": len(months)})
        elif len(cov["months"]) < 2 and ls[0]["category"] in FIXED + ["sip", "subscriptions", "bills_utilities"]:
            likely.append({"payee": ls[0]["description"][:60], "category": ls[0]["category"], "amount": round(sum(amts), 2)})
    return {"confirmed_by_repeats": sorted(seen, key=lambda r: -r["monthly"]),
            "likely_single_month": sorted(likely, key=lambda r: -r["amount"]), "months_of_data": len(cov["months"])}


def by_month(lines):
    """Income and spending per month with data."""
    cov = coverage(lines) or {"months": []}
    return [{"month": ym, "income": income(lines, [ym])["total"], "spending": spending(lines, [ym])["total"]}
            for ym in cov["months"]]
