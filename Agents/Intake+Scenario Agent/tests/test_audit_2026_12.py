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
from scenario.agent import goal_label, month_name, template_answer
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
    family = [q for q in d["questions"] if q.get("recurring") and q.get("suggested") != "rent"]   # rent is asked about too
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
    i = next(i for i, q in enumerate(d["questions"]) if q.get("suggested") == "family")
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
    t = template_answer(r, "en")
    assert "Money in ₹85,000. Fixed costs ₹32,500 (rent ₹18,000, loan EMI ₹6,500, money sent home ₹8,000)" in t
    x = r["extra"]   # the safe-to-spend equation starts from money in and shows every deduction (24 Dec change list 4.2)
    assert f"Safe to spend ₹{x['safe_to_spend']:,}: money in ₹85,000 − fixed costs ₹32,500 − " in t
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
        late = [goal_label(g["goal"], "en", lower=True) for g in r["baseline"]["goals"] if g["status"] != "on_track"]
        t = template_answer(r, "en")   # readable names: "emergency fund", not "Emergency fund (6 months of expenses)"
        assert (f"Goal{'s' if len(late) > 1 else ''} behind schedule: " + ", ".join(late) if late else "All goals are on track.") in t, case
        assert "(6 months of expenses)" not in t


def test_E_delayed_change_says_the_month():
    r = run_scenario(load_profile("S01"), "home_loan", amount=2_000_000, rate_pct=9, years=20, start_in_months=12)
    ym = r["change"]["starts_ym"]
    assert ym and r["scenario"]["monthly_from_month"]["starts_ym"] == ym
    assert "from month" not in template_answer(r, "en") and f" from {month_name(ym)}:" in template_answer(r, "en")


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


# ================= follow-up: coverage dates, emergency fund, Hindi chat replies =================
import re

from intake import ledger as L
from scenario import assistant as A
from test_chat import Chat

PRIMARY_OK = {f: {"status": "confirmed"} for f in ("income.salary_monthly", "sip.status", "balances.closing")}


def audit_chat(lang="en", goals=None, meta=PRIMARY_OK, **profile):
    p, lines = confirm(audit_draft())
    p.update(language=lang, **profile)
    if goals is not None:
        p["goals"] = goals
    return Chat(p, [{k: l.get(k) for k in ("date", "description", "amount", "balance", "category", "basis", "one_off")} for l in lines],
                meta=dict(meta))


EF_45K = [{"name": "Emergency fund", "target_amount": 45_000, "target_date": "2027-12"}]


# ---------- coverage: the statement's printed period, not the first and last transaction ----------
def test_coverage_is_the_printed_statement_period():
    c = audit_chat()
    # the statement is printed as 01-08-2026 to 31-10-2026; its last transaction is on 29 Oct
    assert max(l["date"] for l in c.lines) == "2026-10-29" and c.p["period"]["last_day"] == "2026-10-31"
    assert "Your statement covers 1 Aug 2026 to 31 Oct 2026." in c.say("")["reply"]
    r = c.say("What are my recurring payments?")
    assert "_Period: 1 Aug 2026 to 31 Oct 2026, the whole statement._" in r["reply"] and "29 Oct" not in r["reply"]
    assert "आपका स्टेटमेंट 1 अगस्त 2026 से 31 अक्टूबर 2026 तक का है" in audit_chat("hi").say("")["reply"]


def test_coverage_october_is_a_whole_month_by_the_printed_period():
    c = audit_chat()
    assert "only part of" not in c.say("How much did I spend in October?")["reply"]
    # without the printed period only the transactions are known: 29 Oct is then (correctly) a partial month
    c2 = audit_chat()
    c2.p["period"] = {"end": "2026-10"}
    assert "Your statement covers 1 Aug 2026 to 29 Oct 2026" in c2.say("")["reply"]
    assert "only part of October 2026" in c2.say("How much did I spend in October?")["reply"]


def test_coverage_never_extends_past_the_transactions_it_was_given():
    lines = [{"date": "2026-08-03", "amount": -1}, {"date": "2026-10-29", "amount": -1}]
    assert L.coverage(lines)["first_day"] == "2026-08-03"
    assert L.coverage(lines, {"first_day": "2026-08-01", "last_day": "2026-10-31"})["last_day"] == "2026-10-31"
    # a stated period that doesn't hold every transaction (another statement's) is not used
    assert L.coverage(lines, {"first_day": "2026-09-01", "last_day": "2026-10-31"})["first_day"] == "2026-08-03"
    assert L.coverage([], {"first_day": "2026-08-01", "last_day": "2026-10-31"}) is None


def test_coverage_the_api_keeps_only_real_dates():
    p = load_profile("S01")
    p["period"] = {"end": "2026-10", "first_day": "2026-08-01", "last_day": "2026-13-45"}
    clean = scenario_web.clean_profile(p)["period"]
    assert clean == {"end": "2026-10", "first_day": "2026-08-01", "last_day": None}


# ---------- emergency fund: the target and the savings, each from its own source ----------
def test_ef_goal_target_is_kept_and_the_guideline_is_shown_beside_it():
    c = audit_chat(goals=EF_45K)
    b = monthly_budget(scenario_web.clean_profile(c.p))
    ef = run_scenario(scenario_web.clean_profile(c.p), "safe_to_spend")["baseline"]["emergency_fund"]
    # the user's ₹45,000 goal is the target; 6 months of costs (6 x outflow) is a guideline, never a replacement
    assert ef["target"] == 45_000 and ef["target_basis"]["from"] == "goal" and ef["guide"] == 6 * round(b["outflow"])
    r = c.say("Am I prepared for an emergency?")
    assert f"your goal is ₹45,000 (6 months of costs would be {A.rs(ef['guide'])})" in r["reply"]
    assert "6 months would be ₹45,000" not in r["reply"]   # the old wording called the goal "6 months"
    # nothing told FinSight what is saved: not confirmed, never the bank balance, and the chat asks
    assert ef["current_source"] == "not_confirmed" and ef["current"] is None and "₹1,12,499" not in r["reply"]
    assert r["context"]["pending"]["field"] == "emergency_fund.amount"


def test_ef_savings_are_asked_once_and_then_used():
    c = audit_chat(goals=EF_45K)
    w = c.say("")["reply"]
    assert "How much do you have set aside for emergencies, across all your accounts?" in w and "₹1,12,499" not in w
    r = c.say("about 60k")
    assert r["updates"] == [{"field": "emergency_fund.amount", "value": 60_000, "label": "Emergency savings",
                             "source": "conversation", "status": "confirmed"}]
    ef = run_scenario(scenario_web.clean_profile(c.p), "safe_to_spend")["baseline"]["emergency_fund"]
    assert ef["current"] == 60_000 and ef["current_source"] == "user" and ef["target"] == 45_000
    assert "set aside for emergencies" not in c.say("How much did I spend in October?")["reply"]   # not asked again


def test_ef_nothing_saved_is_zero_not_the_bank_balance():
    c = audit_chat(goals=EF_45K)
    c.say("")
    assert c.say("nothing")["updates"][0]["value"] == 0
    ef = run_scenario(scenario_web.clean_profile(c.p), "safe_to_spend")["baseline"]["emergency_fund"]
    assert ef["current"] == 0 and ef["current_source"] == "user" and ef["remaining"] == 45_000


def test_ef_a_target_is_not_read_as_savings():
    assert F.extract("My emergency fund target is 45000") == []
    assert F.extract("I want an emergency fund of 45000") == []
    assert F.extract("I have 60000 in my emergency fund") == [{"field": "emergency_fund.amount", "value": 60_000, "label": "Emergency savings"}]


def test_ef_savings_given_at_upload_are_not_asked_again():
    c = audit_chat(goals=EF_45K, emergency_fund={"amount": 30_000, "source": "user"})
    assert "set aside for emergencies" not in c.say("")["reply"]
    assert run_scenario(scenario_web.clean_profile(c.p), "safe_to_spend")["baseline"]["emergency_fund"]["current"] == 30_000


# ---------- Hindi chat replies: the same answer, in the chosen language ----------
NUM = re.compile(r"−?₹\d+(?:,\d+)*(?:\.\d+)?|\b\d+(?:\.\d+)?%|\b\d+\.\d+\b")
EN_LEFT = re.compile(r"\b(Hi|You|Your|Thanks|Got it|Noted|What|How|Largest|Together|Period|Note|Not counted|Income|"
                     r"months? of|a month|left over|I can|I don't|I've)\b")
QUESTIONS = ["", "How much did I spend on food in October?", "What are my biggest expenses?", "What are my recurring payments?",
             "How much income did I get?", "Am I spending too much?", "Am I prepared for an emergency?",
             "What if my salary increases by ₹10,000?", "My rent is 18000", "Should I put my savings in a small cap mutual fund?"]


@pytest.mark.parametrize("q", QUESTIONS)
def test_hindi_reply_has_the_same_numbers_and_no_english(q):
    en, hi = audit_chat("en", goals=EF_45K).say(q), audit_chat("hi", goals=EF_45K).say(q)
    # the same change in both languages; only the label shown on the undo line is in the user's language (2026-12 follow-up)
    data = lambda r: [{k: v for k, v in u.items() if k != "label"} for u in r["updates"]]
    assert en["kind"] == hi["kind"] and data(en) == data(hi)
    assert all(re.search(r"[\u0900-\u097F]", u["label"]) for u in hi["updates"])
    assert sorted(NUM.findall(en["reply"])) == sorted(NUM.findall(hi["reply"])), (en["reply"], hi["reply"])
    assert re.search(r"[\u0900-\u097F]", hi["reply"]) and not EN_LEFT.search(hi["reply"]), hi["reply"]
    if hi["check"]:   # the Hindi wording goes through the same Guard rule check as the English
        assert hi["check"]["template_check"] == [] and en["check"]["template_check"] == []


@pytest.mark.parametrize("hindi, english", [
    ("अक्टूबर में खाने पर कितना खर्च किया?", "How much did I spend on food in October?"),
    ("october mein food pe kitna kharch kiya?", "How much did I spend on food in October?"),
    ("क्या मैं इमरजेंसी के लिए तैयार हूँ?", "Am I prepared for an emergency?"),
    ("mera kiraya 18000 hai", "My rent is 18000"),
    ("मेरा किराया 18 हज़ार है", "My rent is 18000"),
    ("kya mujhe small cap fund mein invest karna chahiye?", "Should I put my savings in a small cap mutual fund?"),
])
@pytest.mark.parametrize("lang", ["en", "hi"])
def test_hindi_and_hinglish_questions_get_the_english_answer(hindi, english, lang):
    a, b = audit_chat(lang, goals=EF_45K).say(hindi), audit_chat(lang, goals=EF_45K).say(english)
    assert a["kind"] == b["kind"] and a["updates"] == b["updates"] and a["reply"] == b["reply"]


def test_hindi_yes_confirms_and_product_questions_escalate_in_hindi():
    c = audit_chat("hi", meta={})
    assert "क्या ₹68,500 आपका महीने का हाथ में आने वाला वेतन है?" in c.say("")["reply"]
    r = c.say("हाँ")
    assert r["updates"][0]["field"] == "income.salary_monthly" and r["updates"][0]["source"] == "statement"
    r = audit_chat("hi").say("क्या मुझे स्मॉल कैप में निवेश करना चाहिए?")
    assert r["kind"] == "advice" and "SEBI-पंजीकृत निवेश सलाहकार" in r["reply"] and "सलाह या तुलना नहीं" in r["reply"]


# ---------- emergency savings: no default from the bank balance ----------
def test_ef_no_savings_given_is_not_confirmed_never_the_bank_balance():
    c = audit_chat(goals=EF_45K)
    p = scenario_web.clean_profile(c.p)
    assert p["emergency_fund"]["amount"] is None and p["balances"]["closing"] == 112_499.33
    r = run_scenario(p, "safe_to_spend")
    ef = r["baseline"]["emergency_fund"]
    assert (ef["current"], ef["current_source"], ef["cover_months"]) == (None, "not_confirmed", None)
    assert ef["remaining"] == 45_000   # counted from 0, not "reached" on a bank balance of ₹1,12,499
    assert any("Emergency savings are not confirmed" in n for n in r["notes"])
    # the goals table says which goal has no saved amount on record
    assert [(g["goal"], g["saved_on_record"]) for g in r["baseline"]["goals"]] == [("Emergency fund", False)]
    for lang, said in (("en", "Emergency fund: not confirmed yet."), ("hi", "इमरजेंसी फंड: अभी पुष्टि नहीं हुई")):
        t = template_answer(r, lang)
        assert said in t and "1,12,499" not in t


def test_ef_goal_plan_asks_for_the_saved_amount_instead_of_guessing():
    p = scenario_web.clean_profile(audit_chat(goals=EF_45K).p)
    assert run_scenario(p, "goal_plan", goal="Emergency fund", mode="required")["missing"] == ["saved"]
    p["emergency_fund"] = {"amount": 20_000}
    plan = run_scenario(p, "goal_plan", goal="Emergency fund", mode="required")["extra"]["goal_plan"]
    assert (plan["saved"], plan["saved_source"]) == (20_000, "user")


def test_ef_snapshot_records_not_confirmed_unless_the_user_typed_it():
    d = audit_draft()
    assert confirm(d)[0]["emergency_fund"] == {"amount": None, "source": "not_confirmed"}


# ---------- suggestion chips: shown in Hindi, the English question is what gets sent ----------
def test_every_suggestion_chip_has_hindi_and_english_is_kept_for_sending():
    every = [q for qs in A.SUGGEST.values() for q in qs]
    assert all(re.search(r"[\u0900-\u097F]", A.SUGGEST_HI[q]) for q in every)
    for lang in ("en", "hi"):
        r = audit_chat(lang).say("")
        assert r["suggestions"] and all(q in every for q in r["suggestions"])   # the question sent stays English
        assert r["suggestions_shown"] == (r["suggestions"] if lang == "en" else [A.SUGGEST_HI[q] for q in r["suggestions"]])
    r = audit_chat("hi").say("what's the weather?")   # a clarifying answer carries chips too
    assert r["kind"] == "clarify" and all(re.search(r"[\u0900-\u097F]", s) for s in r["suggestions_shown"])


# ---------- what-if notes in Hindi: every note has Hindi, with the same numbers ----------
import ast  # noqa: E402

from scenario import engine as E  # noqa: E402

DIGITS = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _written_notes(path):
    """Every note the code can write, from its source: literal ones as they are, f-strings with sample values."""
    out = []
    for n in ast.walk(ast.parse(Path(path).read_text())):
        if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "append" and getattr(n.func.value, "id", "") == "notes":
            arg = n.args[0]
            if isinstance(arg, ast.BinOp):   # "... from nothing: " + ", ".join(names) + "."
                arg = arg.left.left
                out.append(arg.value + "Car, Trip to Goa.")
            elif isinstance(arg, ast.JoinedStr):
                out.append("".join(v.value if isinstance(v, ast.Constant) else ("7" if i < 2 else "2.5")
                                   for i, v in enumerate(arg.values)))
            else:
                out.append(arg.value)
    return out


def test_every_engine_and_statement_note_has_hindi_with_the_same_numbers():
    root = Path(__file__).resolve().parents[1]
    notes = _written_notes(root / "02 Scenario Agent/scenario/engine.py") + _written_notes(root / "01 Intake Agent/intake/snapshot.py")
    assert len(notes) >= 22
    for n in notes:
        hi = E.note_hi(n)
        assert hi != n and re.search(r"[\u0900-\u097F]", hi), n
        assert DIGITS.findall(hi) == DIGITS.findall(n), (n, hi)   # numbers carried over exactly, in order
    assert "Car, Trip to Goa" in E.note_hi("Goals with no saved amount on record are counted as starting from nothing: Car, Trip to Goa.")
    assert E.note_hi("A note nobody has translated.") == "A note nobody has translated."   # never guessed


WHATIFS = [("monthly_change", {"changes": {"rent": 5000}, "for_months": 6}), ("monthly_change", {"changes": {"income": 10000}}),
           ("home_loan", {"amount": 2_000_000, "start_in_months": 0}), ("job_switch", {"hike_pct": 15, "city": "bengaluru"}),
           ("pause_sip_for_ef", {}), ("restart_sip", {"amount": 5000}), ("family_increase", {"amount": 3000}), ("safe_to_spend", {})]


@pytest.mark.parametrize("qtype,params", WHATIFS, ids=[q for q, _ in WHATIFS])
def test_whatif_notes_and_fixed_wording_keep_every_number_in_hindi(qtype, params):
    p = profile_85k()
    r = run_scenario(p, qtype, **params)
    assert len(r["notes_hi"]) == len(r["notes"])
    for en, hi in zip(r["notes"], r["notes_hi"]):
        assert re.search(r"[\u0900-\u097F]", hi) and DIGITS.findall(hi) == DIGITS.findall(en), (en, hi)
    en, hi = template_answer(r, "en"), template_answer(r, "hi")
    assert sorted(NUM.findall(en)) == sorted(NUM.findall(hi))   # same rupee figures and percentages in both
    if r["change"]["is_what_if"]:
        assert "_Notes: " in en and "_ध्यान दें: " in hi and all(n in hi for n in r["notes_hi"]) and all(n in en for n in r["notes"])
    else:
        assert "Notes:" not in en and "ध्यान दें" not in hi   # the explained month lists them under its assumptions
    for g in p["goals"]:   # goal names are the user's own data, shown as written
        hi = hi.replace(g["name"], "")
    assert not re.search(r"\b(The|change|lasts|months|modelled|counted|Notes)\b", hi), hi


def test_the_change_lasts_6_months_in_hindi_through_the_chat():
    r = audit_chat("hi").say("What if my rent increases by ₹5,000 for 6 months?")
    e = r["engine"]
    assert "The change lasts 6 months; after that the month is as it is today." in e["notes"]
    assert "यह बदलाव 6 महीने चलता है; उसके बाद महीना आज जैसा ही रहता है।" in e["notes_hi"] and e["notes_hi"][-1] != e["notes"][-1]
    assert "यह बदलाव 6 महीने चलता है" in r["reply"] and "The change lasts" not in r["reply"]
    en = audit_chat("en").say("What if my rent increases by ₹5,000 for 6 months?")
    assert en["engine"]["change"] == e["change"] and en["engine"]["scenario"] == e["scenario"]   # language changes no figure
    assert sorted(NUM.findall(en["reply"])) == sorted(NUM.findall(r["reply"]))
