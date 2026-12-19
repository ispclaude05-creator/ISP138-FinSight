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

Always call run_scenario first. All maths comes from it; never calculate, estimate or round numbers yourself.

Then write a short answer (under 180 words) in the language you are told (en = English; hi = Hindi in
Devanagari script, with digits written 0-9). Structure:
1. Verdict: one sentence answering the question (yes / no / yes, if ...).
2. Key numbers: 3 to 5 bullets, each a number copied exactly from the tool result, written with digits and
   Indian comma grouping (₹1,23,456). No lakh/crore conversions, no new totals, no percentages you derived.
3. Assumptions: one line listing the assumptions and notes from the tool result.
4. Next step: one practical step the user can take.

If the tool result has data_warning, start the answer with a line beginning "⚠" that says the statement
looks incomplete and the numbers may change, and soften the verdict accordingly.

Rules: education and planning only. Never name or suggest a specific fund, stock, insurance policy, bank or
loan product, and never tell the user to buy, sell or redeem anything. FinSight cannot move money."""


def _client():
    return anthropic.Anthropic(max_retries=2, timeout=120)


def _call(client, messages):
    return client.beta.messages.create(
        model=C.MODEL, max_tokens=16000, system=SYSTEM, tools=[TOOL], messages=messages,
        thinking={"type": "adaptive"}, output_config={"effort": C.EFFORT},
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
    b, s = result["baseline"]["monthly"], result["scenario"]["monthly"]
    late = [g["goal"] for g in result["scenario"]["goals"] if g["status"] != "on_track"]
    if lang == "hi":
        lines = [f"- अभी हर महीने बचत: ₹{b['surplus']:,}", f"- इस बदलाव के बाद: ₹{s['surplus']:,}",
                 f"- इमरजेंसी फंड: {result['scenario']['emergency_fund']['cover_months']} महीने का खर्च",
                 "- देर से पूरे होने वाले लक्ष्य: " + (", ".join(late) or "कोई नहीं")]
        head = "AI व्याख्या अभी उपलब्ध नहीं है। इंजन के आँकड़े:"
    else:
        lines = [f"- Monthly surplus now: ₹{b['surplus']:,}", f"- After the change: ₹{s['surplus']:,}",
                 f"- Emergency fund cover: {result['scenario']['emergency_fund']['cover_months']} months",
                 "- Goals not on track: " + (", ".join(late) or "none")]
        head = "AI explanation unavailable. Engine numbers:"
    warn = ["⚠ " + result["data_warning"]] if result.get("data_warning") else []
    return "\n".join(warn + [head] + lines)


def _text(resp):
    return "".join(b.text for b in resp.content if b.type == "text").strip()


def answer(profile, question=None, client=None):
    question = question or profile["question"]
    lang = profile["language"]
    out = {"question": question, "language": lang, "question_type": None, "params": None, "engine": None,
           "answer": None, "regenerated": False, "fallback": None}
    client = client or _client()
    user = (f"Profile:\n{json.dumps(profile, ensure_ascii=False)}\n\nAnswer language: {lang}\n\n"
            f"Question: {question}")
    messages = [{"role": "user", "content": user}]
    try:
        resp = _call(client, messages)
        tool_calls = [b for b in resp.content if b.type == "tool_use"]
        if not tool_calls:  # tool_choice can't be forced on this model, so ask once more
            messages += [{"role": "assistant", "content": resp.content},
                         {"role": "user", "content": "Call run_scenario first."}]
            resp = _call(client, messages)
            tool_calls = [b for b in resp.content if b.type == "tool_use"]
        if not tool_calls:
            out.update(answer=_text(resp), fallback="no_tool_call")
            return out
        results = []
        for tc in tool_calls:
            args = {k: v for k, v in tc.input.items() if k != "question_type"}
            res = run_scenario(profile, tc.input["question_type"], **args)
            results.append({"type": "tool_result", "tool_use_id": tc.id, "content": json.dumps(res, ensure_ascii=False)})
            out.update(question_type=tc.input["question_type"], params=tc.input, engine=res)
        messages += [{"role": "assistant", "content": resp.content}, {"role": "user", "content": results}]
        resp = _call(client, messages)
        if resp.stop_reason == "refusal":
            raise RuntimeError("refusal")
        text = _text(resp)
        bad = unknown_numbers(text, out["engine"], profile, question)
        if bad or not language_ok(text, lang):
            out["regenerated"] = True
            messages += [{"role": "assistant", "content": resp.content}, {"role": "user", "content": (
                f"Rewrite the answer. Problems: numbers not in the tool result {bad}; "
                f"language must be {lang}. Copy numbers exactly from the tool result.")}]
            resp = _call(client, messages)
            text = _text(resp)
            if unknown_numbers(text, out["engine"], profile, question) or not language_ok(text, lang):
                out.update(answer=template_answer(out["engine"], lang), fallback="number_or_language_check")
                return out
        out["answer"] = text
    except (anthropic.APIError, RuntimeError, TypeError) as e:  # TypeError: no API credentials
        out["fallback"] = f"claude_unavailable: {type(e).__name__}"
        out["answer"] = template_answer(out["engine"], lang) if out["engine"] else \
            "AI explanation unavailable; question could not be read."
    return out
