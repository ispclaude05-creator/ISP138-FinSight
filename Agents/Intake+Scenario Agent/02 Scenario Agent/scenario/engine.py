"""Deterministic scenario engine: all the maths, no AI. Same inputs, same numbers, every time."""
from . import config as C

QUESTION_TYPES = ["family_increase", "home_loan", "job_switch", "restart_sip", "pause_sip_for_ef", "safe_to_spend"]


def _mi(ym):  # "2027-11" -> month index
    y, m = map(int, ym[:7].split("-"))
    return y * 12 + m - 1


def _ym(i):
    return f"{i // 12}-{i % 12 + 1:02d}"


def loan_emi(principal, rate_pct, years):
    r, n = rate_pct / 1200, years * 12
    return principal * r * (1 + r) ** n / ((1 + r) ** n - 1)


def loan_for_emi(emi, rate_pct, years):
    r, n = rate_pct / 1200, years * 12
    return emi * ((1 + r) ** n - 1) / (r * (1 + r) ** n)


def months_to_reach(saved, target, monthly):
    """Months of saving `monthly` (growing at GOAL_RETURN_PCT) to turn `saved` into `target`; None if never."""
    r = C.GOAL_RETURN_PCT / 1200
    for t in range(C.MAX_MONTHS + 1):
        if saved >= target:
            return t
        saved = saved * (1 + r) + max(monthly, 0)
    return None


def monthly_budget(p, **override):
    b = {
        "income": p["income"]["salary_monthly"] + p["income"]["other_income_monthly"],
        "rent": p["fixed"]["rent_monthly"],
        "emis": p["fixed"]["emi_monthly_total"],
        "family": p["fixed"]["family_monthly_total"],
        "credit_card_bill": p["fixed"]["credit_card_bill_monthly"],
        "spending": p["spending"]["monthly_total"],
        "sip": p["sip"]["monthly"] if p["sip"]["status"] == "active" else 0,
    }
    b.update(override)
    b["outflow"] = b["rent"] + b["emis"] + b["family"] + b["credit_card_bill"] + b["spending"]
    b["surplus"] = b["income"] - b["outflow"] - b["sip"]
    return b


def _is_ef(goal):
    return goal["name"].lower().startswith("emergency fund")


def ef_start(p):
    """(amount, source) the emergency fund starts from. The user's confirmed savings if given; otherwise the
    closing balance of this one statement (the existing method), which may not be all of their savings."""
    ef = p.get("emergency_fund") or {}
    if ef.get("amount") is not None:
        return float(ef["amount"]), "user"
    return float(p["balances"]["closing"]), "statement_balance"


def goal_timeline(p, phases):
    """phases: [(start_offset_months, budget), ...]. Surplus funds goals one at a time, earliest
    target date first; leftovers roll into the next goal. The emergency-fund goal starts from the bank balance."""
    r = C.GOAL_RETURN_PCT / 1200
    start = _mi(p["period"]["end"]) + 1
    goals = sorted(p["goals"], key=lambda g: g["target_date"])
    saved = [ef_start(p)[0] if _is_ef(g) else 0.0 for g in goals]
    done = [0 if s >= g["target_amount"] else None for s, g in zip(saved, goals)]
    for t in range(1, C.MAX_MONTHS + 1):
        open_goals = [i for i, d in enumerate(done) if d is None]
        if not open_goals:
            break
        surplus = [b for off, b in phases if off <= t - 1][-1]["surplus"]
        saved = [s * (1 + r) if done[i] is None else s for i, s in enumerate(saved)]
        if surplus < 0:  # shortfall eats into what has been saved for the current goal
            saved[open_goals[0]] = max(saved[open_goals[0]] + surplus, 0)
            continue
        extra = surplus
        for i in open_goals:
            saved[i] += extra
            extra = max(saved[i] - goals[i]["target_amount"], 0)
            if extra > 0 or saved[i] >= goals[i]["target_amount"]:
                saved[i] = goals[i]["target_amount"]
                done[i] = t
            if extra == 0:
                break
    out = []
    for g, d in zip(goals, done):
        reached = None if d is None else start + d - 1  # d=0: already reached by statement end
        late = None if reached is None else reached - _mi(g["target_date"])
        out.append({
            "goal": g["name"], "target_amount": g["target_amount"], "target_date": g["target_date"],
            "reached": None if reached is None else _ym(reached),
            "status": "unreachable" if reached is None else "on_track" if late <= 0 else "late",
            "months_late": None if late is None else max(late, 0),
        })
    return out


def emergency_fund(p, b, goals):
    """One emergency-fund picture. The target is the user's emergency-fund goal if there is one (so the screen
    never shows two targets), else EMERGENCY_FUND_MONTHS x monthly outflow."""
    current, source = ef_start(p)
    goal = next((g for g in p["goals"] if _is_ef(g)), None)
    target = goal["target_amount"] if goal else C.EMERGENCY_FUND_MONTHS * b["outflow"]
    timeline = next((g for g in goals if goal and g["goal"] == goal["name"]), None)
    return {
        "target": round(target),
        "target_basis": {"months": C.EMERGENCY_FUND_MONTHS, "monthly_outflow": round(b["outflow"]),
                         "from": "goal" if goal else "rule"},
        "current": round(current),
        "current_source": source,   # user | statement_balance
        "cover_months": round(current / b["outflow"], 1) if b["outflow"] else None,
        "remaining": round(max(target - current, 0)),
        "target_date": goal["target_date"] if goal else None,
        "reached": timeline["reached"] if timeline else None,
        "status": timeline["status"] if timeline else None,
    }


def breakdown(b):
    """Facts for the explanation, all from the monthly budget: what comes in, what is committed, what is left."""
    obligations = b["rent"] + b["emis"] + b["family"] + b["credit_card_bill"]
    parts = [("rent", b["rent"]), ("emis", b["emis"]), ("family", b["family"]),
             ("credit_card_bill", b["credit_card_bill"]), ("spending", b["spending"]), ("sip", b["sip"])]
    return {
        "income": round(b["income"]),
        "obligations": round(obligations),
        "rent_and_emis": round(b["rent"] + b["emis"]),
        "left_after_obligations": round(b["income"] - obligations),
        "spending": round(b["spending"]),
        "sip": round(b["sip"]),
        "outflow": round(b["outflow"]),
        "surplus": round(b["surplus"]),
        "shortfall": round(max(-b["surplus"], 0)),
        "largest": [{"item": k, "amount": round(v)} for k, v in sorted(parts, key=lambda x: -x[1]) if v > 0][:3],
    }


def _side(p, phases):
    b = phases[0][1]
    goals = goal_timeline(p, phases)
    side = {
        "monthly": {k: round(v) for k, v in b.items()},
        "emergency_fund": emergency_fund(p, b, goals),
        "goals": goals,
    }
    if len(phases) > 1:
        side["monthly_from_month"] = {"starts_in_months": phases[1][0],
                                      "monthly": {k: round(v) for k, v in phases[1][1].items()}}
    return side


def required_monthly_saving(p):
    """Sum of what each goal needs per month, from now, to be reached exactly on its target date."""
    r = C.GOAL_RETURN_PCT / 1200
    start = _mi(p["period"]["end"]) + 1
    total = 0.0
    for g in p["goals"]:
        n = _mi(g["target_date"]) - start + 1
        pv = ef_start(p)[0] if _is_ef(g) else 0.0
        need = g["target_amount"] - pv * (1 + r) ** max(n, 0)
        if need <= 0:
            continue
        total += need if n <= 0 else need * r / ((1 + r) ** n - 1)
    return total


def run_scenario(p, question_type, amount=None, hike_pct=None, city=None,
                 rate_pct=None, years=None, start_in_months=None):
    if question_type not in QUESTION_TYPES:
        return {"error": "unknown_question_type", "allowed": QUESTION_TYPES}
    base = monthly_budget(p)
    assumptions = {"goal_return_pct": C.GOAL_RETURN_PCT, "emergency_fund_months": C.EMERGENCY_FUND_MONTHS,
                   "inflation": "ignored", "plan_starts": _ym(_mi(p["period"]["end"]) + 1)}
    params, extra, notes = {}, {}, []
    phases = None

    if question_type == "family_increase":
        if not amount:
            return {"error": "missing_info", "missing": ["amount"]}
        params = {"amount": amount}
        phases = [(0, monthly_budget(p, family=base["family"] + amount))]

    elif question_type == "home_loan":
        if not amount:
            return {"error": "missing_info", "missing": ["amount"]}
        rate_pct = rate_pct or C.LOAN_RATE_PCT
        years = years or C.LOAN_YEARS
        start_in_months = C.LOAN_START_IN_MONTHS if start_in_months is None else start_in_months
        params = {"amount": amount, "rate_pct": rate_pct, "years": years, "start_in_months": start_in_months}
        new_emi = loan_emi(amount, rate_pct, years)
        max_emi = C.MAX_EMI_TO_INCOME_PCT / 100 * base["income"]
        room = max(max_emi - base["emis"], 0)
        extra = {
            "new_emi": round(new_emi),
            "emi_to_income_pct_before": round(100 * base["emis"] / base["income"], 1),
            "emi_to_income_pct_after": round(100 * (base["emis"] + new_emi) / base["income"], 1),
            "bank_emi_cap_pct": C.MAX_EMI_TO_INCOME_PCT,
            "within_bank_limit": base["emis"] + new_emi <= max_emi,
            "max_loan_eligible": round(loan_for_emi(room, rate_pct, years)) if room else 0,
        }
        notes.append("Rent continues after the loan starts; down payment and tax benefits are not modelled.")
        phases = [(0, base), (start_in_months, monthly_budget(p, emis=base["emis"] + new_emi))]
        assumptions.update(loan_rate_pct=rate_pct, loan_years=years)

    elif question_type == "job_switch":
        key = C.CITY_ALIASES.get((city or "").strip().lower(), (city or "").strip().lower())
        missing = [k for k, v in (("hike_pct", hike_pct), ("city", city)) if not v]
        if not missing and key not in C.CITY_COST:
            return {"error": "missing_info", "missing": ["city_cost_data"], "known_cities": list(C.CITY_COST)}
        if missing:
            return {"error": "missing_info", "missing": missing}
        mult = C.CITY_COST[key]
        params = {"hike_pct": hike_pct, "city": key}
        phases = [(0, monthly_budget(
            p, income=p["income"]["salary_monthly"] * (1 + hike_pct / 100) + p["income"]["other_income_monthly"],
            rent=base["rent"] * mult["rent"], spending=base["spending"] * mult["spending"]))]
        assumptions.update(city_rent_multiplier=mult["rent"], city_spending_multiplier=mult["spending"])
        notes.append("The hike is applied to take-home pay; tax changes are not modelled.")
        if not base["rent"]:
            notes.append("No rent today, so none is assumed after the move.")

    elif question_type == "restart_sip":
        amt = amount or p["sip"]["monthly"]
        if not amt:  # never had a SIP and no amount given
            return {"error": "missing_info", "missing": ["amount"], "note": "No SIP found on the statements."}
        params = {"amount": amt}
        if p["sip"]["status"] == "active" and not amount:
            notes.append("The SIP is already running, so restarting it changes nothing.")
            phases = [(0, base)]
        else:
            phases = [(0, monthly_budget(p, sip=base["sip"] + amt))]
        notes.append("SIP money is not counted toward the listed goals.")

    elif question_type == "pause_sip_for_ef":
        params = {"amount": base["sip"]}
        if not base["sip"]:
            notes.append("No SIP is running now, so there is nothing to pause.")
        phases = [(0, monthly_budget(p, sip=0))]
        target = emergency_fund(p, base, [])["target"]
        start = ef_start(p)[0]
        extra = {"emergency_fund_target": round(target),
                 "months_to_emergency_fund_with_sip": months_to_reach(start, target, base["surplus"]),
                 "months_to_emergency_fund_without_sip": months_to_reach(start, target, phases[0][1]["surplus"])}

    elif question_type == "safe_to_spend":
        need = required_monthly_saving(p)
        fixed = base["rent"] + base["emis"] + base["family"] + base["credit_card_bill"] + base["sip"]
        safe = base["income"] - fixed - need
        # ADR-0001: never show money that obligations and goal saving have already claimed; say why it is zero
        why = ([] if safe > 0 else ["obligations_exceed_income"] if base["income"] - fixed <= 0
               else ["goal_saving_exceeds_what_is_left"])
        extra = {"required_monthly_saving": round(need), "fixed_monthly": round(fixed),
                 "left_after_fixed": round(base["income"] - fixed),
                 "safe_to_spend": round(max(safe, 0)), "safe_to_spend_before_floor": round(safe),
                 "why_zero": why, "current_spending": round(base["spending"]),
                 "spending_gap": round(base["spending"] - max(safe, 0))}
        if safe <= 0:
            notes.append("Income does not cover fixed costs plus the saving every goal needs; some goal dates must move.")
        phases = [(0, monthly_budget(p, spending=max(safe, 0)))]
        slips = [g for g in goal_timeline(p, [(0, base)]) if g["status"] != "on_track"]
        extra["goals_slipping_at_current_spending"] = [
            {"goal": g["goal"], "status": g["status"], "months_late": g["months_late"]} for g in slips]

    baseline, scenario = _side(p, [(0, base)]), _side(p, phases)
    after = scenario.get("monthly_from_month", scenario)["monthly"]
    result = {
        "question_type": question_type,
        "params": params,
        "assumptions": assumptions,
        "baseline": baseline,
        "scenario": scenario,
        "breakdown": breakdown(base),
        "change": _change(p, question_type, params, base, after, phases),
        "extra": extra,
        "notes": notes + list(p.get("notes") or []),
    }
    q = p.get("quality") or {}
    status = q.get("status") or ("reconciled" if p["reconciles"] else "unreconciled")
    if status != "reconciled" or "balance_mismatch" in p["flags"]:
        diff = q.get("difference")
        result["data_warning"] = (
            f"Statement {'is incomplete' if status == 'incomplete' else 'does not reconcile'}"
            + (f" (a difference of {abs(diff):,.2f})" if diff else "")
            + "; an amount may be misread or a page missing, so these numbers are provisional.")
    if p["balances"].get("overdrawn_by"):
        result["overdrawn_by"] = round(p["balances"]["overdrawn_by"])
    return result


CHANGE_LABEL = {
    "family_increase": "Send more money to family each month", "home_loan": "Take a home loan",
    "job_switch": "Switch jobs / move city", "restart_sip": "Restart the SIP",
    "pause_sip_for_ef": "Pause the SIP to build the emergency fund", "safe_to_spend": "How much can be spent safely",
}
_FIELDS = ("income", "rent", "emis", "family", "credit_card_bill", "spending", "sip")


def _change(p, qtype, params, base, after, phases):
    """What the scenario changed, side by side. A simulation: the user's snapshot is not modified.
    safe_to_spend changes nothing; its 'after' is the month if spending were exactly the safe amount."""
    changed = [{"field": k, "before": round(base[k]), "after": round(after[k])}
               for k in _FIELDS if round(base[k]) != round(after[k])]
    return {
        "name": qtype, "label": CHANGE_LABEL[qtype], "simulation": True,
        "is_what_if": qtype != "safe_to_spend",
        "inputs": params, "changed": changed,
        "surplus_before": round(base["surplus"]), "surplus_after": round(after["surplus"]),
        "difference": round(after["surplus"] - base["surplus"]),
        "starts_in_months": phases[-1][0],
        "snapshot": {"period_end": p["period"]["end"], "source": p.get("case_id") or "custom",
                     "quality": (p.get("quality") or {}).get("status")},
    }
