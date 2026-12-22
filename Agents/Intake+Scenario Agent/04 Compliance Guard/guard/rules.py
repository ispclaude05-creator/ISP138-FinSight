"""Deterministic checks. They run before the model and can only reject or escalate, never rewrite (ADR-0009)."""
import json
import re

from . import config as C

_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
_FLAGS = re.I | re.S
ADVICE = [  # a draft that tells the user what product to buy, sell or pick
    re.compile(r"\b(buy|sell|redeem|switch (?:to|into))\b.{0,40}\b(funds?|stocks?|shares?|units?|schemes?|polic(?:y|ies)|gold|crypto|bitcoin|etfs?)\b", _FLAGS),
    re.compile(r"\b(invest|put)\b.{0,25}\bin(?:to)?\b.{0,30}\b(funds?|stocks?|shares?|schemes?|polic(?:y|ies)|etfs?|crypto|bitcoin|ipos?)\b", _FLAGS),
    re.compile(r"\b(best|top|highest[- ]returns?|safest)\b.{0,20}\b(funds?|stocks?|schemes?|polic(?:y|ies)|investments?|etfs?)\b", _FLAGS),
    re.compile(r"\bguaranteed (returns?|profits?|income)\b", _FLAGS),
    re.compile(r"(खरीद|बेच|निवेश करें).{0,30}(फंड|शेयर|स्टॉक|पॉलिसी)|(फंड|शेयर|स्टॉक|पॉलिसी).{0,30}(खरीद|बेच)", re.S),
]
PRODUCT_QUESTION = [  # a question asking FinSight to pick a product: escalate to a SEBI-registered adviser
    re.compile(r"\b(which|what (?:kind of |type of )?(?=fund|stock|share|scheme|polic|insurance|etf)|suggest|recommend|best|top|good|safest)\b.{0,40}\b(funds?|stocks?|shares?|schemes?|polic(?:y|ies)|insurance|etfs?|crypto|bitcoin|ipos?|bank|credit card|loan offer)\b", _FLAGS),
    re.compile(r"\bshould i (buy|sell|redeem)\b", _FLAGS),
    re.compile(r"(कौन सा|कौनसा|कौन-सा|अच्छा|बेहतर|सबसे अच्छा).{0,30}(फंड|शेयर|स्टॉक|पॉलिसी|बीमा)", re.S),
]


_OWN_SAVINGS = re.compile(r"emergency[- ]funds?|इमरजेंसी फंड|आपातकालीन फंड", re.I)


def _plain(text):
    """The user's own emergency fund is savings, not a product: hide it before the product/advice patterns."""
    return _OWN_SAVINGS.sub("savings", text)


def numbers_in(text):
    return [float(n.replace(",", "")) for n in _NUM.findall(text) if n.replace(",", "").replace(".", "")]


def unknown_numbers(text, *sources):
    """Numbers in the text found in none of the sources. 0-10 are allowed (list markers, 'one step')."""
    allowed = set()
    for src in sources:
        for v in numbers_in(src if isinstance(src, str) else json.dumps(src, ensure_ascii=False)):
            allowed.update({v, round(v), round(v, 1)})
    return [n for n in numbers_in(text) if n not in allowed and not (n.is_integer() and n <= 10)]


def language_ok(text, lang):
    letters = [c for c in text if c.isalpha()]
    dev = sum("\u0900" <= c <= "\u097f" for c in letters)
    return dev / max(len(letters), 1) > 0.3 if lang == "hi" else dev == 0


def named_products(text):
    low = text.lower()
    return [b for b in C.BLOCKLIST if re.search(rf"\b{re.escape(b)}\b", low)]


def advice_phrases(text):
    return [m.group(0) for p in ADVICE if (m := p.search(_plain(text)))]


def asks_for_product(question):
    return any(p.search(_plain(question)) for p in PRODUCT_QUESTION) or bool(named_products(question))


def check(draft, engine, profile, question, lang):
    """Reasons to reject the draft; an empty list means the deterministic checks pass."""
    reasons = []
    if bad := unknown_numbers(draft, engine, profile, question):
        reasons.append(f"numbers not in the engine result: {bad[:5]}")
    if not language_ok(draft, lang):
        reasons.append(f"not written in the answer language ({lang})")
    if names := named_products(draft):
        reasons.append(f"names a product or provider: {names}")
    if phrases := advice_phrases(draft):
        reasons.append(f"reads as product advice: {phrases}")
    if (engine.get("change") or {}).get("is_what_if") is False and NO_CHANGE.search(draft):
        reasons.append("describes a change, but this question changed nothing")
    return reasons


NO_CHANGE = re.compile(r"after (the|this) change|with (the|this) change|इस बदलाव के (बाद|साथ)", re.I)
