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


def goal_timeline(p, phases):
    """phases: [(start_offset_months, budget), ...]. Surplus funds goals one at a time, earliest
    target date first; leftovers roll into the next goal. The emergency-fund goal starts from the bank balance."""
    r = C.GOAL_RETURN_PCT / 1200
    start = _mi(p["period"]["end"]) + 1
    goals = sorted(p["goals"], key=lambda g: g["target_date"])
    saved = [p["balances"]["closing"] if _is_ef(g) else 0.0 for g in goals]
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


def _side(p, phases):
    b = phases[0][1]
    ef_target = C.EMERGENCY_FUND_MONTHS * b["outflow"]
    side = {
        "monthly": {k: round(v) for k, v in b.items()},
        "emergency_fund": {
            "target": round(ef_target),
            "current": round(p["balances"]["closing"]),
            "cover_months": round(p["balances"]["closing"] / b["outflow"], 1) if b["outflow"] else None,
        },
        "goals": goal_timeline(p, phases),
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
        pv = p["balances"]["closing"] if _is_ef(g) else 0.0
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
        target = C.EMERGENCY_FUND_MONTHS * base["outflow"]
        extra = {"emergency_fund_target": round(target),
                 "months_to_emergency_fund_with_sip": months_to_reach(p["balances"]["closing"], target, base["surplus"]),
                 "months_to_emergency_fund_without_sip": months_to_reach(p["balances"]["closing"], target,
                                                                         phases[0][1]["surplus"])}

    elif question_type == "safe_to_spend":
        need = required_monthly_saving(p)
        fixed = base["rent"] + base["emis"] + base["family"] + base["credit_card_bill"] + base["sip"]
        safe = base["income"] - fixed - need
        extra = {"required_monthly_saving": round(need), "fixed_monthly": round(fixed),
                 "safe_to_spend": round(max(safe, 0)), "current_spending": round(base["spending"]),
                 "spending_gap": round(base["spending"] - max(safe, 0))}
        if safe <= 0:
            notes.append("Income does not cover fixed costs plus the saving every goal needs; some goal dates must move.")
        phases = [(0, monthly_budget(p, spending=max(safe, 0)))]

    result = {
        "question_type": question_type,
        "params": params,
        "assumptions": assumptions,
        "baseline": _side(p, [(0, base)]),
        "scenario": _side(p, phases),
        "extra": extra,
        "notes": notes,
    }
    if p["flags"] or not p["reconciles"]:
        result["data_warning"] = ("Statement does not reconcile (" + ", ".join(p["flags"] or ["unreconciled"]) +
                                  "); a page may be missing, so these numbers may be incomplete.")
    return result
