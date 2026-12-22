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


def one_off_question(line: dict):
    """A large spending line, or a bonus-like / large non-salary credit, may be one-time. Ask; never decide."""
    amt, cat = line["amount"], line.get("category")
    if amt < 0 and cat in C.SPEND and cat != "bank_charges" and -amt >= C.ONE_OFF_MIN:
        return {"kind": "one_off", "text": "Is this a one-off, or does it happen every month?", "default": "monthly",
                "options": [{"label": "Every month", "value": "monthly"}, {"label": "One-off", "value": "one_off"}]}
    if amt > 0 and cat in ("salary", "other_income") and (BONUS.search(line["description"].upper())
                                                        or (cat == "other_income" and amt >= C.ONE_OFF_MIN)):
        return {"kind": "one_off", "text": "Is this regular income, or a one-off (bonus, gift, reimbursement)?",
                "default": "one_off" if BONUS.search(line["description"].upper()) else "monthly",
                "options": [{"label": "Regular", "value": "monthly"}, {"label": "One-off", "value": "one_off"}]}
    return None
