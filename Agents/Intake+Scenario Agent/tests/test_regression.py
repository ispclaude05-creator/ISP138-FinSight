"""End-to-end regression scenarios for the analysis path (audit 2026-12), synthetic data only.

Each scenario goes through the same code the site uses: rules -> statement quality -> /api/intake snapshot ->
/api/ask run (Explainer + Compliance Guard, with no API key, so the deterministic fallback is what's shown).
Expected values are worked out by hand in the comments, not copied from the code's output.
No API key is used: anything that needs the AI is checked only for how it reports being unavailable.
"""
import json
import re
from pathlib import Path

import pytest

from explainer.pipeline import explain_checked
from guard import rules as G
from intake import pipeline, quality
from intake import web as intake_web
from intake.categorize import categorize, one_off_question
from scenario import web as scenario_web

SAMPLES = Path(__file__).resolve().parents[1] / "01 Intake Agent/tests/data/sample_statements"


@pytest.fixture(autouse=True)
def no_ai(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)


# ---------- helpers: a statement the way the reader would hand it over ----------
def stmt(rows, opening=10_000.0, start="2026-09-01", end="2026-09-30", closing="auto"):
    """rows: (date, description, amount[, printed balance]). Printed balances follow the amounts unless given."""
    lines, bal = [], opening
    for i, r in enumerate(rows):
        bal = round(bal + r[2], 2) if len(r) == 3 else r[3]
        lines.append({"id": i, "date": r[0], "description": r[1], "amount": float(r[2]), "balance": bal})
    header = {"period_start": start, "period_end": end, "opening_balance": opening,
              "closing_balance": bal if closing == "auto" else closing, "currency": "INR", "statement_type": "bank"}
    questions = []
    for l in lines:
        for q in (categorize(l), one_off_question(l)):
            if q:
                questions.append({"line": l["id"], **q})
    return header, lines, questions + quality.questions(header, lines)


def snap(header, lines, **extra):
    body = {"action": "snapshot", "header": header,
            "lines": [{k: v for k, v in l.items() if k not in ("id", "claude", "why")} for l in lines], **extra}
    status, out = intake_web.handle(json.dumps(body).encode())
    assert status == 200, out
    return out["profile"]


def run(profile, qtype, **params):
    body = {"action": "run", "profile": profile, "question": "q", "question_type": qtype, "params": params}
    status, out = scenario_web.handle(json.dumps(body).encode(), explain=explain_checked)
    assert status == 200, out
    return out


SAL = ("2026-09-01", "NEFT/SAL/Acme Tech Pvt Ltd/SEP SALARY", 50_000)
CLEAN = [SAL, ("2026-09-03", "UPI/RENT/Landlord Kumar", -15_000), ("2026-09-05", "ACH/HomeFin EMI", -5_000),
         ("2026-09-10", "POS/FreshMart Grocer", -6_000), ("2026-09-15", "UPI/Brew Cafe", -4_000)]


def clean_profile(**extra):
    h, l, _ = stmt(CLEAN)
    return snap(h, l, **extra)


def rohit():
    return pipeline.draft((SAMPLES / "04_overdraft_negative.pdf").read_bytes(), use_claude=False)


# ---------- 1-3: the recorded Rohit Verma case ----------
def test_01_rohit_as_printed():
    # statement: opening 2,140, credits 28,000, debits 44,749.93, closing -14,609.93 (manifest)
    # monthly: income 28,000; rent 15,000; EMIs 11,000; spending 44,749.93 - 26,000 = 18,749.93
    # surplus 28,000 - 44,749.93 = -16,749.93 -> -16,750; left after rent + EMIs 2,000
    d = rohit()
    assert d["quality"]["status"] == "reconciled" and d["quality"]["difference"] == 0
    p = snap(d["header"], d["lines"])
    assert p["income"]["salary_monthly"] == 28_000 and p["balances"]["overdrawn_by"] == 14_609.93
    assert "negative_balance" in p["flags"] and "balance_mismatch" not in p["flags"]
    out = run(p, "safe_to_spend")
    bd, x, ef = out["engine"]["breakdown"], out["engine"]["extra"], out["engine"]["baseline"]["emergency_fund"]
    assert (bd["income"], bd["rent_and_emis"], bd["left_after_obligations"], bd["spending"], bd["surplus"]) == \
        (28_000, 26_000, 2_000, 18_750, -16_750)
    assert x["safe_to_spend"] == 0 and x["why_zero"] == ["goal_saving_exceeds_what_is_left"]
    assert out["engine"]["overdrawn_by"] == 14_610
    # one emergency-fund target: 6 x 44,749.93 = 2,68,499.58 -> goal rounded to 2,68,000, used everywhere
    # 2026-12 audit follow-up: a bank balance is no longer assumed to be emergency savings (not confirmed until the user says)
    assert ef["target"] == p["goals"][0]["target_amount"] == 268_000 and ef["current_source"] == "not_confirmed"
    assert "Target ₹2,68,000" in out["answer"]     # Indian digit grouping, as on the page
    assert "After the change" not in out["answer"] and "overdrawn by ₹14,610" in out["answer"]


def test_02_rohit_salary_misread_is_located_and_corrected_from_balances():
    # the recording: salary read as 30,000 while the printed balance went 2,140 -> 30,140 (+28,000)
    d = rohit()
    sal = d["lines"][0]
    assert sal["category"] == "salary"
    sal["amount"] = 30_000.0
    q = quality.assess(d["header"], d["lines"])
    # expected closing 2,140 + 30,000 - 44,749.93 = -12,609.93; printed -14,609.93; difference -2,000
    assert q["status"] == "unreconciled" and q["difference"] == -2_000 and q["expected_closing"] == -12_609.93
    assert q["row_breaks"] == [{"line": 0, "expected_amount": 28_000, "read_amount": 30_000, "kind": "amount"}]
    [ask] = quality.questions(d["header"], d["lines"])
    assert ask["default"] == 30_000 and [o["value"] for o in ask["options"]] == [28_000, 30_000]   # never changed silently
    p = snap(d["header"], d["lines"])
    assert p["quality"]["status"] == "unreconciled" and p["quality"]["provisional"] and "balance_mismatch" in p["flags"]
    out = run(p, "safe_to_spend")
    assert out["engine"]["data_warning"].startswith("Statement does not reconcile (a difference of 2,000.00)")
    assert out["answer"].startswith("⚠ Statement does not reconcile")


def test_03_answering_the_question_reconciles():
    d = rohit()
    d["lines"][0]["amount"] = 28_000.0          # the user picks the balance-implied figure offered in test 02
    p = snap(d["header"], d["lines"])
    assert p["quality"]["status"] == "reconciled" and p["income"]["salary_monthly"] == 28_000 and p["reconciles"]


# ---------- 4-7: reconciliation ----------
def test_04_clean_month():
    # income 50,000; rent 15,000; EMI 5,000; spending 6,000 + 4,000 = 10,000; outflow 30,000; surplus 20,000
    h, l, qs = stmt(CLEAN)
    assert [x["category"] for x in l] == ["salary", "rent", "emi", "groceries", "dining"] and not qs
    assert all(x["basis"] == "rule" for x in l)
    p = snap(h, l)
    assert p["quality"]["status"] == "reconciled" and p["period"]["months"] == 1 and p["notes"] == []
    out = run(p, "safe_to_spend")
    bd, x = out["engine"]["breakdown"], out["engine"]["extra"]
    assert (bd["income"], bd["obligations"], bd["spending"], bd["outflow"], bd["surplus"]) == (50_000, 20_000, 10_000, 30_000, 20_000)
    assert x["safe_to_spend_before_floor"] + x["required_monthly_saving"] == 50_000 - 20_000   # income - fixed - saving
    assert "data_warning" not in out["engine"]


def test_05_missing_closing_balance_is_incomplete():
    h, l, _ = stmt(CLEAN, closing=None)
    assert quality.assess(h, l)["status"] == "incomplete"
    p = snap(h, l)
    assert "statement_incomplete" in p["flags"] and not p["reconciles"]
    assert "incomplete" in run(p, "safe_to_spend")["engine"]["data_warning"]


def test_06_row_read_twice():
    rows = CLEAN[:4] + [("2026-09-10", "POS/FreshMart Grocer", -6_000, 34_000.0)] + CLEAN[4:]
    # true closing 10,000 + 50,000 - 30,000 = 30,000; read debits 36,000 -> expected 24,000; difference +6,000
    h, l, qs = stmt(rows, closing=30_000.0)
    l[5]["balance"] = 30_000.0
    q = quality.assess(h, l)
    assert q["status"] == "unreconciled" and q["difference"] == 6_000 and q["duplicates"] == [{"line": 4, "duplicate_of": 3}]
    assert q["row_breaks"] == []
    assert any(x["kind"] == "duplicate" and x["default"] == "keep" for x in quality.questions(h, l))
    p = snap(h, [x for x in l if x["id"] != 4])     # the user removes the copy
    assert p["quality"]["status"] == "reconciled" and p["spending"]["monthly_total"] == 10_000


def test_07_money_in_out_swapped():
    rows = CLEAN + [("2026-09-20", "POS/FuelPoint Petrol", 900, 29_100.0)]   # balance fell by 900
    h, l, _ = stmt(rows, closing=29_100.0)
    q = quality.assess(h, l)
    assert q["row_breaks"] == [{"line": 5, "expected_amount": -900, "read_amount": 900, "kind": "sign"}]
    assert q["difference"] == -1_800 and q["status"] == "unreconciled"


def test_07b_edited_printed_balance_is_not_offered_as_an_amount_fix():
    # 28_balance_mismatch.pdf (synthetic): every amount is right (credits 52,000, debits 47,892.97 per the manifest),
    # but one printed balance and the closing balance were raised by 5,000
    d = pipeline.draft((SAMPLES / "28_balance_mismatch.pdf").read_bytes(), use_claude=False)
    q = d["quality"]
    assert (q["total_credits"], q["total_debits"], q["difference"]) == (52_000, 47_892.97, 5_000)
    assert [b["kind"] for b in q["row_breaks"]] == ["balance", "balance"]
    assert not [x for x in d["questions"] if x["kind"] == "amount"] and "edited" in q["issues"][1]


# ---------- 8-12: classification ----------
def test_08_own_account_transfers_are_not_income_or_spending():
    h, l, _ = stmt(CLEAN + [("2026-09-18", "IMPS/OWN A/C TRANSFER FROM SAVINGS", 20_000),
                            ("2026-09-19", "NEFT/SELF TRANSFER TO RD", -5_000)])
    assert [x["category"] for x in l[-2:]] == ["transfer", "transfer"]
    p = snap(h, l)
    assert p["income"]["other_income_monthly"] == 0 and p["spending"]["monthly_total"] == 10_000
    assert any("own accounts" in n for n in p["notes"]) and p["quality"]["status"] == "reconciled"


def test_09_loan_disbursal_is_not_income():
    h, l, _ = stmt(CLEAN + [("2026-09-12", "LOAN DISBURSAL/PERSONAL LOAN 8812", 100_000)])
    assert l[-1]["category"] == "transfer"
    assert snap(h, l)["income"] == {"salary_monthly": 50_000, "salary_employer": "Acme Tech Pvt Ltd", "other_income_monthly": 0}


def test_10_overdraft_interest_and_charges_are_their_own_category():
    h, l, _ = stmt(CLEAN + [("2026-09-30", "OD INTEREST DEBIT", -350), ("2026-09-30", "SMS CHARGES Q3", -15)])
    assert [x["category"] for x in l[-2:]] == ["bank_charges", "bank_charges"]
    p = snap(h, l)
    assert p["spending"]["by_category"]["bank_charges"] == 365 and p["spending"]["monthly_total"] == 10_365


def test_11_refund_is_not_income():
    h, l, _ = stmt(CLEAN + [("2026-09-16", "REFUND/Zesto Order 4471", 500)])
    p = snap(h, l)
    assert l[-1]["category"] == "refund" and p["income"]["other_income_monthly"] == 0
    assert any("Refunds" in n for n in p["notes"])


def test_12_unknown_credit_is_asked_not_assumed():
    h, l, qs = stmt(CLEAN + [("2026-09-21", "IMPS/Rahul Mehta", 3_000)])
    assert l[-1]["basis"] == "guess" and l[-1]["category"] == "other_income"
    q = next(x for x in qs if x["line"] == 5)
    assert q["text"] == "Is this money in new income?" and "transfer" in [o["value"] for o in q["options"]]
    assert snap(h, l)["quality"]["unclassified_lines"] == 1


# ---------- 13-17: monthly normalisation ----------
def test_13_45_day_statement():
    rows = [("2026-09-01", SAL[1], 50_000), ("2026-09-03", "UPI/RENT/Landlord Kumar", -15_000),
            ("2026-09-10", "POS/FreshMart Grocer", -4_500), ("2026-10-01", SAL[1], 50_000),
            ("2026-10-03", "UPI/RENT/Landlord Kumar", -15_000), ("2026-10-10", "POS/FreshMart Grocer", -4_500)]
    p = snap(*stmt(rows, end="2026-10-15")[:2])
    # 45 days = 45 / 30.44 = 1.48 months. Salary and rent were paid in 2 months: 1,00,000 / 2 = 50,000;
    # 30,000 / 2 = 15,000. Groceries 9,000 / 1.48 = 6,081.08 (old code: 2 calendar months -> 4,500)
    assert p["period"]["days"] == 45 and p["period"]["months"] == 1.48 and p["period"]["method"] == "days_over_30.44"
    assert p["income"]["salary_monthly"] == 50_000 and p["fixed"]["rent_monthly"] == 15_000
    assert p["spending"]["monthly_total"] == 6_081.08


def test_14_short_statement_across_two_months():
    rows = [("2026-09-28", "POS/FreshMart Grocer", -3_000), ("2026-10-01", SAL[1], 50_000)]
    p = snap(*stmt(rows, start="2026-09-25", end="2026-10-05")[:2])
    # 11 days = 0.36 months; one salary = 50,000 a month (old code: 2 months -> 25,000); 3,000 / 0.36 = 8,333.33
    assert p["period"]["months"] == 0.36 and p["income"]["salary_monthly"] == 50_000
    assert p["spending"]["monthly_total"] == 8_333.33


def test_15_one_off_expense_is_asked_and_kept_out_when_marked():
    h, l, qs = stmt(CLEAN + [("2026-09-22", "POS/Gadget Hub Laptop", -60_000)])
    q = next(x for x in qs if x["line"] == 5)
    assert q["kind"] == "one_off" and q["default"] == "monthly"     # never excluded unless the user says so
    assert snap(h, l)["spending"]["monthly_total"] == 70_000
    l[5]["one_off"] = True
    p = snap(h, l)
    assert p["spending"]["monthly_total"] == 10_000 and p["one_off"] == {"spending_total": 60_000, "income_total": 0, "lines": 1}


def test_16_bonus_defaults_to_one_off():
    h, l, qs = stmt(CLEAN + [("2026-09-25", "NEFT/SAL/Acme Tech/ANNUAL BONUS", 40_000)])
    q = next(x for x in qs if x["line"] == 5)
    assert l[5]["category"] == "salary" and q["kind"] == "one_off" and q["default"] == "one_off"
    l[5]["one_off"] = True                         # the default the page applies if the user skips
    assert snap(h, l)["income"]["salary_monthly"] == 50_000


def test_17_two_salaries_in_one_month_are_flagged():
    h, l, _ = stmt(CLEAN + [("2026-09-25", "NEFT/SAL/Acme Tech/ANNUAL BONUS", 40_000)])
    p = snap(h, l)                                 # kept as regular: 90,000 this month, and a note says so
    assert p["income"]["salary_monthly"] == 90_000 and any("more than once" in n for n in p["notes"])


# ---------- 18-20: emergency fund and safe-to-spend ----------
def test_18_confirmed_savings_are_used_for_the_emergency_fund():
    out = run(clean_profile(emergency_savings=90_000), "safe_to_spend")
    ef = out["engine"]["baseline"]["emergency_fund"]
    # 90,000 / 30,000 outflow = 3.0 months; target 6 x 30,000 = 1,80,000; remaining 90,000
    assert (ef["current"], ef["current_source"], ef["cover_months"], ef["target"], ef["remaining"]) == \
        (90_000, "user", 3.0, 180_000, 90_000)


def test_18b_emergency_savings_input_is_validated():
    h, l, _ = stmt(CLEAN)
    for bad in ("90000", -5):   # the page sends a number; text and negatives are refused, not guessed
        body = {"action": "snapshot", "header": h, "lines": [{k: v for k, v in x.items() if k != "id"} for x in l],
                "emergency_savings": bad}
        assert intake_web.handle(json.dumps(body).encode())[0] == 400


def test_19_emergency_fund_without_confirmed_savings_says_where_it_came_from():
    p = clean_profile()
    ef = run(p, "pause_sip_for_ef")["engine"]["baseline"]["emergency_fund"]
    # 2026-12 audit follow-up: a bank balance is no longer assumed to be emergency savings (not confirmed until the user says)
    assert (ef["current"], ef["current_source"], ef["cover_months"]) == (None, "not_confirmed", None)
    assert ef["target"] == p["goals"][0]["target_amount"] and ef["remaining"] == ef["target"]   # counted from 0, and said so
    assert any("Emergency savings are not confirmed" in n for n in run(p, "pause_sip_for_ef")["engine"]["notes"])
    # once the user says 30,000: 30,000 / 30,000 a month of costs -> 1.0 month
    p["emergency_fund"] = {"amount": 30_000}
    ef = run(p, "pause_sip_for_ef")["engine"]["baseline"]["emergency_fund"]
    assert (ef["current"], ef["current_source"], ef["cover_months"]) == (30_000, "user", 1.0)


def test_20_safe_to_spend_never_says_after_the_change():
    out = run(clean_profile(), "safe_to_spend")
    e = out["engine"]
    assert e["change"]["is_what_if"] is False and "After the change" not in out["answer"]
    assert re.search(r"Safe to spend ₹[\d,]+: money in ₹", out["answer"])   # one equation, every deduction shown
    assert any("changed nothing" in r for r in G.check("After the change you keep ₹20,000.", e, {}, "q", "en"))


# ---------- 21-24: every what-if records what changed ----------
def test_21_family_increase():
    p = clean_profile()
    c = run(p, "family_increase", amount=5_000)["engine"]["change"]
    assert c["changed"] == [{"field": "family", "before": 0, "after": 5_000}]
    assert (c["surplus_before"], c["surplus_after"], c["difference"]) == (20_000, 15_000, -5_000)
    assert c["simulation"] and c["snapshot"] == {"period_end": "2026-09", "source": "upload", "quality": "reconciled"}


def test_22_home_loan():
    # 30 lakh, 8.5% a year, 20 years: r = 0.085 / 12, n = 240, EMI = P r (1+r)^n / ((1+r)^n - 1)
    r, n = 0.085 / 12, 240
    emi = round(3_000_000 * r * (1 + r) ** n / ((1 + r) ** n - 1))
    c = run(clean_profile(), "home_loan", amount=3_000_000)["engine"]["change"]
    assert c["starts_in_months"] == 12 and c["difference"] == -emi
    assert c["changed"] == [{"field": "emis", "before": 5_000, "after": 5_000 + emi}]


def test_23_job_switch():
    # 30% hike: 65,000; Bengaluru rent x1.4 = 21,000, spending x1.15 = 11,500; surplus 65,000 - 21,000 - 5,000 - 11,500
    c = run(clean_profile(), "job_switch", hike_pct=30, city="Bangalore")["engine"]["change"]
    assert c["surplus_after"] == 27_500 and c["difference"] == 7_500
    assert {d["field"] for d in c["changed"]} == {"income", "rent", "spending"}


def test_24_sip_restart_and_pause():
    months = [("2026-07", "JUL"), ("2026-08", "AUG"), ("2026-09", "SEP")]
    rows = [r for m, _ in months for r in ((f"{m}-01", SAL[1], 50_000), (f"{m}-03", "UPI/RENT/Landlord Kumar", -15_000))]
    rows.insert(2, ("2026-07-07", "SIP/Banyan MF Flexicap", -5_000))
    paused = snap(*stmt(rows, start="2026-07-01")[:2])
    # last SIP 7 Jul, statement ends 30 Sep: 85 days > 45 -> paused 5,000
    assert paused["sip"] == {"status": "paused", "monthly": 5_000}
    c = run(paused, "restart_sip")["engine"]["change"]
    assert c["changed"] == [{"field": "sip", "before": 0, "after": 5_000}] and c["difference"] == -5_000
    h, l, _ = stmt(CLEAN + [("2026-09-07", "SIP/Banyan MF Flexicap", -5_000)])
    c = run(snap(h, l), "pause_sip_for_ef")["engine"]["change"]
    assert c["changed"] == [{"field": "sip", "before": 5_000, "after": 0}] and c["difference"] == 5_000


# ---------- AI and guard reporting, no API key ----------
@pytest.mark.parametrize("qtype,params", [("family_increase", {"amount": 5_000}), ("home_loan", {"amount": 3_000_000}),
                                          ("job_switch", {"hike_pct": 30, "city": "bengaluru"}), ("restart_sip", {}),
                                          ("pause_sip_for_ef", {}), ("safe_to_spend", {})])
@pytest.mark.parametrize("lang", ["en", "hi"])
def test_fallback_is_labelled_and_passes_the_guard_rules(qtype, params, lang):
    p = {**clean_profile(), "language": lang}
    out = run(p, qtype, **params)
    if "error" in out["engine"]:          # restart_sip with no SIP on record: asks for the amount
        assert out["engine"]["missing"]
        return
    assert out["fallback"] == "claude_unavailable: not_configured" and out["source"] == "engine_template"
    assert out["status"] == {"explainer": "not_configured", "guard": "not_run"}
    assert out["template_check"] == []    # the fixed wording passes the guard's deterministic rules
    assert out["diagnostics"] == {"explainer_error": "not_configured"}


def test_nothing_read_is_an_extraction_error():
    assert quality.assess({"opening_balance": 0, "closing_balance": 0}, [])["status"] == "extraction_error"


def test_scenario_api_keeps_overdraft_and_quality():
    d = rohit()
    p = snap(d["header"], d["lines"])
    clean = scenario_web.clean_profile(p)
    assert clean["balances"]["overdrawn_by"] == 14_609.93 and "negative_balance" in clean["flags"]
    assert clean["quality"]["status"] == "reconciled" and clean["reconciles"]


def test_safe_to_spend_wording_uses_todays_emergency_fund():
    # found in the browser journey: the fixed wording used the "spend exactly the safe amount" side (0.7 months)
    # while the dashboard showed today's cover (0.4 months)
    p = clean_profile()
    p["emergency_fund"] = {"amount": 30_000}   # cover months need confirmed savings (2026-12 audit follow-up)
    out = run(p, "safe_to_spend")
    cover = out["engine"]["baseline"]["emergency_fund"]["cover_months"]
    assert f"{cover} months of costs" in out["answer"]
