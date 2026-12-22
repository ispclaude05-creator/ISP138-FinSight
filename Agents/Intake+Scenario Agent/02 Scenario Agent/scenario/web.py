"""HTTP-facing logic shared by the Vercel function (api/ask.py) and the local server (serve.py).
Everything from the browser is untrusted: rebuild the profile from known fields only."""
import json
import math
import os
import re

from . import agent, reader, sarvam
from . import config as C
from .engine import GOAL_MODES, QUESTION_TYPES, _mi, run_scenario
from .engine import _ym as _ymi
from .reader import match_goal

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
        "goals": [_goal(x) for x in goals if isinstance(x, dict)],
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


def _goal(x):
    """A confirmed goal. Saved-so-far and a monthly contribution are optional: when absent they are unknown,
    never assumed (the engine asks for them)."""
    g = {"name": _text(x.get("name"), "goal name", 60),
         "target_amount": _num(x.get("target_amount"), "goal amount"),
         "target_date": _ym(x.get("target_date"), "goal date")}
    for k, label in (("saved_amount", "amount saved for the goal"), ("monthly_contribution", "goal contribution")):
        if x.get(k) not in (None, ""):
            g[k] = _num(x[k], label)
    if x.get("sip_linked") is True:
        g["sip_linked"] = True
    if x.get("kind") in ("predefined", "custom"):   # picker labels only: not used by the engine
        g["kind"] = x["kind"]
    if isinstance(x.get("category"), str) and x["category"].strip():
        g["category"] = x["category"].strip()[:40]
    return g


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
    # goal_plan inputs
    for k in ("target_amount", "saved", "contribution", "extra_contribution"):
        out[k] = _num(p[k], k) if given(k) else None
    for k in ("missed_months", "in_months"):
        out[k] = int(_num(p[k], k, hi=600)) if given(k) else None
    out["shift_months"] = int(p["shift_months"]) if given("shift_months") and isinstance(p["shift_months"], (int, float)) \
        and abs(p["shift_months"]) <= 600 else None
    out["deadline"] = _ym(p["deadline"], "deadline") if given("deadline") else None
    out["goal"] = _text(p["goal"], "goal", 60) if given("goal") else None
    out["mode"] = p["mode"] if p.get("mode") in GOAL_MODES else None
    out["contribution_per"] = "year" if p.get("contribution_per") == "year" else "month"
    out["with_returns"] = p.get("with_returns") is True
    return out


def resolve_goal(profile, question, params):
    """Turns what the reader found into engine inputs, using the confirmed profile:
    - the goal: the one named (by the AI) or meant (by the words or the target amount); several equal matches
      are returned as choices for the user, never guessed
    - "in 18 months" -> a deadline month counted from the plan start
    Returns (params, extra info for the page)."""
    p, info = dict(params), {}
    names = [g["name"] for g in profile["goals"]]
    if p.get("mode") == "feasibility":
        p.pop("in_months", None)
        return p, info
    if p.get("goal") not in names:
        found = match_goal(p.get("goal") or question, profile["goals"])
        if not found and p.get("goal"):
            found = match_goal(question, profile["goals"])
        if not found and len(names) == 1 and not p.get("target_amount"):
            found = names    # "my goal" with only one goal on record
        if len(found) == 1:
            p["goal"] = found[0]
        else:
            p["goal"] = None
            if not p.get("target_amount") or found:
                info["choose_goal"] = found or names      # ask which goal; only the plausible ones if any
    if p.get("in_months") and not p.get("deadline"):
        start = _mi(profile["period"]["end"]) + 1
        p["deadline"] = _ymi(start + p["in_months"] - 1)
    p.pop("in_months", None)
    g = next((x for x in profile["goals"] if x["name"] == p.get("goal")), None)
    if g and p.get("shift_months") and not p.get("deadline"):   # "six months earlier" -> a proposed month
        p["deadline"] = _ymi(_mi(g["target_date"]) + p["shift_months"])
        p["shift_months"] = None
    if g:
        info["goal"] = {k: g.get(k) for k in ("name", "target_amount", "target_date", "saved_amount", "monthly_contribution")}
        info["goal"]["saved_known"] = g.get("saved_amount") is not None or g["name"].lower().startswith("emergency fund")
    return p, info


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
                out = {**agent.understand(profile, question), "reader": "claude"}
            except (agent.anthropic.APIError, RuntimeError):  # no AI (or not configured): the rules read it
                out = {**reader.read(question), "reader": "rules"}
            if out.get("question_type") == "goal_plan":
                out["params"], info = resolve_goal(profile, question, clean_params(out["params"]))
                out.update(info)
            elif "error" in out and "topic" not in out:
                out.update(reader.topic(reader.fix_spelling(question.lower())))
            return 200, {**out, "defaults": DEFAULTS}
        if body.get("action") == "run":
            qtype = body.get("question_type")
            if qtype not in QUESTION_TYPES:
                raise ValueError("unknown question type")
            params = clean_params(body.get("params"))
            if qtype == "goal_plan":
                params, _ = resolve_goal(profile, question, params)
            else:   # goal inputs mean nothing to the other scenarios
                params = {k: params[k] for k in ("amount", "hike_pct", "city", "rate_pct", "years", "start_in_months")}
            engine = run_scenario(profile, qtype, **params)
            return 200, {"engine": engine, **(explain or agent.explain)(profile, question, engine)}
        raise ValueError("action must be understand or run")
    except (ValueError, json.JSONDecodeError) as e:
        return 400, {"error": str(e)}
    except (agent.anthropic.APIError, RuntimeError) as e:
        return 503, {"error": "claude_unavailable", "detail": agent.unavailable(e)}
