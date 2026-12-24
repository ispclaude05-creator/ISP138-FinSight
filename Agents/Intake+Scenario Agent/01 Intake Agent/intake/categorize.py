"""Put each transaction in a category: keyword rules first, Claude's suggestion for what the rules don't know,
and a question to the user when neither is sure. Every line records how it was classified (`basis`, `why`),
so a guess never looks as certain as a rule match."""
import re

from . import config as C

PERSON = re.compile(r"^(?:UPI|IMPS|NEFT)/(?:TO\s+)?[A-Z][a-z]+(?:\s[A-Z][a-z.]+)+$")
BONUS = re.compile(r"\b(BONUS|INCENTIVE|ARREARS?|REIMB\w*|GIFT|PRIZE|CASHBACK)\b")


def _match(description: str, amount: float):
    d = f" {description.upper()} "
    for cat, words in (C.CREDIT_RULES if amount > 0 else C.DEBIT_RULES):
        for w in words:
            if w in d:
                return cat, w
    return None, None


def by_rules(description: str, amount: float):
    """Returns (category, confident)."""
    cat, _ = _match(description, amount)
    return (cat, True) if cat else (("other_income" if amount > 0 else "other"), False)


def _fits(cat, amount):
    """Is this category possible for money in (amount > 0) or money out?"""
    return cat in C.BOTH_WAYS or (cat in C.INCOME) == (amount > 0)


def categorize(line: dict):
    """Sets line["category"], line["basis"] (rule | ai | guess) and line["why"]; returns a question dict for the
    user, or None."""
    cat, word = _match(line["description"], line["amount"])
    claude = line.get("claude") or {}
    if cat:
        line.update(category=cat, basis="rule", why=f'description contains "{word.strip()}"')
        return None
    if claude.get("category") in C.CATEGORIES and _fits(claude["category"], line["amount"]):
        line.update(category=claude["category"], basis="ai", why="AI reader's suggestion; no rule matched")
    else:   # no rule, no usable suggestion (or one that contradicts the sign): an explicit guess
        line.update(category="other_income" if line["amount"] > 0 else "other", basis="guess",
                    why="no rule matched; please check")
    cat = line["category"]
    if claude.get("needs_user_check"):
        return {"kind": "category", "text": claude.get("question") or "Which category is this?", "default": cat}
    if line["amount"] < 0 and PERSON.match(line["description"].strip()):
        return {"kind": "category", "text": "Is this money you send home?", "default": cat,
                "options": [{"label": "Yes, family", "value": "family"}, {"label": "No, other", "value": cat}]}
    if line["amount"] > 0 and cat == "other_income" and line["basis"] == "guess":
        # money in that no rule recognises: income, or money that was already yours?
        return {"kind": "category", "text": "Is this money in new income?", "default": cat,
                "options": [{"label": "Yes, income", "value": "other_income"},
                            {"label": "No, from my own account or a loan", "value": "transfer"},
                            {"label": "No, a refund", "value": "refund"}]}
    return None


def _day(d):
    return f"{int(d[8:])} {['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][int(d[5:7]) - 1]}"


def one_off_question(line: dict):
    """A large spending line, or a bonus-like / large non-salary credit, may be one-time. Ask; never decide."""
    amt, cat = line["amount"], line.get("category")
    if amt < 0 and cat in C.SPEND and cat != "bank_charges" and -amt >= C.ONE_OFF_MIN:
        return {"kind": "one_off", "text": f"₹{-amt:,.0f} to {name(line['description'])}, {_day(line['date'])}. Every month, or a one-off?",
                "default": "monthly",
                "options": [{"label": "Every month", "value": "monthly"}, {"label": "One-off", "value": "one_off"}]}
    if amt > 0 and cat in ("salary", "other_income") and (BONUS.search(line["description"].upper())
                                                        or (cat == "other_income" and amt >= C.ONE_OFF_MIN)):
        return {"kind": "one_off", "text": f"₹{amt:,.0f} from {name(line['description'])}, {_day(line['date'])}. "
                                           "Regular income, or a one-off (bonus, gift, reimbursement)?",
                "default": "one_off" if BONUS.search(line["description"].upper()) else "monthly",
                "options": [{"label": "Regular", "value": "monthly"}, {"label": "One-off", "value": "one_off"}]}
    return None


# ---------- across lines: failed payments, and payments that repeat to the same person ----------
FAILED = re.compile(r"\b(FAILED|FAILURE|FAIL|DECLINED|UNSUCCESSFUL|REVERSED|REVERSAL|REV|RETURN|RETURNED|BOUNCED?)\b")
FAMILY_WORDS = re.compile(r"\b(FAMILY|HOME|PARENTS?|MOM|MUMMY|MOTHER|MAA|DAD|PAPA|FATHER|BROTHER|BHAI|SISTER|DIDI|"
                          r"WIFE|HUSBAND|SON|DAUGHTER|GHAR)\b")
NOT_REGROUPED = {"emi", "sip", "credit_card_bill", "investment", "transfer", "reversed", "salary", "family"}


CHANNEL = re.compile(r"^(UPI|DR|CR|NEFT( CR| DR)?|IMPS|RTGS|P2[AMP]|POS|ACH( [DC])?|NACH|BILLPAY|ATM|CARD|XX\d*|PAYMENT|AUTOPAY)$")


def parts(desc):
    """The readable pieces of a narration: channel names, reference numbers and UPI handles removed."""
    out = []
    for p in re.split(r"/", desc):
        p = re.sub(r"\s+", " ", p).strip()
        if p and not CHANNEL.match(p.upper()) and "@" not in p and not re.search(r"\d{5,}|^TESTN\d+$", p.upper()):
            out.append(p.title() if p.isupper() else p)
    return out


GENERIC = {"RENT", "FAMILY", "SALARY", "EMI", "SIP", "HOME", "TRANSFER", "SELF", "BILL"}


def name(desc):
    """Who a payment is to or from, for people: "UPI/DR/0079.../SURESH T/suresht@testupi/HOUSE RENT" -> "Suresh T"."""
    p = [x for x in parts(desc) if x.upper() not in GENERIC] or parts(desc)
    return p[0] if p and "/" in desc else payee(desc).title() or desc[:40]


def clean(desc):
    """The narration for people, kept apart from the original: "Suresh T · House Rent". Never used to classify."""
    p = parts(desc)
    return " · ".join(p) if "/" in desc and p else re.sub(r"\s\d{6,}\b", "", desc).strip()


def payee(desc):
    """The person or business a line is with: channel names, references and dates removed."""
    d = re.sub(r"\b(UPI|NEFT|IMPS|RTGS|ACH|NACH|POS|CARD|BILLPAY|ATM|P2P|P2M|TO|FROM|DR|CR)\b", " ", desc.upper())
    d = FAILED.sub(" ", re.sub(r"[^A-Z ]+", " ", d))
    return " ".join(w for w in d.split() if len(w) > 1)[:40]


def link_reversals(lines, days=10):
    """A payment and the opposite line of the same amount within `days` (a failed UPI payment and its reversal, a
    bounced cheque and its return), where either says it failed or was reversed, never moved money: both become
    `reversed` (neither spending nor income), each naming the other. Returns the pairs [(first, second)]."""
    from datetime import date as D
    used, pairs = set(), []
    for i, a in enumerate(lines):
        if i in used or not a["amount"]:
            continue
        for j in range(i + 1, len(lines)):
            b = lines[j]
            if j in used or abs(a["amount"] + b["amount"]) > 0.005:
                continue
            gap = abs((D.fromisoformat(b["date"]) - D.fromisoformat(a["date"])).days)
            if gap <= days and (FAILED.search(a["description"].upper()) or FAILED.search(b["description"].upper())):
                for x, y in ((i, j), (j, i)):
                    lines[x].update(category="reversed", basis="rule", reversal_of=lines[y].get("id", y),
                                    why=f"failed or reversed: cancelled by the line of {lines[y]['date']}")
                used |= {i, j}
                pairs.append((i, j))
                break
    return pairs


def recurring_groups(lines, tolerance=0.10):
    """Lines that repeat with the same payee and a similar amount (within `tolerance` of the group's median),
    in the same direction. Only lines no rule could place are grouped (a grocery shop paid every week is not asked about).
    A different-sized payment to the same person is not part of the group. Returns [[line index, ...], ...]."""
    by = {}
    for i, l in enumerate(lines):
        if l.get("manual") or l.get("category") in NOT_REGROUPED or not payee(l["description"]) \
                or not (l.get("basis") == "guess" or l.get("category") in ("other", "other_income", "rent")):   # a shop a rule knows is not a person
            continue
        by.setdefault((name(l["description"]).upper(), l["amount"] > 0), []).append(i)   # card and UPI to one shop: one payee
    out = []
    for idx in by.values():
        amts = sorted(abs(lines[i]["amount"]) for i in idx)
        mid = amts[len(amts) // 2]
        same = [i for i in idx if abs(abs(lines[i]["amount"]) - mid) <= tolerance * mid]
        if len(same) >= 2:
            out.append(same)
    return out


def looks_like_rent(lines, idx):
    """Strong rent pattern: one payment a month, every month, of the same amount (within 2%), at least ₹3,000.
    Only a suggestion: the user answers."""
    amts = [-lines[i]["amount"] for i in idx]
    months = {lines[i]["date"][:7] for i in idx}
    return len(idx) >= 2 and len(months) == len(idx) and min(amts) >= 3000 and max(amts) <= 1.02 * min(amts)


def group_question(lines, idx):
    """One question for a group of repeating lines, asked once and applied to every line in it."""
    first, n = lines[idx[0]], len(idx)
    amts = [abs(lines[i]["amount"]) for i in idx]
    total, who = sum(amts), name(first["description"])
    days = ", ".join(_day(lines[i]["date"]) for i in idx[:4]) + (" …" if n > 4 else "")
    cat = first["category"]
    if first["amount"] < 0:
        words = " ".join(lines[i]["description"].upper() for i in idx)
        family = bool(FAMILY_WORDS.search(words))
        rent = not family and (cat == "rent" or looks_like_rent(lines, idx))
        each = f"₹{amts[0]:,.0f} to {who} every month ({days}), ₹{total:,.0f} in all" if max(amts) - min(amts) < 1 and len({lines[i]["date"][:7] for i in idx}) == n \
            else f"{n} payments to {who}, ₹{total:,.0f} in all ({days})"
        ask = "Is this your rent?" if rent else "Is this money you send home?" if family else "What are these?"
        return {"kind": "category", "line": idx[0], "lines": idx, "recurring": True, "total": round(total, 2),
                "text": f"{each}. {ask}", "suggested": "rent" if rent else "family" if family else None,
                "default": "rent" if rent else "family" if family else (cat if cat != "rent" else "other"),
                "options": [{"label": "This is my rent", "value": "rent"},
                            {"label": "Money sent home", "value": "family"},
                            {"label": "To my own account", "value": "transfer"},
                            {"label": "Everyday spending", "value": "other" if cat in ("rent", "family") else cat}]}
    return {"kind": "category", "line": idx[0], "lines": idx, "recurring": True, "total": round(total, 2),
            "text": f"{n} payments from {who}, ₹{total:,.0f} in all ({days}). Is this regular income?",
            "default": cat,
            "options": [{"label": "Yes, regular income", "value": "other_income"},
                        {"label": "No, from my own account or a loan", "value": "transfer"},
                        {"label": "No, refunds", "value": "refund"}]}
