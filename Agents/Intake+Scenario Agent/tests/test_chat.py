"""The chat assistant end to end through the API (action "chat"): a synthetic statement read by the Intake agent's
own PDF reader, then a conversation. Every expected figure is summed here independently from the statement's
lines. No API key: the rules route, the engine calculates, fixed wording is checked by the guard's rules.
Test letters follow the brief: A statement questions, B guidance, C panel updates, D context, E integrity,
F unsupported questions."""
import json
from datetime import date
from pathlib import Path

import pytest

from explainer.pipeline import explain_checked
from intake.pipeline import draft
from intake.snapshot import build
from scenario import assistant
from scenario import web as W

SAMPLES = Path(__file__).resolve().parents[1] / "01 Intake Agent" / "tests" / "data" / "sample_statements"
TODAY = date(2026, 12, 22)   # "last month" is November 2026


@pytest.fixture(autouse=True)
def no_ai(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(assistant, "date", type("D", (date,), {"today": classmethod(lambda c: TODAY)}))


def statement(name="07_subscription_heavy"):
    d = draft((SAMPLES / f"{name}.pdf").read_bytes(), use_claude=False)
    lines = [{k: l.get(k) for k in ("date", "description", "amount", "balance", "category", "basis", "one_off")} for l in d["lines"]]
    return build(d["header"], d["lines"]), lines


class Chat:
    """One browser tab: holds the snapshot, the panel's statuses and the conversation state, like the page."""
    def __init__(self, profile, lines=(), meta=None, explain=explain_checked):
        self.p, self.lines, self.meta, self.ctx = json.loads(json.dumps(profile)), list(lines), dict(meta or {}), {}
        self.explain = explain

    def say(self, message):
        status, r = W.handle(json.dumps({"action": "chat", "profile": self.p, "lines": self.lines, "meta": self.meta,
                                         "context": self.ctx, "message": message}).encode(), explain=self.explain)
        assert status == 200, r
        self.ctx = r["context"]
        for u in r["updates"]:   # what the page does with an update
            a, b = u["field"].split(".")
            self.p[a][b] = u["value"]
            self.meta[u["field"]] = {"status": u["status"]}
        if r["goal_update"]:
            self.p["goals"].append(r["goal_update"]["goal"])
        return r


def spend(lines, month, cats=None):
    return round(sum(-l["amount"] for l in lines if l["date"].startswith(month) and l["amount"] < 0
                     and l["category"] not in ("transfer", "sip", "investment", "refund") and (cats is None or l["category"] in cats)), 2)


def rs(n):
    return assistant.rs(n)


# ---------- A: questions about the statement ----------
def test_A_spending_last_month_matches_the_transactions():
    p, lines = statement()
    r = Chat(p, lines).say("How much did I spend last month?")
    total = spend(lines, "2026-11")
    assert r["kind"] == "ledger" and r["data"]["spending"]["total"] == total
    assert f"You spent {rs(total)} in total in November 2026" in r["reply"]


def test_A_food_is_groceries_delivery_and_eating_out():
    p, lines = statement()
    r = Chat(p, lines).say("How much did I spend on food last month?")
    food = spend(lines, "2026-11", ("groceries", "food_delivery", "dining"))
    assert r["data"]["spending"]["total"] == food and rs(food) in r["reply"]
    assert sum(r["data"]["spending"]["by_category"].values()) == pytest.approx(food)


def test_A_recurring_payments_repeat_monthly_at_a_steady_amount():
    p, lines = statement()
    r = Chat(p, lines).say("What are my recurring expenses?")
    rec = {x["payee"]: x["monthly"] for x in r["data"]["recurring"]["confirmed_by_repeats"]}
    assert rec["CARD/StreamFlix Subscription"] == 1499 and rec["BILLPAY/SkyNet Broadband"] > 0
    assert not any("ShopNest" in k for k in rec)   # many different shopping amounts: not a recurring payment


def test_A_total_income_is_salary_only():
    p, lines = statement()
    r = Chat(p, lines).say("What was my total income?")
    salary = sum(l["amount"] for l in lines if l["category"] == "salary")
    assert r["data"]["income"]["total"] == salary and f"Income, 1 Oct 2026 to 30 Nov 2026: {rs(salary)}" in r["reply"]


def test_A_biggest_category():
    p, lines = statement()
    r = Chat(p, lines).say("What is my biggest spending category?")
    by = {}
    for l in lines:
        if l["amount"] < 0 and l["category"] not in ("transfer", "sip", "investment"):
            by[l["category"]] = by.get(l["category"], 0) + -l["amount"]
    top = max(by, key=by.get)
    assert next(iter(r["data"]["spending"]["by_category"])) == top
    assert r["check"]["template_check"] == []                 # the guard's deterministic rules passed


def test_A_follow_up_keeps_the_period():
    p, lines = statement()
    c = Chat(p, lines)
    c.say("How much did I spend on food last month?")
    r = c.say("and shopping?")
    assert r["data"]["spending"]["total"] == spend(lines, "2026-11", ("shopping",)) and "November 2026" in r["reply"]


# ---------- B: guidance from the user's own snapshot ----------
def test_B_am_i_spending_too_much_uses_the_engines_budget():
    p, lines = statement()
    r = Chat(p, lines).say("Am I spending too much?")
    m = r["data"]["monthly"]
    income, spending = round(p["income"]["salary_monthly"]), round(p["spending"]["monthly_total"])
    assert (m["income"], m["spending"]) == (income, spending) and m["surplus"] == income - spending
    assert f"leaves **{rs(m['surplus'])} a month**" in r["reply"]
    assert "Groceries" in r["reply"] and "haven't confirmed" in r["reply"]   # where it goes; what is still unconfirmed


def test_B_emergency_fund_says_what_it_assumed():
    p, lines = statement()
    r = Chat(p, lines).say("Am I financially prepared for an emergency?")
    ef = r["data"]["emergency_fund"]
    # 2026-12 audit follow-up: no bank-balance default. The reply says savings are not known, how plans count them, and asks
    assert rs(ef["target"]) in r["reply"] and ef["current"] is None and ef["cover_months"] is None
    assert "You haven't told me how much you have set aside for emergencies" in r["reply"] and "count it from ₹0" in r["reply"]
    assert r["context"]["pending"] == {"type": "ask_field", "field": "emergency_fund.amount"}


def test_B_vacation_asks_for_the_cost_instead_of_guessing():
    p, lines = statement()
    c = Chat(p, lines)
    r = c.say("Can I afford a vacation this December?")
    assert r["kind"] == "goal" and "budget" in r["reply"] and r["engine"] is None


def test_B_product_questions_go_to_a_sebi_registered_adviser():
    p, lines = statement()
    r = Chat(p, lines).say("Which mutual fund should I buy for my SIP?")
    assert r["kind"] == "advice" and "SEBI-registered" in r["reply"]


# ---------- C: the "Numbers I'm using" panel fills in ----------
def test_C_statement_salary_is_asked_about_then_confirmed():
    p, lines = statement()
    c = Chat(p, lines)
    r = c.say("")
    assert "I've reviewed your financial information" in r["reply"] and "Is ₹78,000 your monthly take-home salary?" in r["reply"]
    r = c.say("Yes")
    # a "yes" confirms the statement's figure: its source stays the statement. (Before the 2026-12 audit this was
    # recorded as "conversation", which the chat later showed as "you told me ₹…": the provenance bug.)
    assert r["updates"] == [{"field": "income.salary_monthly", "value": 78000.0, "label": "Take-home salary",
                             "source": "statement", "status": "confirmed"}]
    r = c.say("My take-home is 80k")   # typed by the user: that one is theirs
    assert r["updates"][0]["source"] == "conversation" and r["updates"][0]["value"] == 80000


def test_C_sip_only_from_evidence():
    p, lines = statement()           # this statement has no SIP: the assistant asks, it does not assume one
    assert p["sip"] == {"status": "none", "monthly": 0}
    c = Chat(p, lines, meta={"income.salary_monthly": {"status": "confirmed"}})
    r = c.say("")
    assert "Are you currently investing through a SIP?" in r["reply"] and not r["updates"]
    r = c.say("Yes, ₹3,000 every month")
    assert {(u["field"], u["value"]) for u in r["updates"]} == {("sip.status", "active"), ("sip.monthly", 3000.0)}


def test_C_facts_said_in_passing_update_and_recalculate():
    p, lines = statement()
    r = Chat(p, lines).say("I pay 15k rent and my EMI is 5,000")
    assert [(u["field"], u["value"]) for u in r["updates"]] == [("fixed.rent_monthly", 15000.0), ("fixed.emi_monthly_total", 5000.0)]
    left = round(p["income"]["salary_monthly"] - p["spending"]["monthly_total"] - 20000)
    assert r["data"]["surplus_after"] == left and rs(left) in r["reply"]


def test_C_a_new_goal_is_added_only_after_yes():
    p, lines = statement()
    c = Chat(p, lines)
    c.say("I want to buy a car in two years.")
    c.say("Around ₹8 lakh.")
    r = c.say("I have ₹2 lakh.")
    assert r["goal_update"] is None and "Shall I add **Buy a car**" in r["reply"]
    r = c.say("yes")
    assert r["goal_update"] == {"action": "add", "goal": {"name": "Buy a car", "target_amount": 800000.0,
                                                          "target_date": "2028-12", "saved_amount": 200000.0}}


def test_C_an_existing_goal_is_recognised_not_duplicated():
    p, lines = statement()
    p["goals"].append({"name": "Down payment for a house", "target_amount": 1_500_000, "target_date": "2029-12", "saved_amount": 300_000})
    r = Chat(p, lines).say("How much should I save every month for my house down payment?")
    g = r["engine"]["extra"]["goal_plan"]
    assert (g["goal"], g["saved"], g["required_monthly"]) == ("Down payment for a house", 300000, 32433)   # 12,00,000 / 37 = 32,432.43, rounded up
    assert r["goal_update"] is None


# ---------- D: the conversation keeps its context ----------
def test_D_car_conversation_remembers_budget_savings_and_deadline():
    p, lines = statement()
    c = Chat(p, lines)
    assert "budget" in c.say("I want to buy a car in two years.")["reply"]
    assert "savings set aside" in c.say("Around ₹8 lakh.")["reply"]
    r = c.say("I have ₹2 lakh.")
    g = r["engine"]["extra"]["goal_plan"]
    # December 2026 .. December 2028 = 25 contributions; (8,00,000 − 2,00,000) / 25 = 24,000
    assert (g["target_amount"], g["saved"], g["deadline"], g["periods"], g["required_monthly"]) == (800000, 200000, "2028-12", 25, 24000)


def test_D_a_missing_what_if_input_is_asked_for_then_used():
    p, lines = statement()
    c = Chat(p, lines)
    r = c.say("Can I afford to send more money to my family?")
    assert r["context"]["pending"]["type"] == "slot" and "How much more" in r["reply"]
    r = c.say("5000")
    assert r["engine"]["change"]["difference"] == -5000


# ---------- E: data integrity ----------
LINES = [
    {"date": "2026-11-01", "description": "NEFT/SAL/Acme Ltd", "amount": 50000, "balance": None, "category": "salary", "basis": "rule"},
    {"date": "2026-11-02", "description": "IMPS/SELF TRANSFER to savings", "amount": -20000, "balance": None, "category": "transfer", "basis": "rule"},
    {"date": "2026-11-03", "description": "UPI/FreshKart Groceries", "amount": -3000, "balance": None, "category": "groceries", "basis": "rule"},
    {"date": "2026-11-04", "description": "REFUND/ShopNest", "amount": 1200, "balance": None, "category": "refund", "basis": "rule"},
    {"date": "2026-11-05", "description": "UPI/R Sharma", "amount": -2500, "balance": None, "category": "other", "basis": "guess"},
    {"date": "2026-11-06", "description": "IMPS/FROM SELF", "amount": 20000, "balance": None, "category": "transfer", "basis": "rule"},
    {"date": "2026-11-07", "description": "SIP/Some AMC", "amount": -3000, "balance": None, "category": "sip", "basis": "rule"},
    {"date": "2026-11-08", "description": "POS/GadgetHub laptop", "amount": -60000, "balance": None, "category": "shopping", "basis": "rule", "one_off": True},
]


def test_E_transfers_refunds_saving_and_one_offs_are_not_spending_or_income():
    p, _ = statement()
    c = Chat(p, LINES)
    r = c.say("How much did I spend last month?")
    s = r["data"]["spending"]
    assert s["total"] == 5500   # groceries 3,000 + unclassified 2,500; not the transfer, SIP or the one-off laptop
    assert s["not_counted"] == {"transfers": 20000, "saving": 3000, "one_off": 60000, "lines": 3}
    assert s["unclassified"] == {"count": 1, "total": 2500} and "no clear category" in r["reply"]
    r = c.say("What was my income last month?")
    assert r["data"]["income"]["total"] == 50000 and r["data"]["income"]["refunds"] == 1200
    assert r["data"]["income"]["transfers_in"] == 20000


def test_E_hypotheticals_never_update_the_numbers():
    p, lines = statement()
    for q in ("What if my salary increases by ₹10,000?", "What if I stop my SIP for six months?",
              "Suppose my rent goes up by 5000", "What if I pay ₹5,000 more towards my loan?"):
        r = Chat(p, lines).say(q)
        assert r["updates"] == [] and r["goal_update"] is None, q
    r = Chat(p, lines).say("What if my salary increases by ₹10,000?")
    assert r["engine"]["change"]["simulation"] is True and r["engine"]["change"]["difference"] == 10000


def test_E_the_server_keeps_no_state_between_users():
    p, lines = statement()
    a = Chat(p, lines)
    a.say("I want to buy a car in two years.")
    b = Chat(p, lines)            # another user, same moment: none of a's conversation
    r = b.say("Around ₹8 lakh.")
    assert r["kind"] != "goal" and not r["updates"]


def test_E_tampered_conversation_state_is_rejected_or_ignored():
    p, lines = statement()
    bad = {"pending": {"type": "slot", "qtype": "rm -rf", "params": {}, "need": ["amount"]}, "asked": ["x" * 99]}
    assert W.clean_context(bad) == {"asked": [], "last": None, "pending": None}
    status, out = W.handle(json.dumps({"action": "chat", "profile": p, "lines": lines, "message": "hi",
                                       "context": {"pending": {"type": "confirm_field", "field": "income.salary_monthly",
                                                               "value": -5}}}).encode())
    assert status == 400


# ---------- F: questions the data can't answer ----------
def test_F_a_month_with_no_data_is_said_to_be_unavailable():
    p, lines = statement()
    r = Chat(p, lines).say("How much did I spend in March?")
    assert "I don't have any transactions for March 2026" in r["reply"] and "1 Oct 2026 to 30 Nov 2026" in r["reply"]   # dates shown as 30 Nov 2026 (audit 2026-12)
    assert "₹" not in r["reply"].split("\n\n")[0] and "spending" not in r["data"]   # no figure for a month with no data


def test_F_no_transactions_in_the_tab():
    p, _ = statement()
    r = Chat(p).say("How much did I spend on food last month?")
    assert "I don't have your transactions" in r["reply"] and "Get your analysis" in r["reply"]


def test_F_unsupported_and_unclear_get_a_useful_follow_up():
    p, lines = statement()
    r = Chat(p, lines).say("Help me file my income tax return")
    assert r["kind"] == "clarify" and "outside what I can work out" in r["reply"] and r["suggestions"]
    r = Chat(p, lines).say("hmm")
    assert r["kind"] == "clarify" and len(r["suggestions"]) == 3


def test_F_no_numbers_yet_asks_for_them():
    r = Chat(W.clean_profile({"period": {"end": "2026-11"}, "goals": [{"name": "Car", "target_amount": 1, "target_date": "2028-01"}]})).say("Am I spending too much?")
    assert "take-home" in r["reply"] and r["context"]["pending"] == {"type": "ask_field", "field": "income.salary_monthly"}


# ---------- the AI, when configured, only rephrases ----------
def test_ai_rephrase_is_routed_by_the_rules_and_cannot_add_numbers(monkeypatch):
    p, lines = statement()
    seen = []
    monkeypatch.setattr(assistant.agent, "client", lambda timeout=30: object())
    monkeypatch.setattr(assistant.agent, "_call", lambda cl, messages, *a, **k: seen.append(messages) or "resp")
    monkeypatch.setattr(assistant.agent, "_text", lambda resp: "How much did I spend on groceries last month?")
    r = Chat(p, lines, explain=None).say("whr did my kirana money go lst mnth")   # the Explainer's own AI is tested elsewhere
    assert r["reader"] == "claude" and r["data"]["spending"]["total"] == spend(lines, "2026-11", ("groceries",))
    monkeypatch.setattr(assistant.agent, "_text", lambda resp: "How much did I spend on groceries? About 9999")
    r = Chat(p, lines, explain=None).say("whr did my kirana money go")
    assert r["reader"] == "rules" and r["kind"] == "clarify"   # a rephrase with a new number is thrown away


def test_no_goals_yet_the_chat_still_works_and_asks():
    p, lines = statement()
    p["goals"] = []
    c = Chat(p, lines, meta={f: {"status": "confirmed"} for f in ("income.salary_monthly", "sip.status", "balances.closing")})
    assert "What are you saving for?" in c.say("")["reply"]
    assert c.say("Am I spending too much?")["kind"] == "overview"
    # no goals is a valid state (e.g. the last goal was deleted): the month is still worked out, with nothing set aside for goals
    status, out = W.handle(json.dumps({"action": "run", "profile": p, "question": "x", "question_type": "safe_to_spend"}).encode())
    assert status == 200 and out["engine"]["extra"]["required_monthly_saving"] == 0 and out["engine"]["baseline"]["goals"] == []


def test_a_pending_question_does_not_swallow_a_different_fact():
    p, lines = statement()
    c = Chat(p, lines, meta={f: {"status": "confirmed"} for f in ("income.salary_monthly", "sip.status")})
    assert "bank account today" in c.say("")["reply"]
    r = c.say("I pay 15k rent")
    assert [(u["field"], u["value"]) for u in r["updates"]] == [("fixed.rent_monthly", 15000.0)]


def test_a_what_if_never_answers_a_pending_question():
    p, lines = statement()
    c = Chat(p, lines)
    assert "Is ₹78,000 your monthly take-home salary?" in c.say("")["reply"]
    r = c.say("What if my salary increases by ₹10,000?")
    assert r["updates"] == [] and r["engine"]["change"]["difference"] == 10000


def test_paying_more_on_a_loan_needs_a_loan():
    p, lines = statement()
    c = Chat(p, lines)
    r = c.say("What if I pay ₹5,000 more towards my loan?")
    assert r["engine"] is None and "current monthly EMI" in r["reply"]
    assert c.say("12000")["updates"][0] == {"field": "fixed.emi_monthly_total", "value": 12000.0, "label": "Loan EMIs",
                                             "source": "conversation", "status": "confirmed"}
    r = c.say("What if I pay ₹5,000 more towards my loan?")
    assert r["engine"]["change"]["difference"] == -5000 and r["updates"] == []
