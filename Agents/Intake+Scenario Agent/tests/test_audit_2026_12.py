"""Production bug audit, 2026-12: scenarios A-J that run in Python (the page-level halves are in
audit_journey.test.js). Synthetic data only: tests/data/audit_2026_12 is made by tools/make_audit_statement.py.
Expected values are worked out by hand in the comments, not copied from the code's output."""
import copy
import json
from pathlib import Path

import pytest

from explainer.pipeline import explain_checked
from guard import rules as G
from intake import facts as F
from intake import pipeline, quality
from intake import web as intake_web
from scenario import web as scenario_web
from scenario.agent import template_answer
from scenario.engine import breakdown, monthly_budget, run_scenario
from scenario.profile import load_profile

AUDIT = Path(__file__).resolve().parents[1] / "01 Intake Agent/tests/data/audit_2026_12/family_transfers_reversal.pdf"


@pytest.fixture(autouse=True)
def no_ai(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)


def audit_draft():
    return pipeline.draft(AUDIT.read_bytes(), use_claude=False)


def confirm(d, answers=None):
    """What the upload page sends on Confirm: each question's answer (or its default) applied to its lines."""
    lines = [dict(l) for l in d["lines"]]
    for i, q in enumerate(d["questions"]):
        a = (answers or {}).get(i, q["default"])
        if q["kind"] == "category":
            for n in q.get("lines") or [q["line"]]:
                lines[n]["category"], lines[n]["basis"] = a, "user"
    body = {"action": "snapshot", "header": d["header"],
            "lines": [{k: l.get(k) for k in ("date", "description", "amount", "balance", "category", "basis", "one_off")} for l in lines]}
    status, out = intake_web.handle(json.dumps(body).encode())
    assert status == 200, out
    return out["profile"], lines


# ---------- B: money sent home ----------
def test_B_recurring_family_payments_are_one_question_then_money_sent_home():
    d = audit_draft()
    family = [q for q in d["questions"] if q.get("recurring")]
    # three ₹8,000 payments to SHASHI SHAH/FAMILY, one per month: one question for all three, not three
    assert len(family) == 1 and len(family[0]["lines"]) == 3 and family[0]["default"] == "family"
    assert "Is this money you send home?" in family[0]["text"] and "₹24,000" in family[0]["text"]
    assert all(d["lines"][n]["amount"] == -8_000 for n in family[0]["lines"])
    p, lines = confirm(d)
    # 3 months, paid in 3 months: 24,000 / 3 = 8,000 a month, and not in day-to-day spending
    assert p["fixed"]["family_monthly_total"] == 8_000
    assert p["spending"]["by_category"]["other"] == 0
    # the ₹1,200 to the same person for books is a different payment: not grouped, not family
    books = next(l for l in lines if "BOOKS" in l["description"])
    assert books["category"] == "education"
    # own-account transfer: neither spending nor income
    own = next(l for l in lines if "SELF TRANSFER" in l["description"])
    assert own["category"] == "transfer"


def test_B_answer_no_keeps_the_payments_out_of_money_sent_home():
    d = audit_draft()
    i = next(i for i, q in enumerate(d["questions"]) if q.get("recurring"))
    p, _ = confirm(d, {i: "transfer"})   # "No, to my own account"
    assert p["fixed"]["family_monthly_total"] == 0 and p["spending"]["by_category"]["other"] == 0


def test_B_unrelated_payments_to_one_person_are_not_grouped():
    lines = [{"date": "2026-10-01", "description": "UPI/Priya Nair", "amount": -8_000.0, "balance": None},
             {"date": "2026-10-09", "description": "UPI/Priya Nair", "amount": -350.0, "balance": None},
             {"date": "2026-10-20", "description": "UPI/Priya Nair", "amount": -2_100.0, "balance": None}]
    qs = pipeline.classify({}, lines)
    assert not [q for q in qs if q.get("recurring")]   # three different amounts: three separate questions
    assert sorted(q["line"] for q in qs if q["kind"] == "category") == [0, 1, 2]


# ---------- C: balances printed on the label's own line; 46 lines reconcile ----------
def test_C_46_transactions_reconcile():
    d = audit_draft()
    q = d["quality"]
    # opening 52,340.00 and closing 1,12,499.33 printed as "Opening Balance: Rs. ..." (the old reader found neither)
    assert (d["header"]["opening_balance"], d["header"]["closing_balance"]) == (52_340.0, 112_499.33)
    assert q["status"] == "reconciled" and q["transactions"] == 46 and q["difference"] == 0 and q["balances_from"] == "printed"
    assert q["expected_closing"] == q["closing_balance"]   # opening + credits - debits = closing
    p, _ = confirm(d)
    assert p["quality"]["status"] == "reconciled" and p["reconciles"] and not p["quality"]["provisional"]
    assert p["balances"]["opening"] == 52_340.0 and p["balances"]["closing"] == 112_499.33


def test_C_unreadable_balances_come_from_running_balances_but_one_missing_stays_incomplete():
    d = audit_draft()
    h = {**d["header"], "opening_balance": None, "closing_balance": None}
    q = quality.assess(h, d["lines"])
    assert q["status"] == "reconciled" and q["balances_from"] == "running_balances"
    assert (q["opening_balance"], q["closing_balance"]) == (52_340.0, 112_499.33)
    assert any("worked out from the statement's running balances" in i for i in q["issues"])
    q1 = quality.assess({**d["header"], "closing_balance": None}, d["lines"])
    assert q1["status"] == "incomplete"   # one printed and one missing: a page may be missing; can't be checked


# ---------- D: a failed UPI payment and its reversal ----------
def test_D_failed_payment_and_reversal_are_neither_spending_nor_income():
    d = audit_draft()
    rev = [l for l in d["lines"] if l["category"] == "reversed"]
    assert [(l["description"], l["amount"]) for l in rev] == [("UPI/GadgetHub/FAILED", -4_499.0), ("UPI REVERSAL/GadgetHub", 4_499.0)]
    assert rev[0]["reversal_of"] == rev[1]["id"] and rev[1]["reversal_of"] == rev[0]["id"]   # linked to each other
    assert not [q for q in d["questions"] if d["lines"][q["line"]]["category"] == "reversed"]   # nothing to ask
    p, _ = confirm(d)
    assert p["income"]["other_income_monthly"] == 0                    # the reversal is not income
    assert p["spending"]["by_category"]["shopping"] < 4_499 / 3 + 3_000  # nor is the failed payment spending
    assert any("Failed payments" in n for n in p["notes"])


def test_D_refund_is_never_recurring_income():
    lines = [{"date": f"2026-{m:02d}-05", "description": "REFUND/ShopNest Online", "amount": 499.0, "balance": None} for m in (8, 9, 10)]
    pipeline.classify({}, lines)
    assert {l["category"] for l in lines} == {"refund"}   # a rule placed them: not grouped, not income


# ---------- A: salary provenance (chat side; the page side is in audit_journey.test.js) ----------
def test_A_only_the_users_own_words_become_a_salary():
    for said in ("I paid 29000 for my laptop", "I paid 29,000 to my landlord as deposit", "My wife earns 29000",
                 "I got paid 29000 bonus"):
        assert not [u for u in F.extract(said) if u["field"] == "income.salary_monthly"], said
    assert F.extract("paid 29000 credit card bill")[0]["value"] == 29_000   # "credit" is not "crore"
    assert F.extract("My take-home is 45,000")[0] == {"field": "income.salary_monthly", "value": 45_000, "label": "Take-home salary"}


# ---------- J: one calculation chain, deterministic, rounding included ----------
def profile_85k():
    p = copy.deepcopy(load_profile("S01"))
    p["income"].update(salary_monthly=85_000, other_income_monthly=0)
    p["fixed"].update(rent_monthly=18_000, emi_monthly_total=6_500, family_monthly_total=8_000, credit_card_bill_monthly=0)
    return p


def test_J_left_after_fixed_costs_names_every_deduction():
    r = run_scenario(profile_85k(), "safe_to_spend")
    # 85,000 - 18,000 - 6,500 - 8,000 = 52,500: the ₹8,000 sent home is named, not hidden behind "rent and EMIs"
    assert r["breakdown"]["left_after_obligations"] == 52_500
    assert ("Money in ₹85,000. Rent ₹18,000, loan EMI ₹6,500, money sent home ₹8,000, so ₹52,500 is left after fixed costs."
            in template_answer(r, "en"))
    assert "Calculated by FinSight's engine" not in template_answer(r, "en")
    assert template_answer(r, "en").startswith("Here is your month, from your numbers")


def test_J_safe_to_spend_and_left_over_add_up_from_the_parts_shown():
    p = profile_85k()   # fractions on purpose: each part rounds on its own, totals must still add up
    p["income"]["salary_monthly"] = 85_913.4
    p["fixed"].update(rent_monthly=18_000.4, emi_monthly_total=6_500.4, family_monthly_total=0)
    p["sip"] = {"status": "active", "monthly": 7_499.4}
    r = run_scenario(p, "safe_to_spend")
    bd, x = r["breakdown"], r["extra"]
    # shown: income 85,913; fixed 18,000 + 6,500 = 24,500; SIP 7,499; so fixed + SIP = 31,999
    assert (bd["income"], bd["obligations"], x["sip"], x["fixed_monthly"]) == (85_913, 24_500, 7_499, 31_999)
    assert x["safe_to_spend_before_floor"] == 85_913 - 31_999 - x["required_monthly_saving"]   # exactly, no ±1
    assert x["left_after_fixed_costs"] - x["sip"] - x["required_monthly_saving"] == x["safe_to_spend_before_floor"]
    assert bd["left_after_obligations"] - bd["sip"] - bd["spending"] == bd["surplus"]          # left over
    assert sum(f["amount"] for f in bd["fixed"]) == bd["obligations"]
    # left over (after actual spending) and safe to spend (a budget for spending) are different things, both shown
    assert "left over each month" in template_answer(r, "en") and "− goal saving" in template_answer(r, "en")


def test_J_same_inputs_same_numbers():
    assert run_scenario(profile_85k(), "safe_to_spend") == run_scenario(profile_85k(), "safe_to_spend")


# ---------- E: one goal status everywhere ----------
def test_E_goal_status_in_the_wording_matches_the_goals_table():
    for case in ("S01", "S02", "S03", "S04", "S05"):
        r = run_scenario(load_profile(case), "safe_to_spend")
        late = [g["goal"] for g in r["baseline"]["goals"] if g["status"] != "on_track"]
        assert ("Goals not on track: " + (", ".join(late) or "none")) in template_answer(r, "en"), case


def test_E_delayed_change_says_the_month():
    r = run_scenario(load_profile("S01"), "home_loan", amount=2_000_000, rate_pct=9, years=20, start_in_months=12)
    ym = r["change"]["starts_ym"]
    assert ym and r["scenario"]["monthly_from_month"]["starts_ym"] == ym
    assert "from month" not in template_answer(r, "en") and "(from " in template_answer(r, "en")


# ---------- G: product selection escalates, also through /api/ask and the chat ----------
@pytest.mark.parametrize("q", ["Should I put my savings in a small cap mutual fund?", "Which SIP is best for me?",
                               "Kaunsa mutual fund lena chahiye?", "क्या मुझे स्मॉल कैप में निवेश करना चाहिए?"])
def test_G_product_selection_escalates_end_to_end(q):
    p = load_profile("S01")
    out = explain_checked(p, q, run_scenario(p, "safe_to_spend"))
    assert out["guard"]["verdict"] == "escalate" and out["status"]["guard"] == "escalated" and "SEBI" in out["answer"]
    status, r = scenario_web.handle(json.dumps({"action": "chat", "profile": p, "lines": [], "meta": {}, "context": {},
                                                "message": q}).encode(), explain=explain_checked)
    assert status == 200 and r["kind"] == "advice"


def test_G_neutral_education_is_not_escalated():
    assert not G.asks_for_product("What is a small cap fund?") and not G.asks_for_product("How does a SIP work?")


# ---------- H: the AI trace says what ran, never more ----------
def test_H_no_key_means_no_ai_and_no_guard_claim():
    p = load_profile("S01")
    out = explain_checked(p, "Explain my month", run_scenario(p, "safe_to_spend"))
    assert out["source"] == "engine_template" and out["status"] == {"explainer": "not_configured", "guard": "not_run"}
    assert out["guard"]["verdict"] == "skipped" and out["template_check"] == []   # the fixed wording passed the rules
