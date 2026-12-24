"""Facts the user states about their own money in the chat ("my salary is 45k", "I pay ₹3,000 a month into a SIP").
Each becomes a proposed update to a field of the "Numbers I'm using" panel, with where it came from. A what-if
("what if my salary goes up by 10k") is never a fact: hypothetical sentences return nothing.

Only plain parsing here; the page applies an update, and the engine recalculates from the updated snapshot."""
import re

# panel field -> label. Field names are the snapshot's own (no second set of fields).
FIELDS = {
    "income.salary_monthly": "Take-home salary", "income.other_income_monthly": "Other income",
    "fixed.rent_monthly": "Rent", "fixed.emi_monthly_total": "Loan EMIs", "fixed.family_monthly_total": "Sent to family",
    "fixed.credit_card_bill_monthly": "Credit-card bill", "spending.monthly_total": "Day-to-day spending",
    "balances.closing": "Bank balance today", "sip.status": "SIP status", "sip.monthly": "SIP amount",
    "investments.mf_total_value": "Mutual funds value", "emergency_fund.amount": "Emergency savings",
}
HYPOTHETICAL = re.compile(
    r"\b(what if|what happens|if i|if my|suppose|imagine|assume|would|could|can i|should i|let'?s say|"
    r"increases?|rises?|goes up|go up|drops?|cut|hike|more than now|was to|were to)\b", re.I)
QUESTION = re.compile(r"\?\s*$|^\s*(how|what|why|when|where|which|is|are|am|do|does|can|should)\b", re.I)

_AMT = r"(?:₹|rs\.?|inr)?\s*(\d[\d,]*(?:\.\d+)?)\s*(?:(k|thousand|l|lakh|lakhs|lac|cr|crore)\b)?"   # "29000 credit card": not crore
_MULT = {"k": 1e3, "thousand": 1e3, "l": 1e5, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "cr": 1e7, "crore": 1e7}
# (field, cue words before the amount). First match wins; an amount must follow the cue within a few words.
RULES = [
    ("sip.monthly", r"\bsips?\b|systematic invest"),
    ("investments.mf_total_value", r"mutual funds?\b.{0,25}\b(worth|value|of)|\bmf\b.{0,20}\b(worth|value)|funds? worth"),
    ("fixed.rent_monthly", r"\brent\b"),
    ("fixed.emi_monthly_total", r"\bemis?\b|loan (?:payment|repayment|instal+ment)"),
    ("fixed.family_monthly_total", r"\b(send|sent|give|transfer)\b.{0,20}\b(home|family|parents|mom|dad|mother|father)\b|\bfamily\b"),
    ("fixed.credit_card_bill_monthly", r"credit[- ]card|card bill"),
    ("emergency_fund.amount", r"\bemergency (fund|savings?)\b|\bfor emergencies\b"),   # what is saved, not the goal target
    ("balances.closing", r"\b(bank )?balance\b|\bin (my|the) (bank|account)\b|\bsavings account\b"),
    ("income.other_income_monthly", r"\b(other|side|freelance|extra|rental) income\b|\bside hustle\b|\bfreelanc\w*"),
    # only the user's own pay: "I paid 29000 for a laptop" or "my wife earns 29000" is not a salary
    ("income.salary_monthly", r"\b(salary|take[- ]home|in[- ]hand|my income|monthly income)\b|\bi (earn|make|get)\b|"
                              r"\b(i get|i'?m|i am|get) paid\b|\bmy (pay|earnings)\b"),
    ("spending.monthly_total", r"\b(spend|spending|expenses)\b"),
]
NO_SIP = re.compile(r"\b(no|don'?t have (an?|any)|not (doing|running|investing in) (an?|any)|stopped (my|the)) sips?\b|"
                    r"\bi (don'?t|do not) (invest|have).{0,15}\bsips?\b|\bnot investing\b", re.I)


def amount(text):
    """The first rupee amount in text: '45k' -> 45000, '₹1.5 lakh' -> 150000. None if none."""
    m = re.search(_AMT, text, re.I)
    if not m:
        return None
    return round(float(m.group(1).replace(",", "")) * _MULT.get((m.group(2) or "").lower(), 1), 2)


def amounts(text):
    return [round(float(a.replace(",", "")) * _MULT.get((u or "").lower(), 1), 2)
            for a, u in re.findall(_AMT, text, re.I)]


def is_hypothetical(text):
    return bool(HYPOTHETICAL.search(text))


def extract(text):
    """Updates the user stated as facts: [{field, value, label}]. Hypotheticals and questions give []."""
    t = " ".join(text.split())
    if not t or is_hypothetical(t) or QUESTION.search(t):
        return []
    out, used = [], set()
    if NO_SIP.search(t):
        out.append({"field": "sip.status", "value": "none"})
        out.append({"field": "sip.monthly", "value": 0})
        used |= {"sip.monthly"}
    for clause in re.split(r"(?<!\d)[.;]|[.;](?!\d)|\band\b|,\s(?=[a-z])", t, flags=re.I):   # "salary is 45k and rent is 12k"
        for field, cue in RULES:
            if field in used:
                continue
            c = re.search(cue, clause, re.I)
            if not c or field == "emergency_fund.amount" and re.search(r"\b(target|goal|need|want|plan)\b", clause, re.I):
                continue
            v = amount(clause[c.start():]) if amount(clause[c.start():]) is not None else amount(clause)
            if v is None:
                continue
            if re.search(r"\b(a|per|every|each) (year|annum)\b|\byearly\b|\bannual(ly)?\b|\bp\.?a\.?\b|\blpa\b", clause, re.I) \
                    and field != "investments.mf_total_value" and field != "balances.closing":
                v = round(v / 12, 2)          # "12 lakh a year" -> per month
            out.append({"field": field, "value": v})
            used.add(field)
            if field == "sip.monthly" and v > 0:
                out.append({"field": "sip.status", "value": "active"})
            break
    return [{**u, "label": FIELDS[u["field"]]} for u in out]


def yes_no(text):
    """'yes' / 'no' / None for a short reply."""
    t = text.strip().lower()
    if re.match(r"^(yes|yeah|yep|yup|correct|right|that'?s right|sure|ok(ay)?|haan|ha|ji|confirm(ed)?|exactly)\b", t):
        return "yes"
    if re.match(r"^(no|nope|nah|not really|wrong|incorrect|nahi|nahin)\b", t):
        return "no"
    return None
