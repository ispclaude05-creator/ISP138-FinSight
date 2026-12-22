"""Built-in question reader: plain rules, no AI. Used when Claude can't be reached, so a typed question
still becomes a scenario the user can check before anything is calculated. Same output shape as
agent.understand(): {"question_type": ..., "params": {...}} or {"error": "not_understood"}."""
import difflib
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
    """Rupee amounts in the text, units applied ("80 lakh" -> 8000000). Skips percentages, durations and dates."""
    out = []
    q = _DATE.sub(" ", q)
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
    q = fix_spelling(" ".join(question.lower().split()))
    p = dict.fromkeys(PARAMS)
    money = amounts(q)
    pct = [float(x) for x in _PCT.findall(q)]

    goal = read_goal(q)
    if goal:
        return goal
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
        return {"error": "not_understood", **topic(q)}
    return {"question_type": t, "params": p}


# ---------- goals: intent, entities, matching ----------
GOAL_PARAMS = ("goal", "mode", "target_amount", "deadline", "in_months", "shift_months", "saved", "contribution",
               "contribution_per", "extra_contribution", "missed_months", "with_returns")
_MONTHS = {m: i for i, ms in enumerate((("jan", "january"), ("feb", "february"), ("mar", "march"), ("apr", "april"),
                                       ("may",), ("jun", "june"), ("jul", "july"), ("aug", "august"),
                                       ("sep", "sept", "september"), ("oct", "october"), ("nov", "november"),
                                       ("dec", "december")), 1) for m in ms}
_MON = "|".join(sorted(_MONTHS, key=len, reverse=True))
_DATE = re.compile(rf"\b(?:(?P<mon>{_MON})\.?,?\s*(?:'|’)?(?P<yr>(?:19|20)\d\d|\d\d)\b"
                   rf"|(?P<m2>0?[1-9]|1[0-2])\s*[/-]\s*(?P<y2>20\d\d)\b|(?P<y3>20\d\d)-(?P<m3>0[1-9]|1[0-2])\b"
                   rf"|(?:end of|by|before|in|until|till)\s+(?P<y4>20\d\d)\b)")
_N = r"(\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|eighteen|twenty[- ]four)"
_NUM = {**_WORDS, "an": 1, "seven": 7, "eight": 8, "nine": 9, "eleven": 11, "eighteen": 18, "twenty-four": 24,
        "twenty four": 24}
# words the goal cues depend on; a close misspelling of one is read as that word ("mnthly" -> "monthly")
_VOCAB = ["save", "saving", "savings", "monthly", "month", "months", "downpayment", "down", "payment", "goal", "goals",
          "target", "achieve", "reach", "deadline", "contribution", "contributions", "earlier", "sooner", "increase",
          "missed", "afford", "emergency", "house", "deposit", "every", "aside", "need", "much", "will", "before",
          "december", "november", "october", "september", "february", "january", "august", "april", "march",
          "salary", "spend", "invest", "returns", "wedding", "education", "vacation", "retirement"]


def fix_spelling(q):
    out = []
    for w in q.split():
        core = w.strip("?,.!'\"")
        if len(core) >= 5 and core.isalpha() and core not in _VOCAB:   # short words are too easily confused
            m = difflib.get_close_matches(core, _VOCAB, n=1, cutoff=0.82)
            if m:
                w = w.replace(core, m[0])
        out.append(w)
    return " ".join(out).replace("down payment", "downpayment").replace("down-payment", "downpayment")


def _n(word):
    word = word.strip()
    return int(word) if word.isdigit() else _NUM.get(word)


def dates(q):
    """'YYYY-MM' for each month-and-year in the text. A year alone means its December."""
    out = []
    for m in _DATE.finditer(q):
        if m.group("mon"):
            y = int(m.group("yr"))
            out.append(f"{2000 + y if y < 100 else y}-{_MONTHS[m.group('mon')]:02d}")
        elif m.group("y2"):
            out.append(f"{m.group('y2')}-{int(m.group('m2')):02d}")
        elif m.group("y3"):
            out.append(f"{m.group('y3')}-{m.group('m3')}")
        else:
            out.append(f"{m.group('y4')}-12")
    return out


def shift(q):
    """Months earlier (negative) or later (positive) than the saved deadline, if the question says so."""
    m = re.search(rf"{_N}\s+(months?|years?)\s+(earlier|sooner|early|before|ahead|faster|later|after|late|more)\b", q)
    if not m or _n(m.group(1)) is None:
        return None
    n = _n(m.group(1)) * (12 if m.group(2).startswith("year") else 1)
    return -n if m.group(3) in ("earlier", "sooner", "early", "before", "ahead", "faster") else n


_GOAL_CUE = (r"\bsav(e|ing|ings)\b", r"put (it )?aside|set aside|keep aside|stash", r"\bgoals?\b", r"\btarget\b",
             r"\bdownpayment\b", r"\b(reach|achieve|hit|make|accumulate|build up)\b.*\b(by|before|until|in)\b",
             r"\bcorpus\b", r"\bdeposit\b", r"how much (will|would) i have", r"\bcontribut",
             r"monthly amount", r"\b(get|take) me to\b")
_PER_MONTH = r"(per|a|each|every|/)\s*(month|mo)\b|monthly|\bpm\b|प्रति माह|हर महीने"


def read_goal(q):
    """Goal questions: how much to save, by when, what if I save more / miss months, can I afford my goals.
    Returns None when the question is not about a goal (another scenario or nothing)."""
    if re.search(_UNSUPPORTED, q):
        return None   # e.g. "tax saving": not a goal FinSight can calculate
    goal_cues = sum(bool(re.search(c, q)) for c in _GOAL_CUE)
    loan_or_job = _has(q, r"\bloan\b", r"\bemi\b", r"\b(job|hike|offer|appraisal)\b", r"\bsip\b")
    feasible = _has(q, r"afford (all )?(of )?my (existing |current )?goals", r"(are|is) my goals? (realistic|achievable|"
                    r"possible|on track|feasible)", r"(reach|achieve|meet|hit) (all )?(of )?my (existing )?goals")
    missed = re.search(rf"\b(miss|missed|skip|skipped|can'?t save|cannot save|don'?t save|pause)\b[^.?]*?{_N}\s+months?", q)
    if _has(q, r"\b(spend|spending|splurge|treat myself)\b") and not _has(q, r"\bsav(e|ing)\b"):
        return None   # "how much can I spend and still reach my goals" is safe-to-spend
    if feasible:
        return {"question_type": "goal_plan", "params": {**dict.fromkeys(GOAL_PARAMS), "mode": "feasibility"}}
    if not goal_cues and not missed or (loan_or_job and goal_cues < 2):
        return None
    p = dict.fromkeys(GOAL_PARAMS)
    p["with_returns"] = _has(q, r"\breturns?\b", r"\binterest\b", r"if (i )?invest", r"\bcompound")
    found = dates(q)
    p["deadline"] = found[-1] if found else None
    p["shift_months"] = shift(q)
    money = amounts(q)
    rel = re.search(rf"\bin {_N} (months?|years?)\b", q)
    if rel and not p["deadline"] and _n(rel.group(1)) is not None:
        p["in_months"] = _n(rel.group(1)) * (12 if rel.group(2).startswith("year") else 1)
    inc = re.search(r"(increase|raise|bump|up|add|top up)\b[^.?]*?\bby\b", q) or re.search(r"\bsave\b[^.?]*\bmore\b", q)
    if missed:
        p["mode"], p["missed_months"] = "missed", _n(missed.group(2))
    elif inc and money:
        p["mode"], p["extra_contribution"] = "extra", money[0]
    elif _has(q, r"how much (will|would|do) i (have|end up)", r"what will i have", r"how much (will|would) (be )?saved"):
        p["mode"] = "projection"
    else:
        p["mode"] = "required"
    yearly = re.search(r"(per|a|each|every)\s+year|yearly|annual", q)
    if p["mode"] in ("projection", "missed", "required") and money:
        stated = [m for m in money if re.search(rf"{int(m) if m == int(m) else m}", q.replace(",", ""))]
        per = re.search(rf"(\d[\d,]*(?:\.\d+)?\s*(?:k|lakhs?|l)?)\s*({_PER_MONTH}|(per|a|each|every)\s+year|yearly|annually)", q)
        if per:
            p["contribution"] = amounts(per.group(1))[0] if amounts(per.group(1)) else None
            p["contribution_per"] = "year" if yearly else "month"
            rest = [m for m in stated if m != p["contribution"]]
            if p["mode"] == "required" and rest:
                p["target_amount"] = max(rest)
        elif p["mode"] == "required":
            p["target_amount"] = max(money)
    return {"question_type": "goal_plan", "params": p}


_CONCEPTS = [
    {"house", "home", "flat", "apartment", "property", "downpayment", "plot", "deposit"},
    {"car", "bike", "vehicle", "scooter"}, {"wedding", "marriage", "shaadi"},
    {"education", "study", "studies", "college", "mba", "masters", "course", "degree", "school", "fees"},
    {"trip", "travel", "vacation", "holiday", "tour"}, {"emergency", "rainy", "buffer", "cushion"},
    {"retirement", "retire"}, {"laptop", "phone", "gadget"}, {"business", "startup"}, {"renovation", "repair"},
]
_STOP = {"for", "my", "a", "an", "the", "of", "to", "fund", "goal", "months", "month", "expenses", "save", "saving",
         "new", "buy", "and", "in", "on", "by", "i", "want", "need", "much", "how", "do", "per", "payment", "down"}


def _concepts(text):
    words = set(re.findall(r"[a-z]+", fix_spelling(text.lower()))) - _STOP
    tags = {i for i, c in enumerate(_CONCEPTS) for w in words if w in c or any(w.startswith(x) for x in c if len(x) > 4)}
    return words, tags


def match_goal(text, goals):
    """Confirmed goals the text refers to, best first: by meaning (house ~ flat ~ downpayment), by shared words,
    or by the goal's exact target amount. Several equally good matches mean the user must choose."""
    words, tags = _concepts(text)
    money = {round(a) for a in amounts(text.lower())}
    scored = []
    for g in goals:
        gw, gt = _concepts(g["name"])
        score = 3 * len(tags & gt) + len((words & gw) - set().union(*[_CONCEPTS[i] for i in tags & gt] or [set()]))
        if round(g["target_amount"]) in money:
            score += 3
        if score:
            scored.append((score, g["name"]))
    if not scored:
        return []
    best = max(s for s, _ in scored)
    return [n for s, n in scored if s == best]


_TOPICS = [  # likely subject of a question that matched nothing, and the actions that fit it
    ("goal", r"\b(goal|target|deadline|downpayment|house|flat|wedding|car|trip|education|corpus)\b", ["goal_plan"]),
    ("loan", r"\b(loan|emi|mortgage)\b", ["home_loan"]),
    ("income", r"\b(salary|job|hike|income|raise|offer)\b", ["job_switch"]),
    ("sip", r"\b(sip|mutual fund)\b", ["restart_sip", "pause_sip_for_ef"]),
    ("family", r"\b(family|parents?|mother|father|home)\b", ["family_increase"]),
    ("spending", r"\b(spend|spending|budget|expenses?)\b", ["safe_to_spend"]),
]
_UNSUPPORTED = r"\b(tax|itr|stocks?|shares?|crypto|bitcoin|insurance|gold|fd rates?|credit score|cibil)\b"


def topic(q):
    """For a question that can't be classified: its likely subject and only the actions that fit it."""
    if re.search(_UNSUPPORTED, q):
        return {"topic": "unsupported", "suggest": []}
    for name, pat, acts in _TOPICS:
        if re.search(pat, q):
            return {"topic": name, "suggest": acts}
    return {}
