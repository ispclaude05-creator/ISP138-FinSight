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
_PRODUCT = (r"mutual funds?|funds?\b|mfs?\b|small[- ]?caps?|mid[- ]?caps?|large[- ]?caps?|flexi[- ]?caps?|index funds?|"
            r"stocks?\b|shares?\b|equity|etfs?\b|crypto|bitcoin|gold\b|bonds?\b|ipos?\b|nps\b|ppf\b|"
            r"elss|ulips?\b|polic(?:y|ies)|insurance|sips?\b")
_PICKABLE = _PRODUCT.replace("|sips?\\b", "") + r"|plans?\b"   # a product to choose; an SIP amount is FinSight's own question
PRODUCT_QUESTION = [  # a question asking FinSight to pick a product: escalate to a SEBI-registered adviser
    re.compile(r"\b(which|what (?:kind of |type of )?(?=fund|stock|share|scheme|polic|insurance|etf)|suggest|recommend|best|top|good|safest)\b.{0,40}\b(funds?|stocks?|shares?|schemes?|polic(?:y|ies)|insurance|etfs?|crypto|bitcoin|ipos?|bank|credit card|loan offer)\b", _FLAGS),
    re.compile(r"\bshould i (buy|sell|redeem)\b", _FLAGS),
    re.compile(r"(कौन सा|कौनसा|कौन-सा|अच्छा|बेहतर|सबसे अच्छा).{0,30}(फंड|शेयर|स्टॉक|पॉलिसी|बीमा)", re.S),
    # where to put money: "Should I put my savings in a small cap fund?", "Should I invest in small caps?"
    # (a bank deposit vs a savings account is not a securities choice; "how should I start a SIP" is education)
    re.compile(r"\bshould i\b.{0,40}\b(invest|put|park|move)\b.{0,40}(?<!my )\b(%s)" % _PRODUCT, _FLAGS),
    re.compile(r"\b(is|are|would)\b.{0,15}\b(%s).{0,30}\b(right|good|suitable|safe|better|worth it)\b.{0,15}\bfor me\b" % _PRODUCT, _FLAGS),
    re.compile(r"\bwhere (should|can|do|shall) i (put|invest|park|keep)\b.{0,25}\b(savings|money|cash|salary|bonus)\b", _FLAGS),
    re.compile(r"\bwhich sips?\b|\b(best|top|good|right) sips?\b(?!\s+amount)", _FLAGS),
    re.compile(r"\b(suggest|recommend|tell me|name)\b.{0,30}\b(%s)" % _PRODUCT, _FLAGS),
    # Hinglish: "Kaunsa mutual fund lena chahiye?", "Small cap mein paisa lagana chahiye?", "Savings kahan lagaun?"
    re.compile(r"\b(kaunsa|kaun sa|konsa|kon sa|kaunse|kaun se|konse|kon se)\b.{0,30}\b(%s|fund|plan)" % _PRODUCT, _FLAGS),
    re.compile(r"\b(%s|fund)\b.{0,40}\b(lagana|lagaun|lagau|lagaoon|lagaon|daalna|dalna|daalun|dalun|invest kar\w*|lena|loon|lun)\b.{0,15}\b(chahiye|chaiye|chahie|sahi|theek|thik)\b" % _PRODUCT, _FLAGS),
    re.compile(r"\b(savings|saving|paisa|paise|bachat)\b.{0,25}\b(kahan|kaha|kidhar|kahaan)\b.{0,20}\b(lagaun|lagau|lagana|lagaon|daalun|dalun|invest|rakhun|rakhu|rakhna)", _FLAGS),
    # picking one: "Can you pick a small-cap mutual fund for me?", "Should I go for a small cap fund?" (not an SIP amount)
    re.compile(r"\b(choose|choosing|pick|picking|select|selecting|selection|go for|opt for|shortlist)\b.{0,40}\b(%s)" % _PICKABLE, _FLAGS),
    re.compile(r"\b(%s).{0,40}\b(which one|selection|to pick|to choose|kaunsa|kaun sa|konsa|kon sa|kaunse|konse)\b" % _PICKABLE, _FLAGS),
    re.compile(r"\b(is|are|would)\b.{0,20}\b(%s).{0,30}\b(good idea|wise|smart|right choice|worth it)" % _PICKABLE, _FLAGS),
    re.compile(r"\bwhat\b.{0,25}\b(funds?|stocks?|shares?|schemes?|polic(?:y|ies)|etfs?)\b.{0,30}\bshould i\b", _FLAGS),
    # Hindi: "क्या मुझे स्मॉल कैप में निवेश करना चाहिए?", "मेरी बचत कहाँ लगाऊँ?"
    re.compile(r"(स्मॉल ?कैप|मिड ?कैप|लार्ज ?कैप|म्यूचुअल फंड|फंड|एसआईपी|SIP|शेयर|स्टॉक|इक्विटी).{0,40}(निवेश|लगा|डाल).{0,20}चाहिए", re.S),
    re.compile(r"(बचत|पैसे|पैसा|सेविंग).{0,25}(कहाँ|कहां).{0,20}(लगा|निवेश|रख|डाल)", re.S),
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
