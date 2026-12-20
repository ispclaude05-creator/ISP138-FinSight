"""Claude layer: read the question, pick the scenario and its inputs (tool call), run the engine,
explain the engine's numbers in the user's language. Claude never does the maths."""
import json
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
        "emergency fund), safe_to_spend (how much can be spent this month and still reach the goals). "
        "If the result has error=missing_info, ask the user for exactly those details."
    ),
    "strict": True,
    "input_schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["question_type", "amount", "hike_pct", "city", "rate_pct", "years", "start_in_months"],
        "properties": {
            "question_type": {"type": "string", "enum": QUESTION_TYPES},
            "amount": {"type": ["number", "null"], "description": "Rupees, as a plain number"},
            "hike_pct": {"type": ["number", "null"]},
            "city": {"type": ["string", "null"]},
            "rate_pct": {"type": ["number", "null"]},
            "years": {"type": ["integer", "null"]},
            "start_in_months": {"type": ["integer", "null"]},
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
3. Assumptions: one line listing the assumptions and notes from the engine result.
4. Next step: one practical step the user can take.

If the engine result has data_warning, start the answer with a line beginning "⚠" that says the statement
looks incomplete and the numbers may change, and soften the verdict accordingly.

Rules: education and planning only. Never name or suggest a specific fund, stock, insurance policy, bank or
loan product, and never tell the user to buy, sell or redeem anything. FinSight cannot move money."""


def _client():
    return anthropic.Anthropic(max_retries=2, timeout=120)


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


def template_answer(result, lang):
    """Fixed wording with the engine's numbers, for when Claude is down or keeps getting numbers wrong."""
    if "error" in result:
        return ("जानकारी अधूरी है: " if lang == "hi" else "Missing details: ") + ", ".join(result.get("missing", []))
    b = result["baseline"]["monthly"]
    s = result["scenario"].get("monthly_from_month", result["scenario"])["monthly"]  # home loan: after the EMI starts
    late = [g["goal"] for g in result["scenario"]["goals"] if g["status"] != "on_track"]
    rs = lambda n: ("−" if n < 0 else "") + f"₹{abs(n):,}"
    if lang == "hi":
        lines = [f"- अभी हर महीने बचत: {rs(b['surplus'])}", f"- इस बदलाव के बाद: {rs(s['surplus'])}",
                 f"- इमरजेंसी फंड: {result['scenario']['emergency_fund']['cover_months']} महीने का खर्च",
                 "- देर से पूरे होने वाले लक्ष्य: " + (", ".join(late) or "कोई नहीं")]
        head = "AI व्याख्या अभी उपलब्ध नहीं है। इंजन के आँकड़े:"
    else:
        lines = [f"- Monthly surplus now: {rs(b['surplus'])}", f"- After the change: {rs(s['surplus'])}",
                 f"- Emergency fund cover: {result['scenario']['emergency_fund']['cover_months']} months",
                 "- Goals not on track: " + (", ".join(late) or "none")]
        head = "AI explanation unavailable. Engine numbers:"
    warn = ["⚠ " + result["data_warning"]] if result.get("data_warning") else []
    return "\n".join(warn + [head] + lines)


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
    except (anthropic.APIError, RuntimeError, TypeError) as e:  # TypeError: no API credentials
        out.update(answer=template_answer(engine, lang), fallback=f"claude_unavailable: {type(e).__name__}")
    return out


def answer(profile, question=None, client=None):
    """Both steps in one go, for the CLI and the eval."""
    question = question or profile["question"]
    out = {"question": question, "language": profile["language"], "question_type": None, "params": None,
           "engine": None, "answer": None, "regenerated": False, "fallback": None}
    try:
        u = understand(profile, question, client)
    except (anthropic.APIError, RuntimeError, TypeError) as e:
        out.update(answer="AI explanation unavailable; question could not be read.",
                   fallback=f"claude_unavailable: {type(e).__name__}")
        return out
    if "error" in u:
        out.update(answer=u["message"], fallback="no_tool_call")
        return out
    out.update(u, engine=run_scenario(profile, u["question_type"], **u["params"]))
    out.update(explain(profile, question, out["engine"], client))
    return out
