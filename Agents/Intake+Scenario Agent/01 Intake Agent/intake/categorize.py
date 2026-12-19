"""Put each transaction in a category: keyword rules first, Claude's suggestion for what the rules don't know,
and a question to the user when neither is sure."""
import re

from . import config as C

PERSON = re.compile(r"^(?:UPI|IMPS|NEFT)/(?:TO\s+)?[A-Z][a-z]+(?:\s[A-Z][a-z.]+)+$")


def by_rules(description: str, amount: float):
    """Returns (category, confident)."""
    d = f" {description.upper()} "
    for cat, words in (C.CREDIT_RULES if amount > 0 else C.DEBIT_RULES):
        if any(w in d for w in words):
            return cat, True
    return ("other_income" if amount > 0 else "other"), False


def categorize(line: dict):
    """Sets line["category"]; returns a question dict for the user, or None."""
    cat, sure = by_rules(line["description"], line["amount"])
    claude = line.get("claude") or {}
    if not sure and claude.get("category") in C.CATEGORIES:
        cat = claude["category"]
        if (cat in C.INCOME) != (line["amount"] > 0):    # Claude's guess contradicts the sign: don't use it
            cat = "other_income" if line["amount"] > 0 else "other"
    line["category"] = cat
    if sure:
        return None
    if claude.get("needs_user_check"):
        return {"kind": "category", "text": claude.get("question") or "Which category is this?", "default": cat}
    if line["amount"] < 0 and PERSON.match(line["description"].strip()):
        return {"kind": "category", "text": "Is this money you send home?", "default": cat,
                "options": [{"label": "Yes, family", "value": "family"}, {"label": "No, other", "value": cat}]}
    return None
