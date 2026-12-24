"""HTTP-facing logic shared by the Vercel function (api/ask.py) and the local server (serve.py).
Everything from the browser is untrusted: rebuild the profile from known fields only."""
import json
import math
import os
import re
from datetime import date

from . import agent, reader, sarvam
from . import config as C
from .engine import GOAL_MODES, QUESTION_TYPES, _mi, run_scenario
from .engine import _ym as _ymi
from .reader import match_goal

MAX_BODY = 600_000      # the chat also sends this tab's confirmed transactions
MAX_LINES = 3000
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


def _day(v):
    """An ISO date (the statement's printed first or last day), or None."""
    try:
        return date.fromisoformat(v).isoformat() if isinstance(v, str) and len(v) == 10 else None
    except ValueError:
        return None


def clean_profile(d, min_goals=1):
    if not isinstance(d, dict):
        raise ValueError("profile missing")
    g = lambda *keys: _dig(d, keys)
    goals = g("goals") or []
    if not isinstance(goals, list) or not min_goals <= len(goals) <= 8:
        raise ValueError(f"add {min_goals} to 8 goals")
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
        "period": {"end": _ym(g("period", "end"), "period.end"), "first_day": _day(g("period", "first_day")),
                   "last_day": _day(g("period", "last_day"))},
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
    # monthly_change inputs: {budget field: change in ₹ a month}, optionally for a number of months
    ch = p.get("changes") if isinstance(p.get("changes"), dict) else {}
    out["changes"] = {k: _signed(v, f"change to {k}") for k, v in ch.items()
                      if k in ("income", "rent", "emis", "family", "spending", "sip") and v not in (None, "")} or None
    out["for_months"] = int(_num(p["for_months"], "for_months", hi=120)) if given("for_months") else None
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


META_STATUS = ("statement", "confirmed", "edited", "profile", "missing")
PENDING = ("confirm_field", "ask_field", "confirm_sip", "ask_sip", "slot", "goal_draft", "confirm_goal")


def _goal_draft(g):
    g = g if isinstance(g, dict) else {}
    return {"name": _text(g["name"], "goal name", 60) if g.get("name") else None,
            "target_amount": _num(g["target_amount"], "goal amount") if g.get("target_amount") not in (None, "") else None,
            "target_date": _ym(g["target_date"], "goal date") if g.get("target_date") else None,
            "saved_amount": _num(g["saved_amount"], "saved") if g.get("saved_amount") not in (None, "") else None}


def clean_context(c):
    """The conversation state the page sends back. Rebuilt from known fields only, like the profile."""
    from intake.facts import FIELDS
    c = c if isinstance(c, dict) else {}
    out = {"asked": [a for a in (c.get("asked") or [])[:20] if isinstance(a, str) and (a in FIELDS or a == "goals")],
           "last": None, "pending": None}
    last = c.get("last") if isinstance(c.get("last"), dict) else {}
    if last.get("kind") == "ledger":
        out["last"] = {"kind": "ledger", "what": last.get("what") if last.get("what") in ("spending", "biggest", "income", "recurring") else "spending",
                       "cats": [x for x in (last.get("cats") or [])[:20] if isinstance(x, str)],
                       "months": [m for m in (last.get("months") or [])[:24] if isinstance(m, str) and _YM.match(m)],
                       "label": _text(last.get("label") or "", "label", 40)}
    pd = c.get("pending") if isinstance(c.get("pending"), dict) else {}
    t = pd.get("type")
    if t in PENDING:
        q = {"type": t}
        if t in ("confirm_field", "ask_field"):
            if pd.get("field") not in FIELDS or pd["field"] == "sip.status":
                return out
            q["field"] = pd["field"]
            if t == "confirm_field":
                q["value"] = _num(pd.get("value"), "value")
        elif t == "confirm_sip":
            q["value"] = _num(pd.get("value"), "value")
        elif t == "slot":
            if pd.get("qtype") not in QUESTION_TYPES or not isinstance(pd.get("need"), list) or not pd["need"]:
                return out
            q.update(qtype=pd["qtype"], params=clean_params(pd.get("params")), need=[str(n)[:30] for n in pd["need"][:5]],
                     choices=[_text(x, "goal", 60) for x in (pd.get("choices") or [])[:8] if isinstance(x, str)])
            d = pd.get("direction") if isinstance(pd.get("direction"), dict) else {}
            q["direction"] = {k: 1 if v > 0 else -1 for k, v in d.items()
                              if k in ("income", "rent", "emis", "family", "spending", "sip") and isinstance(v, (int, float))} or {"income": 1}
            if pd.get("absolute") in ("rent", "spending", "family", "emis"):
                q["absolute"] = pd["absolute"]
        elif t in ("goal_draft", "confirm_goal"):
            q["goal"] = _goal_draft(pd.get("goal"))
            if t == "goal_draft":
                q["need"] = [n for n in (pd.get("need") or []) if n in ("name", "target_amount", "target_date", "saved_amount")][:4] or ["name"]
                q["soft"] = pd.get("soft") is True
        out["pending"] = q
    return out


def chat(body, profile, explain):
    from intake.web import clean_lines   # the Intake agent's own validation of transaction lines
    from .assistant import respond
    lines = body.get("lines") or []
    if not isinstance(lines, list) or len(lines) > MAX_LINES:
        raise ValueError(f"send at most {MAX_LINES} transactions")
    lines = clean_lines(lines) if lines else []
    meta = body.get("meta") if isinstance(body.get("meta"), dict) else {}
    meta = {k: {"status": v.get("status")} for k, v in meta.items()
            if isinstance(v, dict) and v.get("status") in META_STATUS and isinstance(k, str) and len(k) < 40}
    message = _text(body["message"], "message", MAX_QUESTION) if body.get("message") else ""   # "": start of a chat
    # the rules read the user's own words first; Sarvam is asked only if they can't (see assistant.respond)
    return respond(profile, lines, meta, clean_context(body.get("context")), message, explain=explain, translate=sarvam.translate)


def handle(raw: bytes, explain=None):
    """Returns (status, json-able dict). explain: the combined site passes the Explainer + Compliance Guard pipeline."""
    if len(raw) > MAX_BODY:
        return 413, {"error": "request too large"}
    try:
        body = json.loads(raw or b"{}")
        code = os.environ.get("ACCESS_CODE")  # optional: keeps strangers from spending your API credit
        if code and body.get("access_code") != code:
            return 401, {"error": "wrong access code"}
        profile = clean_profile(body.get("profile"), min_goals=0 if body.get("action") == "chat" else 1)   # the chat asks for goals
        question = _text(body.get("question"), "question", MAX_QUESTION) if body.get("action") != "chat" else ""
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
        if body.get("action") == "chat":
            return 200, chat(body, profile, explain)
        raise ValueError("action must be understand, run or chat")
    except (ValueError, json.JSONDecodeError) as e:
        return 400, {"error": str(e)}
    except (agent.anthropic.APIError, RuntimeError) as e:
        return 503, {"error": "claude_unavailable", "detail": agent.unavailable(e)}
