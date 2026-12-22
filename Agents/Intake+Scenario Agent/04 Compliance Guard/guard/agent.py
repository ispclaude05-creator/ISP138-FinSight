"""Compliance Guard: approve, reject or escalate a draft. It never rewrites it (ADR-0009).
Deterministic rules first, then a model judgement on whether the draft reads as advice. Fails closed."""
import json
import os

import anthropic

from . import config as C
from . import rules

SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["verdict", "reasons"],
    "properties": {"verdict": {"type": "string", "enum": ["approve", "reject", "escalate"]},
                   "reasons": {"type": "array", "items": {"type": "string"}}},
}

SYSTEM = """You are FinSight's Compliance Guard. FinSight is an education-only planning tool for young salaried
Indians; it is not a SEBI-registered investment adviser. You review one draft answer written by another agent.
You never rewrite it: you only return a verdict.

approve: the draft explains the user's own numbers and situation, in plain language, as education.
reject: the draft recommends, ranks or names a specific fund, stock, policy, loan, bank or provider; tells the user
  to buy, sell, redeem or switch a product; promises returns; gives tax or legal advice as fact; uses numbers that
  are not in the engine result; or is not in the requested language. Give short reasons the writer can fix.
escalate: the user's question itself needs personalised product advice that only a SEBI-registered investment
  adviser may give, so no rewrite could answer it.

General steps ("build an emergency fund first", "keep EMIs below half of income") are education, not advice."""


def _client():
    if not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
        raise RuntimeError("not_configured")
    return anthropic.Anthropic(max_retries=2, timeout=90)


def judge(draft, engine, question, lang, client):
    resp = client.beta.messages.create(
        model=C.MODEL, max_tokens=8000, system=SYSTEM,
        messages=[{"role": "user", "content": (
            f"Answer language: {lang}\n\nUser question: {question}\n\n"
            f"Engine result:\n{json.dumps(engine, ensure_ascii=False)}\n\nDraft answer:\n{draft}")}],
        thinking={"type": "adaptive"}, output_config={"effort": C.EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
    )
    if resp.stop_reason != "end_turn":
        raise RuntimeError(f"guard stopped: {resp.stop_reason}")
    out = json.loads("".join(b.text for b in resp.content if b.type == "text"))
    return {"verdict": out["verdict"], "reasons": out["reasons"][:5]}


def review(draft, engine, profile, question, lang, client=None):
    """Returns {verdict, reasons, checked_by}; verdict is approve, reject or escalate."""
    if rules.asks_for_product(question):
        return {"verdict": "escalate", "reasons": ["the question asks which product to choose"], "checked_by": "rules"}
    if reasons := rules.check(draft, engine, profile, question, lang):
        return {"verdict": "reject", "reasons": reasons, "checked_by": "rules"}
    try:
        return {**judge(draft, engine, question, lang, client or _client()), "checked_by": "rules+model"}
    except (anthropic.APIError, RuntimeError, TypeError, ValueError, KeyError) as e:  # fail closed
        # fail closed, but say so: an error is not a rejection of the draft's content
        return {"verdict": "reject", "reasons": [f"guard unavailable ({type(e).__name__})"], "checked_by": "rules",
                "unavailable": True, "error": type(e).__name__}


def check_question(question, lang="en"):
    """For the Get Expert Financial Inputs page: can FinSight answer this, or is it for a SEBI-registered adviser?"""
    if rules.asks_for_product(question):
        return {"verdict": "escalate", "message": C.ESCALATION["hi" if lang == "hi" else "en"]}
    return {"verdict": "approve", "message": "FinSight can explain this with your own numbers. Ask it on Check your financial future."
            if lang != "hi" else "FinSight आपके अपने आँकड़ों से यह समझा सकता है। इसे ‘अपना वित्तीय भविष्य देखें’ पर पूछें।"}
