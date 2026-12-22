"""HTTP-facing logic shared by the Vercel function (api/ask.py) and the local server (serve.py).
Everything from the browser is untrusted: rebuild the profile from known fields only."""
import json
import math
import os
import re

from . import agent, reader, sarvam
from . import config as C
from .engine import QUESTION_TYPES, run_scenario

MAX_BODY = 64_000
MAX_QUESTION = 500
_YM = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _num(v, name, hi=1e10):
    try:
        x = float(v or 0)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number")
    if not math.isfinite(x) or x < 0 or x > hi:
        raise ValueError(f"{name} is out of range")
    return x


def _ym(v, name):
    if not isinstance(v, str) or not _YM.match(v):
        raise ValueError(f"{name} must look like 2027-11")
    return v


def _text(v, name, limit):
    if not isinstance(v, str) or not v.strip() or len(v) > limit:
        raise ValueError(f"{name} must be 1-{limit} characters")
    return v.strip()


def clean_profile(d):
    if not isinstance(d, dict):
        raise ValueError("profile missing")
    g = lambda *keys: _dig(d, keys)
    goals = g("goals") or []
    if not isinstance(goals, list) or not 1 <= len(goals) <= 8:
        raise ValueError("add 1 to 8 goals")
    sip_status = g("sip", "status") or "none"
    if sip_status not in ("active", "paused", "none"):
        raise ValueError("sip.status must be active, paused or none")
    flags = [f for f in (g("flags") or []) if f in FLAGS]
    status = g("quality", "status")
    status = status if status in QUALITY else None
    quality = {"status": status, "difference": _signed(g("quality", "difference"), "difference"),
               "issues": _texts(g("quality", "issues"), 6, 300)} if status else None
    ef = g("emergency_fund", "amount")
    return {
        "case_id": str(g("case_id") or "custom")[:20],
        "period": {"end": _ym(g("period", "end"), "period.end")},
        "flags": flags,
        # a typed-in profile has no statement to check; an uploaded one carries the intake's quality status
        "reconciles": (status == "reconciled") if status else "balance_mismatch" not in flags,
        "quality": quality,
        "notes": _texts(g("notes"), 8, 200),
        "balances": {"closing": _num(g("balances", "closing"), "bank balance"),
                     "overdrawn_by": _num(g("balances", "overdrawn_by"), "overdraft")},
        "emergency_fund": {"amount": None if ef in (None, "") else _num(ef, "emergency savings")},
        "income": {"salary_monthly": _num(g("income", "salary_monthly"), "salary"),
                   "other_income_monthly": _num(g("income", "other_income_monthly"), "other income")},
        "fixed": {"rent_monthly": _num(g("fixed", "rent_monthly"), "rent"),
                  "emi_monthly_total": _num(g("fixed", "emi_monthly_total"), "EMIs"),
                  "family_monthly_total": _num(g("fixed", "family_monthly_total"), "family support"),
                  "credit_card_bill_monthly": _num(g("fixed", "credit_card_bill_monthly"), "card bill")},
        "spending": {"monthly_total": _num(g("spending", "monthly_total"), "spending")},
        "sip": {"status": sip_status, "monthly": _num(g("sip", "monthly"), "SIP amount")},
        "investments": {"mf_total_value": _num(g("investments", "mf_total_value"), "mutual funds")},
        "goals": [{"name": _text(x.get("name"), "goal name", 60),
                   "target_amount": _num(x.get("target_amount"), "goal amount"),
                   "target_date": _ym(x.get("target_date"), "goal date")} for x in goals if isinstance(x, dict)],
        "language": "hi" if g("language") == "hi" else "en",
    }


FLAGS = ("balance_mismatch", "negative_balance", "statement_incomplete", "credit_card_statement", "currency_not_inr")
QUALITY = ("reconciled", "unreconciled", "incomplete", "extraction_error")


def _signed(v, name):
    if v in (None, ""):
        return None
    x = _num(abs(v) if isinstance(v, (int, float)) else v, name)
    return -x if isinstance(v, (int, float)) and v < 0 else x


def _texts(v, n, limit):
    """Short notes shown back to the same user; anything else is dropped."""
    return [t.strip()[:limit] for t in (v if isinstance(v, list) else [])[:n] if isinstance(t, str) and t.strip()]


def _dig(d, keys):
    for k in keys:
        d = d.get(k) if isinstance(d, dict) else None
    return d


def clean_params(p):
    p = p if isinstance(p, dict) else {}
    out = {}
    given = lambda k: p.get(k) not in (None, "")
    for k in ("amount", "hike_pct", "rate_pct"):
        out[k] = _num(p[k], k) if given(k) else None
    for k in ("years", "start_in_months"):
        out[k] = int(_num(p[k], k, hi=600)) if given(k) else None
    out["city"] = _text(p["city"], "city", 40) if p.get("city") else None
    return out


DEFAULTS = {"rate_pct": C.LOAN_RATE_PCT, "years": C.LOAN_YEARS, "start_in_months": C.LOAN_START_IN_MONTHS,
            "cities": sorted(C.CITY_COST), "goal_return_pct": C.GOAL_RETURN_PCT,
            "emergency_fund_months": C.EMERGENCY_FUND_MONTHS}


def handle(raw: bytes, explain=None):
    """Returns (status, json-able dict). explain: the combined site passes the Explainer + Compliance Guard pipeline."""
    if len(raw) > MAX_BODY:
        return 413, {"error": "request too large"}
    try:
        body = json.loads(raw or b"{}")
        code = os.environ.get("ACCESS_CODE")  # optional: keeps strangers from spending your API credit
        if code and body.get("access_code") != code:
            return 401, {"error": "wrong access code"}
        profile = clean_profile(body.get("profile"))
        question = _text(body.get("question"), "question", MAX_QUESTION)
        if body.get("action") == "understand":
            if profile["language"] == "hi":  # Hindi chosen: Sarvam turns the typed question into English
                question = sarvam.to_english(question)
            try:
                return 200, {**agent.understand(profile, question), "reader": "claude", "defaults": DEFAULTS}
            except (agent.anthropic.APIError, RuntimeError):  # no AI (or not configured): the rules read it
                return 200, {**reader.read(question), "reader": "rules", "defaults": DEFAULTS}
        if body.get("action") == "run":
            qtype = body.get("question_type")
            if qtype not in QUESTION_TYPES:
                raise ValueError("unknown question type")
            engine = run_scenario(profile, qtype, **clean_params(body.get("params")))
            return 200, {"engine": engine, **(explain or agent.explain)(profile, question, engine)}
        raise ValueError("action must be understand or run")
    except (ValueError, json.JSONDecodeError) as e:
        return 400, {"error": str(e)}
    except (agent.anthropic.APIError, RuntimeError) as e:
        return 503, {"error": "claude_unavailable", "detail": agent.unavailable(e)}
