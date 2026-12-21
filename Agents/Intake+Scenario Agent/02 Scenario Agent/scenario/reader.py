"""Built-in question reader: plain rules, no AI. Used when Claude can't be reached, so a typed question
still becomes a scenario the user can check before anything is calculated. Same output shape as
agent.understand(): {"question_type": ..., "params": {...}} or {"error": "not_understood"}."""
import re

from . import config as C

PARAMS = ("amount", "hike_pct", "city", "rate_pct", "years", "start_in_months")
_UNIT = {"k": 1e3, "thousand": 1e3, "l": 1e5, "lac": 1e5, "lacs": 1e5, "lakh": 1e5, "lakhs": 1e5,
         "lk": 1e5, "cr": 1e7, "crore": 1e7, "crores": 1e7, "लाख": 1e5, "हज़ार": 1e3, "हजार": 1e3, "करोड़": 1e7}
_AMOUNT = re.compile(r"(?:rs\.?|inr|₹)?\s*(\d[\d,]*(?:\.\d+)?)\s*(k|thousand|lakhs?|lacs?|lk|l|crores?|cr|लाख|हज़ार|हजार|करोड़)?(?![\w%])")
_PCT = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|percent|per cent|प्रतिशत)")
_CITIES = sorted(set(C.CITY_COST) | set(C.CITY_ALIASES) | {
    "mumbai", "delhi", "pune", "hyderabad", "chennai", "kolkata", "ahmedabad", "noida", "gurgaon", "gurugram",
    "jaipur", "lucknow", "kochi", "indore", "chandigarh"}, key=len, reverse=True)
_WORDS = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "ten": 10, "twelve": 12}


def _has(q, *words):
    return any(re.search(w, q) for w in words)


def amounts(q):
    """Rupee amounts in the text, units applied ("80 lakh" -> 8000000). Skips percentages and durations."""
    out = []
    for m in _AMOUNT.finditer(q):
        rest = q[m.end():m.end() + 12]
        if re.match(r"\s*(%|percent|per cent|years?|yrs?|months?|mo\b|साल|महीने)", rest):
            continue
        n = float(m.group(1).replace(",", "")) * _UNIT.get(m.group(2) or "", 1)
        out.append(n)
    return out


def _months_from_now(q):
    if _has(q, r"next year", r"अगले साल"):
        return 12
    if _has(q, r"\b(now|today|immediately|right away|this month)\b", r"अभी"):
        return 0
    m = re.search(r"in (\d+|a|one|two|three|six|twelve) (months?|years?)", q)
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else _WORDS[m.group(1)]
        return n * (12 if m.group(2).startswith("year") else 1)
    return None


def read(question):
    q = " ".join(question.lower().split())
    p = dict.fromkeys(PARAMS)
    money = amounts(q)
    pct = [float(x) for x in _PCT.findall(q)]

    if _has(q, r"home loan", r"housing loan", r"loan for (a |my )?(flat|house|home)", r"buy (a |my )?(flat|house|home)",
            r"होम लोन", r"घर (के लिए )?लोन"):
        t = "home_loan"
        p["amount"] = max(money) if money else None
        p["rate_pct"] = pct[0] if pct else None
        m = re.search(r"(?:for|over|of)?\s*(\d+)\s*(?:years?|yrs?|साल)", q)
        p["years"] = int(m.group(1)) if m else None
        p["start_in_months"] = _months_from_now(q)
    elif _has(q, r"\b(job|switch|hike|offer|appraisal|raise|increment|relocat|move to|shift to)", r"नौकरी"):
        t = "job_switch"
        p["hike_pct"] = pct[0] if pct else None
        p["city"] = next((c for c in _CITIES if re.search(rf"\b{c}\b", q)), None)
    elif _has(q, r"\bsip\b", r"एसआईपी") and _has(q, r"\b(pause|stop|halt|skip|break)", r"रोक"):
        t = "pause_sip_for_ef"
    elif _has(q, r"emergency fund", r"इमरजेंसी") and not _has(q, r"\b(spend|afford)"):
        t = "pause_sip_for_ef"
    elif _has(q, r"\bsip\b", r"एसआईपी") and _has(q, r"\b(restart|resume|start|begin|again|continue)", r"फिर से|शुरू"):
        t = "restart_sip"
        p["amount"] = money[0] if money else None
    elif _has(q, r"\b(family|parents?|mom|mum|dad|mother|father|send\b.*\bhome|home\b.*\bsend|sibling)",
              r"परिवार|माता|पिता|घर भेज"):
        t = "family_increase"
        p["amount"] = money[0] if money else None
    elif _has(q, r"\b(spend|spending|afford|budget|splurge|treat myself)\b", r"खर्च"):
        t = "safe_to_spend"
    else:
        return {"error": "not_understood"}
    return {"question_type": t, "params": p}
