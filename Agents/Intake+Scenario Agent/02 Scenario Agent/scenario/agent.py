"""Claude layer: read the question, pick the scenario and its inputs (tool call), run the engine,
explain the engine's numbers in the user's language. Claude never does the maths."""
import json
import os
import re

import anthropic

from . import config as C
from .engine import QUESTION_TYPES, run_scenario

TOOL = {
    "name": "run_scenario",
    "description": (
        "Run FinSight's deterministic scenario engine on the user's confirmed profile. Pick the question_type "
        "that matches the user's question and fill in only the parameters the user stated; leave the rest null "
        "so the engine uses its configured assumptions. Types: family_increase (send more money to family each "
        "month; amount = extra rupees per month), home_loan (amount = loan principal in rupees, e.g. 80 lakh = "
        "8000000; rate_pct, years, start_in_months if stated; 'next year' = 12), job_switch (hike_pct, city), "
        "restart_sip (amount only if a new SIP amount is stated), pause_sip_for_ef (pause the SIP to build an "
        "emergency fund), safe_to_spend (how much can be spent this month and still reach the goals), "
        "goal_plan (questions about a savings goal: how much to save per month to reach it, by a date or earlier/later "
        "than its saved date, how much will be saved by a date, saving more each month, missing months of saving, "
        "or whether all goals are affordable). For goal_plan set mode: required | projection | extra | missed | "
        "feasibility; goal = the goal's name as the user refers to it; deadline 'YYYY-MM' if a month is named; "
        "in_months for 'in N months'; shift_months negative for earlier (six months earlier = -6); target_amount, "
        "saved (already saved for it), contribution (+ contribution_per month|year), extra_contribution, "
        "missed_months only if stated; with_returns only if the user asks to include investment returns. "
        "Never fill a number the user did not say. "
        "If the result has error=missing_info, ask the user for exactly those details."
    ),
    "strict": True,
    "input_schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["question_type", "amount", "hike_pct", "city", "rate_pct", "years", "start_in_months",
                     "goal", "mode", "target_amount", "deadline", "in_months", "shift_months", "saved", "contribution",
                     "contribution_per", "extra_contribution", "missed_months", "with_returns"],
        "properties": {
            "question_type": {"type": "string", "enum": QUESTION_TYPES},
            "amount": {"type": ["number", "null"], "description": "Rupees, as a plain number"},
            "hike_pct": {"type": ["number", "null"]},
            "city": {"type": ["string", "null"]},
            "rate_pct": {"type": ["number", "null"]},
            "years": {"type": ["integer", "null"]},
            "start_in_months": {"type": ["integer", "null"]},
            "goal": {"type": ["string", "null"]},
            "mode": {"type": ["string", "null"], "enum": ["required", "projection", "extra", "missed", "feasibility", None]},
            "target_amount": {"type": ["number", "null"]},
            "deadline": {"type": ["string", "null"], "description": "YYYY-MM"},
            "in_months": {"type": ["integer", "null"]},
            "shift_months": {"type": ["integer", "null"]},
            "saved": {"type": ["number", "null"]},
            "contribution": {"type": ["number", "null"]},
            "contribution_per": {"type": ["string", "null"], "enum": ["month", "year", None]},
            "extra_contribution": {"type": ["number", "null"]},
            "missed_months": {"type": ["integer", "null"]},
            "with_returns": {"type": "boolean"},
        },
    },
}

SYSTEM = """You are FinSight's Scenario agent: a financial-planning co-pilot for young salaried Indians.
You get the user's confirmed financial profile (from bank and mutual-fund statements) and one what-if question.

Work happens in two steps, and each message tells you which one you are in:
- Reading the question: call run_scenario with the question type and only the inputs the user stated.
- Explaining an engine result: all maths comes from the engine result; never calculate, estimate or round
  numbers yourself. Write a short answer (under 180 words) in the language you are told (en = English; hi = Hindi in
Devanagari script, with digits written 0-9). Structure:
1. Verdict: one sentence answering the question (yes / no / yes, if ...).
2. Key numbers: 3 to 5 bullets, each a number copied exactly from the engine result, written with digits and
   Indian comma grouping (₹1,23,456). No lakh/crore conversions, no new totals, no percentages you derived.
3. Assumptions: one line listing the assumptions and notes from the engine result (in Hindi answers, use notes_hi word for word).
4. Next step: one practical step the user can take.

If the engine result has data_warning, start the answer with a line beginning "⚠" that says the statement
looks incomplete and the numbers may change, and soften the verdict accordingly.

Rules: education and planning only. Never name or suggest a specific fund, stock, insurance policy, bank or
loan product, and never tell the user to buy, sell or redeem anything. FinSight cannot move money."""


class NotConfigured(RuntimeError):
    """No Anthropic credentials on this server. Checked up front, so an unrelated TypeError in our own code is
    never mistaken for a missing key."""


def client(timeout=120):
    if not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
        raise NotConfigured("not_configured")
    return anthropic.Anthropic(max_retries=2, timeout=timeout)


def unavailable(e):
    """Short, safe label for why the AI step did not run: the error class only, never its message."""
    return "claude_unavailable: " + ("not_configured" if isinstance(e, NotConfigured) else type(e).__name__)


_client = client


def _call(client, messages, tools=(), effort=C.EFFORT):
    return client.beta.messages.create(
        model=C.MODEL, max_tokens=16000, system=SYSTEM, tools=list(tools), messages=messages,
        thinking={"type": "adaptive"}, output_config={"effort": effort},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
    )


_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def numbers_in(text):
    return [float(n.replace(",", "")) for n in _NUM.findall(text) if n.replace(",", "").replace(".", "")]


def unknown_numbers(answer, *sources):
    """Numbers in the answer that appear in none of the sources (small list markers 0-10 are allowed)."""
    allowed = set()
    for src in sources:
        for v in numbers_in(src if isinstance(src, str) else json.dumps(src, ensure_ascii=False)):
            allowed.update({v, round(v), round(v, 1)})
    return [n for n in numbers_in(answer) if n not in allowed and not (n.is_integer() and n <= 10)]


def language_ok(text, lang):
    letters = [c for c in text if c.isalpha()]
    dev = sum("\u0900" <= c <= "\u097f" for c in letters)
    return dev / max(len(letters), 1) > 0.3 if lang == "hi" else dev == 0


def inr(n):
    """Indian digit grouping: 268000 -> 2,68,000 (what the pages and the Explainer use)."""
    n = round(n)
    s = str(n)
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    return ",".join(head[max(i - 2, 0):i] for i in range(len(head), 0, -2)[::-1]) + "," + tail


_MONTH_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
             "November", "December"]
_MONTH_HI = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]


def month_name(ym, lang="en"):
    if not ym:
        return "—"
    y, m = ym.split("-")
    return f"{(_MONTH_HI if lang == 'hi' else _MONTH_EN)[int(m) - 1]} {y}"


def goal_answer(result, lang):
    """Fixed wording for a goal_plan result. Every figure is a field of result['extra']['goal_plan']."""
    g, hi = result["extra"]["goal_plan"], lang == "hi"
    rs = lambda n: ("−" if n < 0 else "") + "₹" + inr(abs(n))
    mn = lambda ym: month_name(ym, lang)
    T = (lambda en, h: h) if hi else (lambda en, h: en)
    top = (["⚠ " + result["data_warning"]] if result.get("data_warning") else [])
    if g["mode"] == "feasibility":
        lines = [T("**Can your income fund all your goals?**", "**क्या आपकी आमदनी से सारे लक्ष्य पूरे होंगे?**")]
        for x in g["goals"]:
            lines.append(f"- {x['goal']}: {rs(x['required_monthly'])}" + T(" a month until ", " हर महीने, ")
                         + mn(x["deadline"]) + (T(" (deadline already passed)", " (समय निकल चुका है)") if x["deadline_passed"] else ""))
        lines += [T(f"- Together: {rs(g['required_monthly_total'])} a month; left over each month now: {rs(g['available_monthly'])}",
                    f"- कुल: हर महीने {rs(g['required_monthly_total'])}; अभी हर महीने बचत: {rs(g['available_monthly'])}"),
                  "", T("**What this means**", "**इसका मतलब**"),
                  T("Your current surplus covers all of them." if g["status"] == "fits" else
                    f"Your goals need {rs(g['gap_monthly'])} a month more than is left over, so some dates or amounts must change.",
                    "आपकी अभी की बचत सब लक्ष्यों के लिए काफ़ी है।" if g["status"] == "fits" else
                    f"लक्ष्यों के लिए हर महीने {rs(g['gap_monthly'])} ज़्यादा चाहिए, इसलिए कुछ तारीख़ें या रकम बदलनी होंगी।")]
        return "\n".join(top + lines + _goal_assumptions(g, result, T, mn))
    src = {"confirmed": T("on record", "रिकॉर्ड में"), "stated_now": T("as you told me", "आपके बताए अनुसार"),
           "user": T("savings you confirmed", "आपकी बताई बचत"),
           "statement_balance": T("this statement's closing balance", "इस स्टेटमेंट का अंतिम बैलेंस")}[g["saved_source"]]
    name = g["goal"] or T("new target", "नया लक्ष्य")
    lines = [T(f"**Your goal: {name}**", f"**आपका लक्ष्य: {name}**"),
             T(f"- Target amount: {rs(g['target_amount'])}", f"- लक्ष्य राशि: {rs(g['target_amount'])}")
             + (T(f" (proposed; saved target {rs(g['saved_target_amount'])})", f" (प्रस्तावित; सहेजा लक्ष्य {rs(g['saved_target_amount'])})")
                if "target_amount" in g["proposed"] else ""),
             T(f"- Already saved for it: {rs(g['saved'])} ({src})", f"- इसके लिए पहले से बचत: {rs(g['saved'])} ({src})"),
             T(f"- Remaining: {rs(g['remaining'])}", f"- बाकी: {rs(g['remaining'])}")]
    if g["deadline"]:
        lines.append(T(f"- Deadline: {mn(g['deadline'])}", f"- समय-सीमा: {mn(g['deadline'])}")
                     + (T(f" (proposed; your saved deadline is {mn(g['saved_deadline'])})",
                          f" (प्रस्तावित; सहेजी समय-सीमा {mn(g['saved_deadline'])})") if "deadline" in g["proposed"] and g["saved_deadline"] else ""))
    if g.get("periods") and g["periods"] > 0:
        lines.append(T(f"- Monthly contributions: {g['periods']} (from {mn(g['first_contribution_month'])} to {mn(g['deadline'])})",
                       f"- मासिक योगदान: {g['periods']} ({mn(g['first_contribution_month'])} से {mn(g['deadline'])} तक)"))
    st = g["status"]
    if st == "funded":
        meaning = T("This goal is already fully funded; no more monthly saving is needed for it.",
                    "यह लक्ष्य पूरा हो चुका है; इसके लिए और बचत की ज़रूरत नहीं।")
    elif st == "deadline_passed":
        meaning = T(f"{mn(g['deadline'])} is not after your statement month, so there is no time left to save. "
                    "Pick a later month and ask again.",
                    f"{mn(g['deadline'])} आपके स्टेटमेंट के महीने के बाद नहीं है। कोई बाद का महीना चुनकर फिर पूछिए।")
    elif g["mode"] == "required":
        lines.append(T(f"- **Required each month: {rs(g['required_monthly'])}**", f"- **हर महीने ज़रूरी बचत: {rs(g['required_monthly'])}**"))
        if g.get("required_monthly_at_saved_deadline") is not None:
            lines.append(T(f"- At your saved deadline ({mn(g['saved_deadline'])}): {rs(g['required_monthly_at_saved_deadline'])} a month",
                           f"- सहेजी समय-सीमा ({mn(g['saved_deadline'])}) पर: हर महीने {rs(g['required_monthly_at_saved_deadline'])}"))
        avail = T(f"You have {rs(g['available_monthly'])} left over each month, and your other goals need "
                  f"{rs(g['other_goals_monthly'])} a month.",
                  f"आपके पास हर महीने {rs(g['available_monthly'])} बचते हैं, और दूसरे लक्ष्यों को हर महीने {rs(g['other_goals_monthly'])} चाहिए।")
        meaning = avail + " " + {
            "fits": T("This fits in your current plan.", "यह आपकी अभी की योजना में संभव है।"),
            "fits_alone": T("It fits only if your other goals wait.", "यह तभी संभव है जब दूसरे लक्ष्य रुकें।"),
            "does_not_fit": T(f"It does not fit: you would be short by {rs(g.get('shortfall_monthly', 0))} a month.",
                              f"यह संभव नहीं: हर महीने {rs(g.get('shortfall_monthly', 0))} कम पड़ेंगे।")}[st]
        if st in ("fits_alone", "does_not_fit"):
            meaning += " " + (T(f"Putting all of it into this goal, the earliest you reach it is {mn(g['earliest_month'])}.",
                                f"सारी बचत इसी में लगाएँ तो सबसे जल्दी {mn(g['earliest_month'])} तक।")
                              if g.get("earliest_month") else
                              T("At your current surplus this goal is not reachable.", "अभी की बचत पर यह लक्ष्य संभव नहीं।"))
    elif g["mode"] == "projection":
        lines += [T(f"- Saving {rs(g['contribution_used'])} a month", f"- हर महीने {rs(g['contribution_used'])} बचाकर"),
                  T(f"- **By {mn(g['deadline'])}: {rs(g['projected'])}**", f"- **{mn(g['deadline'])} तक: {rs(g['projected'])}**")]
        meaning = (T("That reaches the target.", "यह लक्ष्य तक पहुँचता है।") if g["reaches_target"] else
                   T(f"That is {rs(g['short_by'])} short of the target.", f"यह लक्ष्य से {rs(g['short_by'])} कम है।"))
    elif g["mode"] == "extra":
        lines += [T(f"- Saving now: {rs(g['contribution_used'])} a month; reached {mn(g['reach_month_now'])}",
                    f"- अभी: हर महीने {rs(g['contribution_used'])}; पूरा होगा {mn(g['reach_month_now'])}"),
                  T(f"- **With {rs(g['extra_contribution'])} more ({rs(g['new_contribution'])} a month): reached {mn(g['reach_month_after'])}**",
                    f"- **{rs(g['extra_contribution'])} ज़्यादा ({rs(g['new_contribution'])} हर महीने): पूरा होगा {mn(g['reach_month_after'])}**")]
        meaning = (T(f"That is {g['months_sooner']} months sooner.", f"यानी {g['months_sooner']} महीने पहले।")
                   if g.get("months_sooner") else "") + (" " + T("It is more than your monthly surplus allows.", "यह आपकी मासिक बचत से ज़्यादा है।")
                                                         if st == "does_not_fit" else "")
    else:   # missed
        lines.append(T(f"- Saving {rs(g['contribution_used'])} a month, missing {g['missed_months']} months",
                       f"- हर महीने {rs(g['contribution_used'])}, {g['missed_months']} महीने छूटने पर"))
        if g.get("at_deadline_after_miss") is not None:
            lines.append(T(f"- **By {mn(g['deadline'])}: {rs(g['at_deadline_after_miss'])} instead of {rs(g['at_deadline_normal'])}**",
                           f"- **{mn(g['deadline'])} तक: {rs(g['at_deadline_normal'])} के बजाय {rs(g['at_deadline_after_miss'])}**"))
        meaning = (T(f"You would be {rs(g['short_by_at_deadline'])} short at the deadline. ", f"समय-सीमा पर {rs(g['short_by_at_deadline'])} कम पड़ेंगे। ")
                   if g.get("short_by_at_deadline") else "")
        if g.get("catch_up_monthly") is not None and g.get("short_by_at_deadline"):
            meaning += T(f"To still make it, save {rs(g['catch_up_monthly'])} a month for the remaining {g['periods_left']} months.",
                         f"फिर भी पूरा करने के लिए बचे {g['periods_left']} महीनों में हर महीने {rs(g['catch_up_monthly'])} बचाइए।")
        if g.get("reach_month_after"):
            meaning += " " + T(f"At the same pace you would reach it in {mn(g['reach_month_after'])}.",
                               f"इसी रफ़्तार से यह {mn(g['reach_month_after'])} में पूरा होगा।")
    lines += ["", T("**What this means**", "**इसका मतलब**"), meaning.strip()]
    if g["hypothetical"]:
        lines.append(T("This is a hypothetical calculation: your saved goal has not changed.",
                       "यह एक काल्पनिक हिसाब है: आपका सहेजा लक्ष्य नहीं बदला है।"))
    return "\n".join(top + lines + _goal_assumptions(g, result, T, mn))


def _goal_assumptions(g, result, T, mn):
    ret = (T(f"Savings grow {g['returns_pct']}% a year, as you asked.", f"आपके कहने पर बचत पर {g['returns_pct']}% सालाना बढ़त मानी गई।")
           if g.get("returns_pct") else T("No investment returns are assumed.", "निवेश पर कोई रिटर्न नहीं माना गया।"))
    unknown = (T(" Goals with no saved amount on record are counted from nothing: ", " जिन लक्ष्यों की बचत दर्ज नहीं, उन्हें शून्य से गिना गया: ")
               + ", ".join(g["other_goals_unknown_saved"]) + ".") if g.get("other_goals_unknown_saved") else ""
    return ["", T("_Assumptions: equal contributions at the end of each month. ", "_मान्यताएँ: हर महीने के अंत में बराबर योगदान। ")
            + ret + unknown + "_"]


def template_answer(result, lang):
    """Fixed wording with the engine's numbers, for when Claude is down or keeps getting numbers wrong.
    Every number is copied from the engine result. safe_to_spend changes nothing, so it never says "after the
    change"; what-ifs say what changed and by how much."""
    if "error" in result:
        return ("जानकारी अधूरी है: " if lang == "hi" else "Missing details: ") + ", ".join(result.get("missing", []))
    if result.get("question_type") == "goal_plan":
        return goal_answer(result, lang)
    hi = lang == "hi"
    rs = lambda n: ("−" if n < 0 else "") + "₹" + inr(abs(n))
    bd, ch, x = result["breakdown"], result["change"], result["extra"]
    side = result["scenario" if ch["is_what_if"] else "baseline"]   # safe_to_spend changes nothing: today's month
    ef = side["emergency_fund"]
    late = [g["goal"] for g in side["goals"] if g["status"] != "on_track"]   # the same goal statuses the page shows
    top = (["⚠ " + result["data_warning"]] if result.get("data_warning") else [])
    if result.get("overdrawn_by"):
        top.append(f"⚠ खाता {rs(result['overdrawn_by'])} से ओवरड्रॉन है (बैलेंस शून्य से कम)।" if hi else
                   f"⚠ Your account is overdrawn by {rs(result['overdrawn_by'])} (the balance is below zero).")
    # every deduction named, in the order of the one chain (engine.breakdown): nothing silently subtracted
    FIX = {"rent": ("Rent", "किराया"), "emis": ("loan EMI", "लोन EMI"), "family": ("money sent home", "घर भेजे पैसे"),
           "credit_card_bill": ("card bill", "कार्ड बिल")}
    fixed = ", ".join(f"{FIX[f['item']][hi]} {rs(f['amount'])}" for f in bd.get("fixed", []))
    when = month_name(ch.get("starts_ym"), lang) if ch.get("starts_ym") else None
    if hi:
        lines = [f"- आमदनी {rs(bd['income'])}। " + (f"{fixed}, यानी तय खर्चों के बाद {rs(bd['left_after_obligations'])} बचते हैं।"
                                                    if fixed else "कोई तय खर्च नहीं।"),
                 f"- रोज़ का खर्च {rs(bd['spending'])}" + (f" और SIP {rs(bd['sip'])}" if bd["sip"] else "")
                 + f", तो हर महीने {rs(bd['surplus'])} बचते हैं।"]
        if ch["is_what_if"]:
            span = f" ({when} से)" if when else f" ({ch['for_months']} महीनों के लिए)" if ch.get("for_months") else ""
            lines.append(f"- इस बदलाव के साथ{span}: {rs(ch['surplus_after'])} (अंतर: {rs(ch['difference'])})")
        else:
            why = {"obligations_exceed_income": " (तय भुगतान आमदनी से ज़्यादा हैं)",
                   "goal_saving_exceeds_what_is_left": " (बची रकम लक्ष्यों की बचत में चली जाती है)"}
            lines.append(f"- इस महीने सुरक्षित खर्च: {rs(x['safe_to_spend'])} = {rs(bd['left_after_obligations'])}"
                         + (f" − SIP {rs(x['sip'])}" if x.get("sip") else "") + f" − लक्ष्यों की बचत {rs(x['required_monthly_saving'])}"
                         + "".join(why[w] for w in x["why_zero"]))
        lines += [f"- इमरजेंसी फंड: {rs(ef['current'])}, लक्ष्य {rs(ef['target'])}, यानी {ef['cover_months']} महीने का खर्च"
                  if ef["current"] is not None else
                  f"- इमरजेंसी फंड: जमा रकम की पुष्टि नहीं हुई (₹0 से गिना गया), लक्ष्य {rs(ef['target'])}",
                  "- देर से पूरे होने वाले लक्ष्य: " + (", ".join(late) or "कोई नहीं")]
        head = "आपके आँकड़ों से आपका महीना:"
    else:
        lines = [f"- Money in {rs(bd['income'])}. " + (f"{fixed}, so {rs(bd['left_after_obligations'])} is left after fixed costs."
                                                      if fixed else "No fixed costs."),
                 f"- Day-to-day spending {rs(bd['spending'])}" + (f" and SIP {rs(bd['sip'])}" if bd["sip"] else "")
                 + (f", so {rs(bd['surplus'])} is left over each month." if bd["surplus"] >= 0
                    else f", so you are short by {rs(bd['shortfall'])} each month.")]
        if ch["is_what_if"]:
            span = f" (from {when})" if when else f" (for {ch['for_months']} months)" if ch.get("for_months") else ""
            lines.append(f"- With this change{span}: {rs(ch['surplus_after'])} a month (difference: {rs(ch['difference'])})")
        else:
            why = {"obligations_exceed_income": " (fixed payments already take more than your income)",
                   "goal_saving_exceeds_what_is_left": " (what is left is needed for goal saving)"}
            lines.append(f"- Safe to spend this month: {rs(x['safe_to_spend'])} = {rs(bd['left_after_obligations'])} left after fixed costs"
                         + (f" − SIP {rs(x['sip'])}" if x.get("sip") else "") + f" − goal saving {rs(x['required_monthly_saving'])}"
                         + "".join(why[w] for w in x["why_zero"]))
        lines += [f"- Emergency fund: {rs(ef['current'])} of a {rs(ef['target'])} target, {ef['cover_months']} months of costs"
                  if ef["current"] is not None else
                  f"- Emergency fund: savings not confirmed (counted from ₹0), {rs(ef['target'])} target",
                  "- Goals not on track: " + (", ".join(late) or "none")]
        head = "Here is your month, from your numbers:"
    # what-ifs: the engine's notes (how long the change lasts, what is not modelled), in the answer's language
    notes = result.get("notes_hi" if hi else "notes") or []
    if ch["is_what_if"] and notes:
        lines += ["", ("_ध्यान दें: " if hi else "_Notes: ") + " ".join(notes) + "_"]
    return "\n".join(top + [head] + lines)


def _text(resp):
    return "".join(b.text for b in resp.content if b.type == "text").strip()


def understand(profile, question, client=None):
    """Step 1: Claude reads the question and returns the scenario type and inputs. No maths yet,
    so the user can check "here is what I understood" first."""
    client = client or _client()
    messages = [{"role": "user", "content": (
        f"Step: reading the question.\n\nProfile:\n{json.dumps(profile, ensure_ascii=False)}\n\n"
        f"Question: {question}")}]
    resp = _call(client, messages, tools=[TOOL], effort="low")
    calls = [b for b in resp.content if b.type == "tool_use"]
    if not calls:  # tool_choice can't be forced on this model, so ask once more
        messages += [{"role": "assistant", "content": resp.content},
                     {"role": "user", "content": "Call run_scenario with the inputs."}]
        resp = _call(client, messages, tools=[TOOL], effort="low")
        calls = [b for b in resp.content if b.type == "tool_use"]
    if not calls:
        return {"error": "not_understood", "message": _text(resp)}
    inp = dict(calls[0].input)
    return {"question_type": inp.pop("question_type"), "params": inp}


def explain(profile, question, engine, client=None):
    """Step 2: Claude explains the engine's numbers. Checked by code; one retry, then a fixed template."""
    lang = profile["language"]
    out = {"answer": None, "regenerated": False, "fallback": None}
    if "error" in engine:
        out["answer"] = template_answer(engine, lang)
        return out
    try:
        client = client or _client()
        messages = [{"role": "user", "content": (
            f"Step: explaining an engine result.\n\nAnswer language: {lang}\n\nQuestion: {question}\n\n"
            f"Profile:\n{json.dumps(profile, ensure_ascii=False)}\n\n"
            f"Engine result:\n{json.dumps(engine, ensure_ascii=False)}")}]
        for attempt in range(2):
            resp = _call(client, messages)
            if resp.stop_reason == "refusal":
                raise RuntimeError("refusal")
            text = _text(resp)
            bad = unknown_numbers(text, engine, profile, question)
            if not bad and language_ok(text, lang):
                out["answer"] = text
                return out
            out["regenerated"] = True
            messages += [{"role": "assistant", "content": resp.content}, {"role": "user", "content": (
                f"Rewrite the answer. Problems: numbers not in the engine result {bad}; "
                f"language must be {lang}. Copy numbers exactly from the engine result.")}]
        out.update(answer=template_answer(engine, lang), fallback="number_or_language_check")
    except (anthropic.APIError, RuntimeError) as e:   # includes NotConfigured
        out.update(answer=template_answer(engine, lang), fallback=unavailable(e))
    return out


def answer(profile, question=None, client=None):
    """Both steps in one go, for the CLI and the eval."""
    question = question or profile["question"]
    out = {"question": question, "language": profile["language"], "question_type": None, "params": None,
           "engine": None, "answer": None, "regenerated": False, "fallback": None}
    try:
        u = understand(profile, question, client)
    except (anthropic.APIError, RuntimeError) as e:
        out.update(answer="AI explanation unavailable; question could not be read.", fallback=unavailable(e))
        return out
    if "error" in u:
        out.update(answer=u["message"], fallback="no_tool_call")
        return out
    params = u["params"]
    if u["question_type"] == "goal_plan":   # same goal matching as the web API
        from .web import clean_params, resolve_goal
        params, _ = resolve_goal(profile, question, clean_params(params))
    else:
        params = {k: params[k] for k in ("amount", "hike_pct", "city", "rate_pct", "years", "start_in_months")}
    out.update(u, engine=run_scenario(profile, u["question_type"], **params))
    out.update(explain(profile, question, out["engine"], client))
    return out
