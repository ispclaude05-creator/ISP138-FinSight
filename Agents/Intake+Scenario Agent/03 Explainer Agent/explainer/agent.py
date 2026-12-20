"""Explainer agent: turns the engine's numbers into a short plain-language answer (ADR-0006).
It cannot compute: every number must be copied from the engine result. Its output is only a draft
until the Compliance Guard approves it."""
import json

import anthropic

from . import config as C

SYSTEM = """You are FinSight's Explainer agent. FinSight helps young salaried Indians understand their money.
You get the user's confirmed profile, their question and the result of FinSight's calculation engine.
Explain the engine result; never calculate, estimate, round or convert numbers yourself.

Write under 180 words in the language you are told (en = English; hi = Hindi in Devanagari script, digits 0-9):
1. Verdict: one sentence answering the question (yes / no / yes, if ...).
2. Key numbers: 3 to 5 bullets, each a number copied exactly from the engine result, with Indian comma
   grouping (₹1,23,456). No lakh/crore conversions, no new totals, no percentages you worked out.
3. Assumptions: one line with the engine's assumptions and notes.
4. Next step: one practical, general step.
If the engine result has data_warning, start with a line beginning "⚠" saying the statement looks incomplete.

Education only. Never name, rank or suggest a fund, stock, policy, bank, loan or provider, never tell the user to
buy, sell, redeem or switch anything, and never promise returns. Your draft is checked by a Compliance Guard."""


def client():
    return anthropic.Anthropic(max_retries=2, timeout=120)


def first_message(profile, question, engine):
    return {"role": "user", "content": (
        f"Answer language: {profile['language']}\n\nQuestion: {question}\n\n"
        f"Profile:\n{json.dumps(profile, ensure_ascii=False)}\n\nEngine result:\n{json.dumps(engine, ensure_ascii=False)}")}


def draft(messages, cl):
    """One draft from the conversation so far. Returns (text, assistant content for a rewrite)."""
    resp = cl.beta.messages.create(
        model=C.MODEL, max_tokens=16000, system=SYSTEM, messages=messages,
        thinking={"type": "adaptive"}, output_config={"effort": C.EFFORT},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("refusal")
    return "".join(b.text for b in resp.content if b.type == "text").strip(), resp.content
