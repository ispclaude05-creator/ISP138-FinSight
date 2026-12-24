"""Deterministic scenario engine: all the maths, no AI. Same inputs, same numbers, every time."""
import math
import re

from . import config as C

QUESTION_TYPES = ["monthly_change", "family_increase", "home_loan", "job_switch", "restart_sip", "pause_sip_for_ef", "safe_to_spend",
                  "goal_plan"]
# goal_plan modes: required (monthly saving to reach a goal by a date), projection (saved by a date),
# extra (effect of saving more each month), missed (effect of skipping months), feasibility (all goals together)
GOAL_MODES = ["required", "projection", "extra", "missed", "feasibility"]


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


def months_to_reach(saved, target, monthly, rate_pct=C.GOAL_RETURN_PCT):
    """Months of saving `monthly` (growing at rate_pct a year) to turn `saved` into `target`; None if never."""
    r = rate_pct / 1200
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
    """(amount, source) the emergency fund starts from: only what the user gave or confirmed. A bank balance is
    never assumed to be emergency savings; until the user says, it is (None, "not_confirmed")."""
    ef = p.get("emergency_fund") or {}
    if ef.get("amount") is not None:
        return float(ef["amount"]), "user"
    return None, "not_confirmed"


def goal_timeline(p, phases):
    """phases: [(start_offset_months, budget), ...]. Surplus funds goals one at a time, earliest
    target date first; leftovers roll into the next goal. A goal with no saved amount on record starts from 0
    and says so (saved_on_record: False)."""
    r = C.GOAL_RETURN_PCT / 1200
    start = _mi(p["period"]["end"]) + 1
    goals = sorted(p["goals"], key=lambda g: g["target_date"])
    saved = [_goal_saved(p, g)[0] or 0.0 for g in goals]   # same starting points as required_monthly_saving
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
            "saved_on_record": _goal_saved(p, g)[0] is not None,
        })
    return out


def emergency_fund(p, b, goals):
    """One emergency-fund picture. The target is the user's emergency-fund goal if there is one (so the screen
    never shows two targets), else EMERGENCY_FUND_MONTHS x monthly outflow."""
    current, source = ef_start(p)
    goal = next((g for g in p["goals"] if _is_ef(g)), None)
    guide = C.EMERGENCY_FUND_MONTHS * round(b["outflow"])   # months x the rounded monthly cost shown: the parts multiply exactly
    target = goal["target_amount"] if goal else guide
    timeline = next((g for g in goals if goal and g["goal"] == goal["name"]), None)
    return {
        "target": round(target),   # the user's own goal target is never replaced by the rule
        "target_basis": {"months": C.EMERGENCY_FUND_MONTHS, "monthly_outflow": round(b["outflow"]),
                         "from": "goal" if goal else "rule"},
        "guide": guide,   # the rule of thumb, shown next to a goal target
        "current": None if current is None else round(current),   # None: the user hasn't said ("Not confirmed")
        "current_source": source,   # user | not_confirmed
        "cover_months": round(current / b["outflow"], 1) if b["outflow"] and current is not None else None,
        "remaining": round(max(target - (current or 0), 0)),   # counted from 0 while savings are not confirmed
        "target_date": goal["target_date"] if goal else None,
        "reached": timeline["reached"] if timeline else None,
        "status": timeline["status"] if timeline else None,
    }


FIXED_COSTS = ("rent", "emis", "family", "credit_card_bill")   # paid every month whatever happens


def breakdown(b):
    """The one calculation chain every screen and answer shows, in whole rupees. Each part is rounded once and every
    total is the sum of the rounded parts, so the parts shown always add up exactly:
      income - fixed costs (rent, EMIs, money sent home, card bill) = left after fixed costs
      left after fixed costs - SIP - day-to-day spending           = left over (surplus; negative = shortfall)"""
    r = {k: round(b[k]) for k in ("income", *FIXED_COSTS, "spending", "sip")}
    obligations = sum(r[k] for k in FIXED_COSTS)
    left = r["income"] - obligations
    surplus = left - r["sip"] - r["spending"]
    parts = [(k, r[k]) for k in (*FIXED_COSTS, "spending", "sip")]
    return {
        "income": r["income"],
        "fixed": [{"item": k, "amount": r[k]} for k in FIXED_COSTS if r[k]],   # each deduction, labelled
        "obligations": obligations,
        "rent_and_emis": r["rent"] + r["emis"],
        "left_after_obligations": left,
        "spending": r["spending"],
        "sip": r["sip"],
        "outflow": obligations + r["spending"],
        "surplus": surplus,
        "shortfall": max(-surplus, 0),
        "largest": [{"item": k, "amount": v} for k, v in sorted(parts, key=lambda x: -x[1]) if v > 0][:3],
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
        side["monthly_from_month"] = {"starts_in_months": phases[1][0], "starts_ym": start_ym(p, phases[1][0]),
                                      "monthly": {k: round(v) for k, v in phases[1][1].items()}}
    return side


def start_ym(p, offset):
    """The calendar month a change that starts `offset` months into the plan takes effect ("2027-12")."""
    return _ym(_mi(p["period"]["end"]) + 1 + offset)


def periods_until(p, ym):
    """Monthly contributions from the plan start (the month after the statement) up to and including `ym`."""
    return _mi(ym) - (_mi(p["period"]["end"]) + 1) + 1


def monthly_needed(target, saved, n, rate_pct=0.0):
    """Equal monthly contribution, paid at the end of each of n months, that turns `saved` into `target`.
    With rate_pct 0 this is (target - saved) / n. n <= 0: the whole gap is due now."""
    r = rate_pct / 1200
    need = target - saved * (1 + r) ** max(n, 0)
    if need <= 0:
        return 0.0
    if n <= 0:
        return math.ceil(need - 1e-6)
    # rounded up to the rupee: saving the amount shown must reach the goal on time (rounding down left it ₹5 short
    # and a month late)
    return math.ceil((need / n if r == 0 else need * r / ((1 + r) ** n - 1)) - 1e-6)


def required_monthly_saving(p):
    """Sum of what each goal needs per month, from now, to be reached exactly on its target date."""
    total = 0.0
    for g in p["goals"]:
        n = periods_until(p, g["target_date"])
        pv = _goal_saved(p, g)[0] or 0.0   # saved so far when the user told us; else the emergency-fund rule, or 0
        total += monthly_needed(g["target_amount"], pv, n, C.GOAL_RETURN_PCT)
    return total


# Hindi for every note the engine or the statement reader writes. Numbers and goal names are carried over as they are.
NOTES_HI = {
    "Emergency savings are not confirmed, so the emergency fund is counted from ₹0 until you say how much you have set aside.":
        "इमरजेंसी बचत की पुष्टि नहीं हुई है, इसलिए जब तक आप नहीं बताते कि कितना अलग रखा है, इमरजेंसी फंड ₹0 से गिना गया है।",
    "Paying more towards a loan is shown as a bigger monthly payment; the shorter loan or the interest saved is not worked out.":
        "लोन में ज़्यादा भुगतान को बड़ी मासिक किस्त के रूप में दिखाया गया है; लोन कितना जल्दी खत्म होगा या कितना ब्याज बचेगा, इसका हिसाब नहीं लगाया गया।",
    "The change is applied to take-home pay; tax changes are not modelled.":
        "बदलाव हाथ में आने वाली सैलरी पर लगाया गया है; टैक्स में बदलाव नहीं गिना गया।",
    "No rent is confirmed, so none is assumed; down payment and tax benefits are not modelled.":
        "किसी किराये की पुष्टि नहीं हुई, इसलिए कोई किराया नहीं माना गया; डाउन पेमेंट और टैक्स लाभ नहीं गिने गए।",
    "The hike is applied to take-home pay; tax changes are not modelled.":
        "बढ़ोतरी हाथ में आने वाली सैलरी पर लगाई गई है; टैक्स में बदलाव नहीं गिना गया।",
    "No rent today, so none is assumed after the move.": "अभी कोई किराया नहीं है, इसलिए नई जगह पर भी कोई किराया नहीं माना गया।",
    "The SIP is already running, so restarting it changes nothing.": "SIP पहले से चल रही है, इसलिए उसे फिर शुरू करने से कुछ नहीं बदलता।",
    "SIP money is not counted toward the listed goals.": "SIP का पैसा आपके लिखे लक्ष्यों में नहीं गिना गया।",
    "No SIP is running now, so there is nothing to pause.": "अभी कोई SIP नहीं चल रही, इसलिए रोकने को कुछ नहीं है।",
    "Income does not cover fixed costs plus the saving every goal needs; some goal dates must move.":
        "आमदनी तय खर्चों और हर लक्ष्य की ज़रूरी बचत को पूरा नहीं करती; कुछ लक्ष्यों की तारीख आगे करनी होगी।",
    "The deadline is not after the statement month; choose a later month.":
        "समय-सीमा स्टेटमेंट के महीने के बाद की नहीं है; कोई बाद का महीना चुनें।",
    "The higher contribution is more than this month's surplus allows.": "बढ़ा हुआ योगदान इस महीने की बची रकम से ज़्यादा है।",
    # statement notes (01 Intake Agent/intake/snapshot.py)
    "Salary was paid more than once in a month; the monthly salary is an average, please check it.":
        "एक महीने में वेतन एक से ज़्यादा बार आया; महीने का वेतन औसत है, कृपया जाँच लें।",
    "Credit-card bills count as one outflow; what was bought on the card is not broken down.":
        "क्रेडिट कार्ड बिल एक ही खर्च गिना जाता है; कार्ड से क्या खरीदा गया, वह अलग से नहीं दिखाया जाता।",
    "Cash withdrawals count as spending. If you also added cash expenses by hand, they are counted twice.":
        "नकद निकासी खर्च में गिनी जाती है। अगर आपने नकद खर्च हाथ से भी जोड़े हैं, तो वे दो बार गिने जाएँगे।",
    "Refunds are not counted as income, and are not subtracted from spending.": "रिफ़ंड आमदनी में नहीं गिने जाते, और खर्च में से घटाए भी नहीं जाते।",
    "Transfers between your own accounts and loan credits are not counted as income or spending.":
        "आपके अपने खातों के बीच ट्रांसफ़र और लोन क्रेडिट आमदनी या खर्च में नहीं गिने जाते।",
    "Failed payments and the reversals that returned them are left out: no money moved.":
        "असफल भुगतान और उन्हें लौटाने वाली वापसी छोड़ दी गई हैं: कोई पैसा नहीं गया।",
    "One-off items you marked are left out of the monthly figures.": "आपके चिह्नित एक-बार के खर्च महीने के आँकड़ों में नहीं गिने गए।",
}
NOTES_HI_PATTERNS = [   # notes that carry a number or names
    (r"Your rent of (₹[\d,]+) is assumed to continue after the loan starts; down payment and tax benefits are not modelled\.",
     r"आपका \1 किराया लोन शुरू होने के बाद भी जारी माना गया है; डाउन पेमेंट और टैक्स लाभ नहीं गिने गए।"),
    (r"The change lasts (\d+) months; after that the month is as it is today\.",
     r"यह बदलाव \1 महीने चलता है; उसके बाद महीना आज जैसा ही रहता है।"),
    (r"(?:Other goals|Goals) with no saved amount on record are counted as starting from nothing: (.+)\.",
     r"जिन लक्ष्यों की बचत दर्ज नहीं है, उन्हें शून्य से शुरू माना गया: \1।"),
    (r"The statement covers (\d+) days, so monthly figures are the totals divided by ([\d.]+)\.",
     r"स्टेटमेंट \1 दिनों का है, इसलिए मासिक आँकड़े कुल रकम को \2 से भाग देकर निकाले गए हैं।"),
]


def note_hi(note):
    """The Hindi of an engine or statement note; a note with no Hindi yet stays in English rather than being guessed."""
    if note in NOTES_HI:
        return NOTES_HI[note]
    for en, hi in NOTES_HI_PATTERNS:
        if re.fullmatch(en, note):
            return re.sub(en, hi, note)
    return note


def run_scenario(p, question_type, amount=None, hike_pct=None, city=None,
                 rate_pct=None, years=None, start_in_months=None, changes=None, for_months=None, **goal):
    """goal: goal_plan inputs (see goal_plan). changes / for_months: monthly_change inputs, e.g.
    changes={"income": 10000} (salary up ₹10,000), {"sip": -3000} for_months=6 (SIP stopped for six months)."""
    if question_type not in QUESTION_TYPES:
        return {"error": "unknown_question_type", "allowed": QUESTION_TYPES}
    base = monthly_budget(p)
    assumptions = {"goal_return_pct": C.GOAL_RETURN_PCT, "emergency_fund_months": C.EMERGENCY_FUND_MONTHS,
                   "inflation": "ignored", "plan_starts": _ym(_mi(p["period"]["end"]) + 1)}
    params, extra, notes = {}, {}, []
    phases = None
    if ef_start(p)[0] is None:
        notes.append("Emergency savings are not confirmed, so the emergency fund is counted from ₹0 until you say how much "
                     "you have set aside.")

    if question_type == "monthly_change":   # any monthly amount up or down, now or for a number of months
        ch = {k: float(v) for k, v in (changes or {}).items() if k in _FIELDS and k != "credit_card_bill" and v}
        if not ch:
            return {"error": "missing_info", "missing": ["changes"]}
        params = {"changes": ch, **({"for_months": for_months} if for_months else {})}
        phases = [(0, monthly_budget(p, **{k: max(base[k] + v, 0) for k, v in ch.items()}))]
        if for_months:
            phases.append((for_months, base))
            notes.append(f"The change lasts {for_months} months; after that the month is as it is today.")
        if ch.get("emis", 0) > 0:
            notes.append("Paying more towards a loan is shown as a bigger monthly payment; the shorter loan or the "
                         "interest saved is not worked out.")
        if "income" in ch:
            notes.append("The change is applied to take-home pay; tax changes are not modelled.")

    elif question_type == "family_increase":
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
        if base["rent"]:
            notes.append(f"Your rent of ₹{base['rent']:,.0f} is assumed to continue after the loan starts; down payment and tax benefits are not modelled.")
        else:
            notes.append("No rent is confirmed, so none is assumed; down payment and tax benefits are not modelled.")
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
        start = ef_start(p)[0] or 0.0   # not confirmed: counted from 0 (the note below says so)
        extra = {"emergency_fund_target": round(target),
                 "months_to_emergency_fund_with_sip": months_to_reach(start, target, base["surplus"]),
                 "months_to_emergency_fund_without_sip": months_to_reach(start, target, phases[0][1]["surplus"])}

    elif question_type == "goal_plan":
        plan = goal_plan(p, base, **goal)
        if "error" in plan:
            return plan
        params = {k: v for k, v in goal.items() if v is not None}
        extra = {"goal_plan": plan}
        notes += plan.pop("notes")
        phases = [(0, base)]   # a goal plan changes no money flow; the budget is the same on both sides
        if plan.get("returns_pct"):
            assumptions["goal_plan_return_pct"] = plan["returns_pct"]

    elif question_type == "safe_to_spend":
        # safe to spend = left after fixed costs - SIP - goal saving (the goal allocation), from the same rounded
        # parts as breakdown(), so income - fixed - SIP - goals = safe to spend exactly as shown
        bd, need = breakdown(base), round(required_monthly_saving(p))
        fixed = bd["obligations"] + bd["sip"]
        safe = bd["income"] - fixed - need
        # ADR-0001: never show money that obligations and goal saving have already claimed; say why it is zero
        why = ([] if safe > 0 else ["obligations_exceed_income"] if bd["income"] - fixed <= 0
               else ["goal_saving_exceeds_what_is_left"])
        extra = {"required_monthly_saving": need, "fixed_monthly": fixed, "fixed_costs": bd["obligations"], "sip": bd["sip"],
                 "left_after_fixed_costs": bd["left_after_obligations"], "left_after_fixed_and_sip": bd["income"] - fixed,
                 "safe_to_spend": max(safe, 0), "safe_to_spend_before_floor": safe,
                 "why_zero": why, "current_spending": bd["spending"],
                 "spending_gap": bd["spending"] - max(safe, 0)}
        if safe <= 0:
            notes.append("Income does not cover fixed costs plus the saving every goal needs; some goal dates must move.")
        phases = [(0, monthly_budget(p, spending=max(safe, 0)))]
        slips = [g for g in goal_timeline(p, [(0, base)]) if g["status"] != "on_track"]
        extra["goals_slipping_at_current_spending"] = [
            {"goal": g["goal"], "status": g["status"], "months_late": g["months_late"]} for g in slips]

    baseline, scenario = _side(p, [(0, base)]), _side(p, phases)
    # a temporary change is compared during the change, not after it ends
    after = scenario["monthly"] if question_type == "monthly_change" else scenario.get("monthly_from_month", scenario)["monthly"]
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
    result["notes_hi"] = [note_hi(n) for n in result["notes"]]   # the same notes, same figures, for the Hindi screen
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
    "monthly_change": "Change a monthly amount",
    "family_increase": "Send more money to family each month", "home_loan": "Take a home loan",
    "job_switch": "Switch jobs / move city", "restart_sip": "Restart the SIP",
    "pause_sip_for_ef": "Pause the SIP to build the emergency fund", "safe_to_spend": "How much can be spent safely",
    "goal_plan": "Plan a goal",
}
_FIELDS = ("income", "rent", "emis", "family", "credit_card_bill", "spending", "sip")


def _change(p, qtype, params, base, after, phases):
    """What the scenario changed, side by side. A simulation: the user's snapshot is not modified.
    safe_to_spend changes nothing; its 'after' is the month if spending were exactly the safe amount."""
    changed = [{"field": k, "before": round(base[k]), "after": round(after[k])}
               for k in _FIELDS if round(base[k]) != round(after[k])]
    return {
        "name": qtype, "label": CHANGE_LABEL[qtype], "simulation": True,
        "is_what_if": qtype not in ("safe_to_spend", "goal_plan"),
        "inputs": params, "changed": changed,
        "surplus_before": round(base["surplus"]), "surplus_after": round(after["surplus"]),
        "difference": round(after["surplus"] - base["surplus"]),
        "starts_in_months": 0 if qtype == "monthly_change" else phases[-1][0],
        "starts_ym": None if qtype == "monthly_change" or not phases[-1][0] else start_ym(p, phases[-1][0]),
        "for_months": params.get("for_months") if qtype == "monthly_change" else None,
        "snapshot": {"period_end": p["period"]["end"], "source": p.get("case_id") or "custom",
                     "quality": (p.get("quality") or {}).get("status")},
    }


# ---------- goal planning (question_type goal_plan) ----------
# Everything a goal question needs, computed from the confirmed profile plus the user's proposed changes.
# Proposed values are labelled as such and never written back to the profile. Returns are ignored unless the
# user asks for them (with_returns), and then use GOAL_RETURN_PCT, the engine's one return assumption.

def _goal_saved(p, g):
    """(amount, source) saved towards this goal. Only what the user confirmed: the bank balance is not assumed
    to belong to a goal. The emergency fund: only the emergency savings the user gave (ef_start)."""
    if g.get("saved_amount") is not None:
        return float(g["saved_amount"]), "confirmed"
    if _is_ef(g) and ef_start(p)[0] is not None:
        return ef_start(p)
    return None, None


def _goal_contribution(p, g):
    """(amount, source) already put towards this goal each month, if known."""
    if g.get("monthly_contribution") is not None:
        return float(g["monthly_contribution"]), "confirmed"
    if g.get("sip_linked") and p["sip"]["status"] == "active":
        return float(p["sip"]["monthly"]), "sip"
    return None, None


def _project(saved, monthly, n, r):
    for _ in range(max(n, 0)):
        saved = saved * (1 + r) + monthly
    return saved


def _reach_month(p, n):
    return None if n is None else _ym(_mi(p["period"]["end"]) + max(n, 0))   # n months after the statement


def goal_plan(p, base, goal=None, mode=None, target_amount=None, deadline=None, shift_months=None,
              saved=None, contribution=None, contribution_per="month", extra_contribution=None,
              missed_months=None, with_returns=False):
    """goal: the name of a confirmed goal (already matched by the caller), or None with target_amount for a new
    target. deadline 'YYYY-MM' or shift_months (e.g. -6 = six months earlier than the saved date) propose a date.
    saved / contribution: values the user stated now, used for this calculation only."""
    mode = mode or "required"
    if mode not in GOAL_MODES:
        return {"error": "unknown_goal_mode", "allowed": GOAL_MODES}
    rate = C.GOAL_RETURN_PCT if with_returns else 0.0
    r = rate / 1200
    if mode == "feasibility":
        return _all_goals(p, base, rate)

    g = next((x for x in p["goals"] if x["name"] == goal), None) if goal else None
    if goal and not g:
        return {"error": "missing_info", "missing": ["goal"], "goals": [x["name"] for x in p["goals"]]}
    if not g and not target_amount:
        return {"error": "missing_info", "missing": ["goal"], "goals": [x["name"] for x in p["goals"]]}

    notes, proposed = [], []
    target = float(target_amount) if target_amount else float(g["target_amount"])
    if g and target_amount and round(target) != round(g["target_amount"]):
        proposed.append("target_amount")
    saved_deadline = g["target_date"] if g else None
    if deadline:
        use_date = deadline
    elif shift_months and saved_deadline:
        use_date = _ym(_mi(saved_deadline) + int(shift_months))
    elif shift_months:
        return {"error": "missing_info", "missing": ["deadline"]}
    else:
        use_date = saved_deadline
    if use_date and use_date != saved_deadline:
        proposed.append("deadline")
    if mode == "required" and not use_date:
        return {"error": "missing_info", "missing": ["deadline"]}

    if saved is not None:
        have, have_src = float(saved), "stated_now"
    else:
        have, have_src = _goal_saved(p, g) if g else (None, None)
    if have is None:
        return {"error": "missing_info", "missing": ["saved"], "goal": goal,
                "note": "How much is already saved towards this goal is not on record."}
    have = max(have, 0.0)

    per_month = None
    if contribution is not None:
        per_month = float(contribution) / (12 if contribution_per == "year" else 1)
        cur, cur_src = per_month, "stated_now"
        proposed.append("contribution")
    else:
        cur, cur_src = _goal_contribution(p, g) if g else (None, None)
    sip_in_goal = cur if cur_src == "sip" else 0.0
    capacity = base["surplus"] + sip_in_goal     # an SIP that already funds this goal is part of what it can get

    others = [x for x in p["goals"] if not g or x["name"] != g["name"]]
    other_need, unknown = 0.0, []
    for x in others:
        s, _ = _goal_saved(p, x)
        if s is None:
            unknown.append(x["name"])
            s = 0.0
        other_need += monthly_needed(x["target_amount"], s, periods_until(p, x["target_date"]), rate)
    if unknown:
        notes.append("Other goals with no saved amount on record are counted as starting from nothing: "
                     + ", ".join(unknown) + ".")

    remaining = max(target - have, 0.0)
    n = periods_until(p, use_date) if use_date else None
    out = {
        "mode": mode, "goal": g["name"] if g else None, "new_target": g is None,
        "target_amount": round(target), "saved_target_amount": round(g["target_amount"]) if g else None,
        "saved": round(have), "saved_source": have_src,
        "remaining": round(remaining),
        "saved_deadline": saved_deadline, "deadline": use_date,
        "hypothetical": bool(proposed) or g is None, "proposed": proposed,
        "first_contribution_month": _ym(_mi(p["period"]["end"]) + 1),
        "periods": n, "frequency": "monthly", "returns_pct": rate,
        "current_contribution": None if cur is None else round(cur), "current_contribution_source": cur_src,
        "available_monthly": round(capacity), "other_goals_monthly": round(other_need),
        "other_goals_unknown_saved": unknown,
    }

    def fit(req):
        if req <= 0:
            return "funded" if remaining <= 0 else "fits"
        if capacity <= 0:
            return "does_not_fit"
        if req <= capacity - other_need:
            return "fits"
        return "fits_alone" if req <= capacity else "does_not_fit"

    if remaining <= 0:
        out.update(status="funded", required_monthly=0)
        return {**out, "notes": notes}
    if n is not None and n <= 0 and mode in ("required", "projection", "missed"):
        out.update(status="deadline_passed", required_monthly=None)
        notes.append("The deadline is not after the statement month; choose a later month.")
        return {**out, "notes": notes}

    if mode == "required":
        req = monthly_needed(target, have, n, rate)
        out.update(required_monthly=round(req), status=fit(req))
        if "deadline" in proposed and saved_deadline and periods_until(p, saved_deadline) > 0:
            out["required_monthly_at_saved_deadline"] = round(monthly_needed(target, have, periods_until(p, saved_deadline), rate))
        if out["status"] in ("does_not_fit", "fits_alone"):
            m = months_to_reach(have, target, capacity, rate) if capacity > 0 else None   # all of the surplus to this goal
            out["earliest_month"] = _reach_month(p, m)
            out["shortfall_monthly"] = round(max(req - capacity, 0))
    elif mode == "projection":
        c = cur
        if c is None:
            return {"error": "missing_info", "missing": ["contribution"], "goal": out["goal"]}
        value = _project(have, c, n, r)
        out.update(contribution_used=round(c), projected=round(value), reaches_target=value >= target - 0.5,
                   short_by=round(max(target - value, 0)))
        out["status"] = "fits" if out["reaches_target"] else "short"
    elif mode in ("extra", "missed"):
        c = cur
        if c is None:
            return {"error": "missing_info", "missing": ["contribution"], "goal": out["goal"]}
        before = months_to_reach(have, target, c, rate) if c > 0 else None
        out.update(contribution_used=round(c), reach_month_now=_reach_month(p, before))
        if mode == "extra":
            if not extra_contribution:
                return {"error": "missing_info", "missing": ["extra_contribution"], "goal": out["goal"]}
            c2 = c + float(extra_contribution)
            after = months_to_reach(have, target, c2, rate)
            out.update(extra_contribution=round(float(extra_contribution)), new_contribution=round(c2),
                       reach_month_after=_reach_month(p, after),
                       months_sooner=None if before is None or after is None else before - after,
                       status=fit(c2) if c2 <= capacity else "does_not_fit")
            if c2 > capacity:
                notes.append("The higher contribution is more than this month's surplus allows.")
        else:
            m = int(missed_months or 0)
            if m <= 0:
                return {"error": "missing_info", "missing": ["missed_months"], "goal": out["goal"]}
            out["missed_months"] = m
            after = None if before is None else before + m
            out["reach_month_after"] = _reach_month(p, after)
            if n is not None:
                at_deadline = _project(have, c, n - m, r) if n > m else have
                left = n - m
                out.update(at_deadline_normal=round(_project(have, c, n, r)), at_deadline_after_miss=round(at_deadline),
                           short_by_at_deadline=round(max(target - at_deadline, 0)), periods_left=max(left, 0),
                           catch_up_monthly=round(monthly_needed(target, have, left, rate)) if left > 0 else None)
            out["status"] = ("short" if out.get("short_by_at_deadline") else "fits")
    return {**out, "notes": notes}


def _all_goals(p, base, rate):
    """Can the current surplus fund every goal by its saved date?"""
    rows, total, unknown = [], 0.0, []
    for g in sorted(p["goals"], key=lambda x: x["target_date"]):
        s, src = _goal_saved(p, g)
        if s is None:
            unknown.append(g["name"])
            s = 0.0
        n = periods_until(p, g["target_date"])
        need = monthly_needed(g["target_amount"], s, n, rate)
        total += need
        rows.append({"goal": g["name"], "target_amount": round(g["target_amount"]), "deadline": g["target_date"],
                     "saved": round(s), "saved_source": src or "not_on_record", "periods": n,
                     "required_monthly": round(need), "deadline_passed": n <= 0 and need > 0})
    surplus = base["surplus"] + (p["sip"]["monthly"] if any(g.get("sip_linked") for g in p["goals"])
                                 and p["sip"]["status"] == "active" else 0)
    notes = []
    if unknown:
        notes.append("Goals with no saved amount on record are counted as starting from nothing: "
                     + ", ".join(unknown) + ".")
    return {"mode": "feasibility", "goals": rows, "required_monthly_total": round(total),
            "available_monthly": round(surplus), "gap_monthly": round(total - surplus),
            "status": "fits" if total <= surplus else "does_not_fit", "hypothetical": False,
            "returns_pct": rate, "other_goals_unknown_saved": unknown, "notes": notes}
