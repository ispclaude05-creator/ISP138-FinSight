"""Engine and loader tests. No API key needed."""
import pytest

from scenario import engine as E
from scenario.agent import language_ok, template_answer, unknown_numbers
from scenario.profile import case_ids, load_profile


def test_loader_all_cases():
    ids = case_ids()
    assert len(ids) == 50
    p = load_profile("S01")
    assert p["income"]["salary_monthly"] == 47000 and p["fixed"]["rent_monthly"] == 11000
    assert p["period"] == {"start": "2026-09", "end": "2026-11", "months": 3}
    assert "holder_name" not in p and "pan_masked" not in p


def test_missing_page_cases_fall_back_to_transactions_and_warn():
    for c in ("S07", "S23"):
        p = load_profile(c)
        assert p["flags"] == ["balance_mismatch"] and p["spending"]["monthly_total"] > 0
        assert "data_warning" in E.run_scenario(p, "safe_to_spend")


def test_emi_formula():
    # 80 lakh, 8.5%, 20 years: standard amortisation EMI is about 69,426
    assert round(E.loan_emi(8_000_000, 8.5, 20)) == 69426
    assert round(E.loan_for_emi(E.loan_emi(1e6, 9, 10), 9, 10)) == 1_000_000


def test_months_to_reach():
    assert E.months_to_reach(100, 100, 0) == 0
    assert E.months_to_reach(0, 1000, 0) is None
    assert E.months_to_reach(0, 1200, 100) == 12  # interest makes it reach in month 12, not 13


def test_family_increase_cuts_surplus():
    p = load_profile("S01")
    r = E.run_scenario(p, "family_increase", amount=5000)
    assert r["scenario"]["monthly"]["surplus"] == r["baseline"]["monthly"]["surplus"] - 5000


def test_job_switch_bengaluru():
    p = load_profile("S03")  # pays no rent
    r = E.run_scenario(p, "job_switch", hike_pct=30, city="Bangalore")
    assert r["scenario"]["monthly"]["rent"] == 0
    assert r["scenario"]["monthly"]["income"] == round(62000 * 1.3 + p["income"]["other_income_monthly"])
    assert E.run_scenario(p, "job_switch", hike_pct=30, city="Mars")["error"] == "missing_info"


def test_home_loan_starts_later_and_checks_cap():
    r = E.run_scenario(load_profile("S02"), "home_loan", amount=8_000_000)
    assert r["scenario"]["monthly_from_month"]["starts_in_months"] == 12
    assert r["extra"]["new_emi"] == 69426 and r["extra"]["within_bank_limit"] is True


def test_sip_pause_and_restart():
    active = load_profile("S04")  # active SIP 10,000
    r = E.run_scenario(active, "pause_sip_for_ef")
    assert r["scenario"]["monthly"]["surplus"] - r["baseline"]["monthly"]["surplus"] == 10000
    paused = load_profile("S02")  # paused SIP 5,000
    r = E.run_scenario(paused, "restart_sip")
    assert r["params"]["amount"] == 5000
    assert r["baseline"]["monthly"]["surplus"] - r["scenario"]["monthly"]["surplus"] == 5000


def test_safe_to_spend_meets_goals():
    p = load_profile("S01")
    r = E.run_scenario(p, "safe_to_spend")
    if r["extra"]["safe_to_spend"] > 0:  # spending exactly the safe amount keeps every goal on time
        assert all(g["status"] == "on_track" for g in r["scenario"]["goals"])


def test_missing_info():
    p = load_profile("S01")
    assert E.run_scenario(p, "family_increase")["missing"] == ["amount"]
    assert E.run_scenario(p, "nonsense")["error"] == "unknown_question_type"


def test_answer_checks():
    eng = {"x": 123456, "y": 7.0}
    assert unknown_numbers("Surplus ₹1,23,456 at 7% over 3 steps", eng) == []
    assert unknown_numbers("Surplus ₹1,23,999", eng) == [123999.0]
    assert language_ok("आपकी बचत ₹5,000 है", "hi") and not language_ok("Your saving", "hi")
    assert language_ok("Your saving", "en")


@pytest.mark.parametrize("lang", ["en", "hi"])
def test_template_answer_uses_engine_numbers(lang):
    p = load_profile("S07")
    r = E.run_scenario(p, "family_increase", amount=5000)
    t = template_answer(r, lang)
    assert t.startswith("⚠") and unknown_numbers(t, r) == [] and language_ok(t, lang)


def test_sip_question_does_not_match_status():
    assert E.run_scenario(load_profile("S18"), "restart_sip")["error"] == "missing_info"  # never had a SIP
    r = E.run_scenario(load_profile("S37"), "restart_sip")  # already running
    assert r["scenario"]["monthly"] == r["baseline"]["monthly"]
    r = E.run_scenario(load_profile("S17"), "pause_sip_for_ef")  # nothing to pause
    assert r["scenario"]["monthly"] == r["baseline"]["monthly"] and r["notes"]


def test_template_uses_month_after_loan_starts():
    r = E.run_scenario(load_profile("S02"), "home_loan", amount=8_000_000)
    assert "−" not in template_answer(r, "en") and "-45,324" in template_answer(r, "en")
