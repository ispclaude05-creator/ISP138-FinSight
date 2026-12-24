"""Goal planning through the whole analysis path: question -> reader / AI -> goal matching -> engine ->
Explainer (+ Compliance Guard). Synthetic profile, no API key. Expected values are worked out by hand.

Profile: statement ends 2026-11, so contributions run from December 2026. Income 60,000; rent 15,000;
family 5,000; spending 20,000; no SIP -> 20,000 left over each month. Bank balance 0.
"""
import copy
import json
import math

import pytest

from explainer.pipeline import explain_checked
from guard import rules as G
from scenario import agent, reader
from scenario import web as W
from scenario.engine import run_scenario

HOUSE = {"name": "Downpayment for house", "target_amount": 350_000, "target_date": "2028-11"}
EF = {"name": "Emergency fund (6 months of expenses)", "target_amount": 240_000, "target_date": "2027-11"}


def profile(*goals, sip=None, lang="en"):
    return W.clean_profile({
        "period": {"end": "2026-11"}, "flags": [], "balances": {"closing": 0}, "language": lang,
        "income": {"salary_monthly": 60_000, "other_income_monthly": 0},
        "fixed": {"rent_monthly": 15_000, "emi_monthly_total": 0, "family_monthly_total": 5_000, "credit_card_bill_monthly": 0},
        "spending": {"monthly_total": 20_000}, "sip": sip or {"status": "none", "monthly": 0},
        "investments": {"mf_total_value": 0}, "goals": list(goals) or [HOUSE]})


@pytest.fixture(autouse=True)
def no_ai(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)


def understand(q, p=None):
    status, out = W.handle(json.dumps({"action": "understand", "profile": p or profile(), "question": q}).encode())
    assert status == 200, out
    return out


def run(params, p=None, q="q"):
    status, out = W.handle(json.dumps({"action": "run", "profile": p or profile(), "question": q,
                                       "question_type": "goal_plan", "params": params}).encode(), explain=explain_checked)
    assert status == 200, out
    return out


def plan(p=None, **kw):
    r = run_scenario(p or profile(), "goal_plan", **kw)
    return r if "error" in r else r["extra"]["goal_plan"]


ORIGINAL = "How much do I need to save per month if I want to make the downpayment for the house by May 2028?"


# ---------- intent recognition ----------
def test_original_question_is_a_goal_plan_for_the_house_with_a_proposed_date():
    out = understand(ORIGINAL)
    assert out["question_type"] == "goal_plan" and out["reader"] == "rules"
    assert out["params"]["goal"] == "Downpayment for house" and out["params"]["deadline"] == "2028-05"
    assert out["params"]["mode"] == "required"
    assert out["goal"]["target_date"] == "2028-11" and out["goal"]["saved_known"] is False


@pytest.mark.parametrize("q,mode", [
    ("How much should I save monthly to reach my house downpayment goal?", "required"),
    ("How much do I need to save per month to reach ₹3.5 lakh by May 2028?", "required"),
    ("Can I achieve my goal six months earlier?", "required"),
    ("What if I increase my monthly savings by ₹5,000?", "extra"),
    ("How much will I have saved by December 2028?", "projection"),
    ("Can I afford my existing goals with my current income?", "feasibility"),
    ("What happens if I miss two months of contributions?", "missed"),
    ("How much should I put aside monthly?", "required"),
    ("How much do I need to save every month?", "required"),
    ("What monthly amount will get me to 3.5L?", "required"),
    ("Can I hit my downpayment target before May 2028?", "required"),
    ("how much shud i sav evry mnth for the dwnpayment by may 28", "required"),
])
def test_goal_questions_and_wording_variants(q, mode):
    out = understand(q)
    assert out["question_type"] == "goal_plan" and out["params"]["mode"] == mode, out


def test_goal_named_without_amount_uses_the_saved_deadline():
    out = understand("How much should I save monthly to reach my house downpayment goal?")
    assert out["params"]["goal"] == "Downpayment for house" and out["params"]["deadline"] is None


def test_amount_without_goal_name_finds_the_goal_by_its_target():
    out = understand("How much do I need to save per month to reach ₹3.5 lakh by May 2028?", profile(HOUSE, EF))
    assert out["params"]["goal"] == "Downpayment for house" and out["params"]["deadline"] == "2028-05"


def test_new_later_deadline():
    assert understand("How much to save each month for the downpayment by December 2028?")["params"]["deadline"] == "2028-12"


def test_relative_deadlines():
    assert understand("Can I achieve my goal six months earlier?")["params"]["deadline"] == "2028-05"   # Nov 2028 - 6
    # 18 contributions from December 2026 end in May 2028
    assert understand("Can I save for my downpayment in 18 months?")["params"]["deadline"] == "2028-05"


def test_multiple_matching_goals_are_offered_not_guessed():
    reno = {"name": "Home renovation", "target_amount": 200_000, "target_date": "2027-12"}
    out = understand("How much should I save each month for my home?", profile(HOUSE, reno))
    assert out["params"]["goal"] is None and sorted(out["choose_goal"]) == ["Downpayment for house", "Home renovation"]


def test_ambiguous_my_goal_with_several_goals_asks_which():
    out = understand("Can I achieve my goal six months earlier?", profile(HOUSE, EF))
    assert out["params"]["goal"] is None and set(out["choose_goal"]) == {HOUSE["name"], EF["name"]}


def test_unsupported_question_says_so():
    out = understand("Which tax saving scheme is best?")
    assert out["error"] == "not_understood" and out["topic"] == "unsupported"


def test_unclear_goal_question_offers_only_goal_actions():
    out = understand("tell me something about my house")
    assert out["error"] == "not_understood" and out["suggest"] == ["goal_plan"]   # not home loan or SIP


def test_existing_scenarios_still_win_their_questions():
    assert understand("What if I take a Rs 80 lakh home loan next year?")["question_type"] == "home_loan"
    assert understand("How much can I safely spend this month and still reach my goals?")["question_type"] == "safe_to_spend"
    assert understand("Can I restart my SIP at 8k and still save for the flat?")["question_type"] == "restart_sip"


def test_ai_reader_output_goes_through_the_same_goal_matching(monkeypatch):
    def fake(profile, question, client=None):
        return {"question_type": "goal_plan", "params": {"goal": "house down payment", "mode": "required",
                                                        "deadline": "2028-05", "shift_months": None}}
    monkeypatch.setattr(agent, "understand", fake)
    out = understand(ORIGINAL, profile(HOUSE, EF))
    assert out["reader"] == "claude" and out["params"]["goal"] == "Downpayment for house"


# ---------- calculations (engine) ----------
def test_zero_savings_and_the_requested_deadline():
    g = plan(goal=HOUSE["name"], deadline="2028-05", saved=0)
    # December 2026 .. May 2028 = 18 contributions; 3,50,000 / 18 = 19,444.44, shown as 19,445 (rounded up:
    # 18 x 19,444 = 3,49,992 would miss the goal)
    assert (g["periods"], g["required_monthly"], g["remaining"], g["status"]) == (18, 19_445, 350_000, "fits")


def test_partial_savings():
    assert plan(goal=HOUSE["name"], deadline="2028-05", saved=50_000)["required_monthly"] == 16_667   # 3,00,000 / 18


def test_already_funded():
    g = plan(goal=HOUSE["name"], saved=350_000)
    assert g["status"] == "funded" and g["required_monthly"] == 0 and g["remaining"] == 0


def test_one_period_left_is_infeasible_and_gives_the_earliest_date():
    g = plan(goal=HOUSE["name"], deadline="2026-12", saved=0)
    # all 3,50,000 due in one month; at 20,000 a month it takes 18 months (17.5 rounded up): May 2028
    assert (g["periods"], g["required_monthly"], g["status"], g["earliest_month"]) == (1, 350_000, "does_not_fit", "2028-05")


def test_multiple_periods_at_the_saved_deadline():
    g = plan(goal=HOUSE["name"], saved=0)
    assert (g["periods"], g["required_monthly"], g["hypothetical"]) == (24, 14_584, False)   # 3,50,000 / 24 = 14,583.33, rounded up


def test_deadline_in_the_past():
    g = plan(goal=HOUSE["name"], deadline="2026-10", saved=0)
    assert g["status"] == "deadline_passed" and g["required_monthly"] is None


def test_earlier_proposed_deadline_is_hypothetical_and_compared_with_the_saved_one():
    p = profile()
    before = copy.deepcopy(p)
    g = plan(p, goal=HOUSE["name"], deadline="2028-05", saved=0)
    assert g["hypothetical"] and g["proposed"] == ["deadline"] and g["saved_deadline"] == "2028-11"
    assert g["required_monthly_at_saved_deadline"] == 14_584 and p == before   # the profile is not touched


def test_infeasible_goal():
    g = plan(goal=HOUSE["name"], deadline="2027-05", saved=0)
    # 6 contributions: 58,333 a month against 20,000 -> short by 38,333; earliest with 20,000 a month: May 2028
    assert (g["required_monthly"], g["status"], g["shortfall_monthly"], g["earliest_month"]) == (58_334, "does_not_fit", 38_334, "2028-05")   # rounded up: saving the amount shown must reach the goal on time


def test_missed_contributions():
    g = plan(goal=HOUSE["name"], mode="missed", saved=0, contribution=15_000, missed_months=2)
    # 24 months x 15,000 = 3,60,000; missing 2 -> 22 x 15,000 = 3,30,000, 20,000 short;
    # catch-up 3,50,000 / 22 = 15,909.09, rounded up to 15,910; reached after 24 months (Nov 2028), with 2 missed: Jan 2029
    assert (g["at_deadline_normal"], g["at_deadline_after_miss"], g["short_by_at_deadline"]) == (360_000, 330_000, 20_000)
    assert (g["catch_up_monthly"], g["reach_month_now"], g["reach_month_after"]) == (15_910, "2028-11", "2029-01")


def test_increased_contributions():
    g = plan(goal=HOUSE["name"], mode="extra", saved=0, contribution=10_000, extra_contribution=5_000)
    # 3,50,000 / 10,000 = 35 months (Oct 2029); / 15,000 = 23.3 -> 24 months (Nov 2028): 11 months sooner
    assert (g["reach_month_now"], g["reach_month_after"], g["months_sooner"], g["new_contribution"]) == \
        ("2029-10", "2028-11", 11, 15_000)


def test_sip_linked_goal_contribution():
    p = profile({**HOUSE, "sip_linked": True, "saved_amount": 0}, sip={"status": "active", "monthly": 5_000})
    g = plan(p, goal=HOUSE["name"], mode="projection")
    # the SIP (5,000) is this goal's contribution: 24 x 5,000 = 1,20,000 by Nov 2028, 2,30,000 short.
    # what the goal can get: surplus after the SIP (15,000) + the SIP itself = 20,000
    assert (g["current_contribution"], g["current_contribution_source"], g["projected"], g["short_by"]) == (5_000, "sip", 120_000, 230_000)
    assert g["available_monthly"] == 20_000


def test_all_goals_feasibility():
    g = plan(profile(HOUSE, EF), mode="feasibility")
    # emergency fund: 2,40,000 by Nov 2027 from a 0 balance = 12 x 20,000; house 3,50,000 / 24 = 14,583.33 -> 14,584 rounded up (saved unknown -> 0)
    assert [x["required_monthly"] for x in g["goals"]] == [20_000, 14_584]
    assert (g["required_monthly_total"], g["available_monthly"], g["gap_monthly"], g["status"]) == (34_584, 20_000, 14_584, "does_not_fit")
    # 2026-12 audit follow-up: the emergency fund's savings are not on record either (no bank-balance default)
    assert g["other_goals_unknown_saved"] == [g["goals"][0]["goal"], HOUSE["name"]]


def test_returns_only_when_asked():
    assert plan(goal=HOUSE["name"], saved=0)["returns_pct"] == 0
    g = plan(goal=HOUSE["name"], saved=0, with_returns=True)
    r, n = 7 / 1200, 24
    assert g["returns_pct"] == 7 and g["required_monthly"] == math.ceil(350_000 * r / ((1 + r) ** n - 1))


def test_existing_safe_to_spend_saving_is_unchanged_by_the_refactor():
    # required_monthly_saving now shares monthly_needed; emergency fund at 7%: 2,40,000 over 12 months
    r = 7 / 1200
    expected = math.ceil(240_000 * r / ((1 + r) ** 12 - 1)) + math.ceil(350_000 * r / ((1 + r) ** 24 - 1))   # each goal rounded up
    assert run_scenario(profile(HOUSE, EF), "safe_to_spend")["extra"]["required_monthly_saving"] == expected


# ---------- conversation behaviour ----------
def test_asks_for_genuinely_missing_savings_only():
    out = run({"goal": HOUSE["name"], "deadline": "2028-05"})
    assert out["engine"] == {"error": "missing_info", "missing": ["saved"], "goal": HOUSE["name"],
                             "note": "How much is already saved towards this goal is not on record."}
    # the deadline is on record, so it is never asked for
    assert "deadline" not in run({"goal": HOUSE["name"], "saved": 0})["engine"].get("missing", [])


def test_uses_already_confirmed_savings():
    p = profile({**HOUSE, "saved_amount": 50_000})
    assert understand(ORIGINAL, p)["goal"]["saved_known"] is True
    g = run({"goal": HOUSE["name"], "deadline": "2028-05"}, p)["engine"]["extra"]["goal_plan"]
    assert (g["saved"], g["saved_source"], g["required_monthly"]) == (50_000, "confirmed", 16_667)


def test_does_not_change_the_saved_goal():
    p = profile()
    before = copy.deepcopy(p)
    out = run({"goal": HOUSE["name"], "deadline": "2028-05", "saved": 0}, p, ORIGINAL)
    assert p == before and out["engine"]["change"]["simulation"] is True


def test_explains_the_hypothetical_change():
    a = run({"goal": HOUSE["name"], "deadline": "2028-05", "saved": 0}, q=ORIGINAL)["answer"]
    assert "May 2028 (proposed; your saved deadline is November 2028)" in a
    assert "hypothetical calculation: your saved goal has not changed" in a
    assert "Required each month: ₹19,445" in a and "18 (from December 2026 to May 2028)" in a


@pytest.mark.parametrize("lang", ["en", "hi"])
@pytest.mark.parametrize("params", [
    {"goal": HOUSE["name"], "deadline": "2028-05", "saved": 0},
    {"goal": HOUSE["name"], "deadline": "2027-05", "saved": 0},
    {"goal": HOUSE["name"], "mode": "projection", "deadline": "2028-12", "saved": 0, "contribution": 10_000},
    {"goal": HOUSE["name"], "mode": "extra", "saved": 0, "contribution": 10_000, "extra_contribution": 5_000},
    {"goal": HOUSE["name"], "mode": "missed", "saved": 0, "contribution": 15_000, "missed_months": 2},
    {"goal": HOUSE["name"], "saved": 350_000},
    {"goal": HOUSE["name"], "deadline": "2026-10", "saved": 0},
    {"mode": "feasibility"},
])
def test_answers_show_only_engine_numbers(params, lang):
    p = profile(HOUSE, EF, lang=lang)
    out = run(params, p)
    e = out["engine"]
    assert out["source"] == "engine_template" and out["template_check"] == []      # guard's deterministic rules
    assert agent.unknown_numbers(out["answer"], e) == [] and G.language_ok(out["answer"], lang)
    assert "After the change" not in out["answer"]


# ---------- goals from the "What are you saving for?" picker ----------
def test_picker_labels_pass_through_intake_and_scenario_but_not_bad_values():
    from intake.web import clean_goals
    goals = [{"name": "Down payment for a house", "category": "Home & Property", "kind": "predefined",
              "target_amount": 350_000, "target_date": "2028-11"},
             {"name": "Photography studio", "category": "Custom", "kind": "custom", "target_amount": 350_000, "target_date": "2028-11"},
             {"name": "Old goal", "kind": "admin", "category": 5, "target_amount": 1, "target_date": "2027-01"}]
    for cleaned in (clean_goals(goals), profile(*goals)["goals"]):
        assert [(g.get("category"), g.get("kind")) for g in cleaned] == \
            [("Home & Property", "predefined"), ("Custom", "custom"), (None, None)]


def test_custom_goal_is_calculated_exactly_like_a_predefined_one():
    pre = {"name": "Down payment for a house", "category": "Home & Property", "kind": "predefined",
           "target_amount": 350_000, "target_date": "2028-11"}
    own = {**pre, "name": "Photography studio", "category": "Custom", "kind": "custom"}
    p = profile(pre, own)
    a, b = plan(p, goal=pre["name"], saved=0), plan(p, goal=own["name"], saved=0)
    assert a["required_monthly"] == b["required_monthly"] == 14_584   # 3,50,000 / 24, rounded up
    feas = plan(p, mode="feasibility")
    assert [x["required_monthly"] for x in feas["goals"]] == [14_584, 14_584]


def test_goal_names_from_the_picker_are_matched_in_questions():
    p = profile({"name": "Down payment for a house", "target_amount": 350_000, "target_date": "2028-11"},
                {"name": "Buy a car", "target_amount": 600_000, "target_date": "2029-06"})
    assert understand(ORIGINAL, p)["params"]["goal"] == "Down payment for a house"
    assert understand("How much should I save every month for the car?", p)["params"]["goal"] == "Buy a car"


def test_saving_the_required_amount_reaches_every_goal_on_time():
    """The goal saving safe-to-spend sets aside is exactly what the goal projection uses: spend the safe amount and
    every goal is reached by its date (rounding the requirement down used to leave a goal a few rupees, and a month, late)."""
    for goals in ([EF], [HOUSE], [HOUSE, EF]):
        r = run_scenario(profile(*goals), "safe_to_spend")
        if r["extra"]["safe_to_spend_before_floor"] > 0:
            assert r["scenario"]["monthly"]["surplus"] == r["extra"]["required_monthly_saving"]
            assert all(g["status"] == "on_track" for g in r["scenario"]["goals"]), r["scenario"]["goals"]
