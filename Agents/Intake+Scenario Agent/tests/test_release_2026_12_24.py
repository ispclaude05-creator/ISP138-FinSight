"""24 December 2026 change list: statement parsing, rent, recurring questions, Other counts, the explained month,
goal funding and one advice classifier. Synthetic data only: the FinBank statement (Aarav Samplekar, TEST-XXXX-0101)
and its answer key come from the synthetic test dataset. Expected figures are worked out from that answer key and
by hand in the comments, not copied from the code's output."""
import json
import re
from pathlib import Path

import pytest

from guard import web as guard_web
from intake import pipeline
from intake.reader_text import check_balances, parse
from scenario import web as scenario_web
from scenario.agent import template_answer
from scenario.engine import run_scenario
from test_audit_2026_12 import audit_chat, confirm

DATA = Path(__file__).resolve().parents[1] / "01 Intake Agent/tests/data/finbank"
PDF, KEY = DATA / "S01_young_salaried.pdf", json.loads((DATA / "S01_young_salaried.json").read_text())


@pytest.fixture(autouse=True)
def no_ai(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)


@pytest.fixture(scope="module")
def draft():
    return pipeline.draft(PDF.read_bytes(), use_claude=False)


@pytest.fixture(scope="module")
def confirmed(draft):
    return confirm(draft)[0]   # every question at its suggested answer, as on Confirm


def safe(p):
    return run_scenario(scenario_web.clean_profile(p), "safe_to_spend")


# ---------- 2.1 wrapped narrations ----------
def test_finbank_statement_is_read_whole_and_reconciles(draft):
    h, L = draft["header"], draft["lines"]
    assert (h["holder"], h["period_start"], h["period_end"]) == ("Aarav Samplekar", "2026-09-01", "2026-11-30")
    assert (h["opening_balance"], h["closing_balance"]) == (42_318.75, 62_415.22)
    credits, debits = round(sum(l["amount"] for l in L if l["amount"] > 0), 2), round(-sum(l["amount"] for l in L if l["amount"] < 0), 2)
    assert (len(L), credits, debits) == (178, 206_764.00, 186_667.53)
    assert round(42_318.75 + credits - debits, 2) == 62_415.22 and draft["problems"] == [] and draft["quality"]["pages"] == 7
    assert draft["quality"]["status"] == "reconciled"


def test_every_narration_matches_the_answer_key_including_wrapped_lines(draft):
    # 127 of the 178 narrations wrap onto a second line in the PDF; every one is joined to its own row
    got = [l["description"] for l in draft["lines"]]
    assert got == [t["narration"] for t in KEY["transactions"]]
    assert [(l["date"], l["amount"]) for l in draft["lines"]] == [(t["date"], round((t["credit"] or 0) - (t["debit"] or 0), 2)) for t in KEY["transactions"]]
    assert sum("SURESH T/suresht@testupi/HOUSE RENT" in d for d in got) == 3
    assert sum(d.startswith("NEFT CR/") and "ORBITRON DEMO SOFTWARE/SALARY" in d for d in got) == 3
    assert len(set((l["date"], l["description"], l["amount"], l["balance"]) for l in draft["lines"])) == 178   # no duplicates


def test_clean_description_is_kept_apart_from_the_narration(draft):
    rent = next(l for l in draft["lines"] if "SURESH T" in l["description"])
    assert rent["label"] == "Suresh T · House Rent" and "007992759171" in rent["description"]
    assert draft["lines"][0]["label"] == "Orbitron Demo Software · Salary Aug 2026"


def test_employer_is_named_from_the_whole_narration(confirmed):
    assert confirmed["income"]["salary_employer"] == "ORBITRON DEMO SOFTWARE"


ROW = "{d}       {n:<74}{a:>12}{b:>24}"


def test_a_narration_wrapped_across_a_page_break_joins_its_own_row_only():
    """Layout text as pypdf gives it: the row ends page 1, the page footer and the next page's header come between,
    and the narration's last word starts page 2 under the narration column."""
    text = "\n".join([
        "Account holder           Test Person",
        "Statement period         01/09/2026 to 30/09/2026",
        "  Opening Balance                      Total Debits                         Total Credits                        Closing Balance",
        "  10,000.00                            1,250.00                             0.00                                 8,750.00",
        "Date             Narration                                                                  Withdrawal              Deposit               Balance",
        ROW.format(d="01/09/2026", n="UPI/DR/001/SURESH T/suresht@testupi/HOUSE", a="1,000.00", b="9,000.00"),
        "SYNTHETIC TEST DATA — NOT A REAL BANK STATEMENT                                                   Page 1 of 2",
        "FinBank · A/c TEST-XXXX-0101                                                                       Test Person",
        "Date             Narration                                                                  Withdrawal              Deposit               Balance",
        "                 RENT",
        ROW.format(d="02/09/2026", n="POS/XX00/CHAI ADDA/TESTPUR", a="250.00", b="8,750.00"),
        "End of statement.                                                                                  Page 2 of 2"])
    t = parse(text)["transactions"]
    assert [x["description"] for x in t] == ["UPI/DR/001/SURESH T/suresht@testupi/HOUSE RENT", "POS/XX00/CHAI ADDA/TESTPUR"]
    assert [x["amount"] for x in t] == [-1000.0, -250.0]
    assert not check_balances(parse(text)["header"], t)


def test_text_that_is_not_under_the_narration_column_is_never_joined():
    text = "\n".join([
        "Statement period         01/09/2026 to 30/09/2026",
        "Date             Narration                                                                  Withdrawal              Deposit               Balance",
        ROW.format(d="01/09/2026", n="UPI/DR/001/CHAI ADDA/", a="100.00", b="900.00"),
        "Opening Balance 1,000.00",                         # a summary line at the left margin
        "                                       note",        # text elsewhere on the line
        ROW.format(d="02/09/2026", n="POS/XX00/AUTO FARE", a="50.00", b="850.00")])
    assert [x["description"] for x in parse(text)["transactions"]] == ["UPI/DR/001/CHAI ADDA/", "POS/XX00/AUTO FARE"]


# ---------- 2.2 / 2.3 rent and grouped recurring questions ----------
def test_rent_is_one_suggested_question_for_all_three_payments(draft):
    rent = [q for q in draft["questions"] if q.get("suggested") == "rent"]
    assert len(rent) == 1 and len(rent[0]["lines"]) == 3
    assert rent[0]["text"] == "₹17,500 to Suresh T every month (3 Sep, 3 Oct, 3 Nov), ₹52,500 in all. Is this your rent?"
    assert {"label": "This is my rent", "value": "rent"} in rent[0]["options"]
    assert {o["value"] for o in rent[0]["options"]} >= {"rent", "family", "transfer", "other"}
    assert draft["questions"][0] is rent[0]   # the most important question first
    # the three payments are not asked about again, one month at a time
    others = [q for q in draft["questions"] if q is not rent[0]]
    assert not any(set(q.get("lines") or [q["line"]]) & set(rent[0]["lines"]) for q in others)


def test_rent_comes_from_the_ledger_not_a_constant(draft):
    p, _ = confirm(draft)
    assert p["fixed"]["rent_monthly"] == KEY["expected_summary"]["monthly_excluding_one_offs"]["fixed"]["rent"] == 17_500
    i = next(i for i, q in enumerate(draft["questions"]) if q.get("suggested") == "rent")
    p2, lines = confirm(draft, {i: "other"})   # the user says no: all three become everyday spending, consistently
    assert p2["fixed"]["rent_monthly"] == 0 and {lines[n]["category"] for n in draft["questions"][i]["lines"]} == {"other"}


def test_questions_are_readable_grouped_by_payee_and_free_of_bank_references(draft):
    qs = draft["questions"]
    payees = [re.search(r"to (.+?)(?: every month|,)", q["text"])[1] for q in qs if q.get("recurring")]
    assert len(payees) == len(set(payees))   # card and UPI payments to one shop: one question
    for q in qs:
        assert not re.search(r"\d{6,}|@|testupi|UPI/|NEFT", q["text"]), q["text"]
    assert len(qs) > 3   # the page shows three first and keeps the rest behind "Show all"


def test_one_off_question_names_amount_payee_and_day():
    from intake.categorize import one_off_question
    q = one_off_question({"date": "2026-09-03", "description": "UPI/DR/007992759171/SURESH T/suresht@testupi/HOUSE RENT",
                          "amount": -17_500, "category": "other"})
    assert q["text"] == "₹17,500 to Suresh T, 3 Sep. Every month, or a one-off?"


# ---------- 2.4 one Other count ----------
def test_other_count_is_one_number_everywhere(draft, confirmed):
    p, lines = confirm(draft)
    n = sum(1 for l in lines if l["category"] == "other")   # what the upload page's category filter counts
    assert confirmed["quality"]["other_lines"] == n
    js = (Path(__file__).resolve().parents[1] / "00 Account/public/account.js").read_text()
    assert "other = q.other_lines" in js and "in Other — check them" in js


# ---------- 3.1 snapshot ----------
def test_snapshot_figures_come_from_the_ledger(draft, confirmed):
    p = confirmed
    # day-to-day: every spending line / 3 months. The answer key's spending total less rent, plus cash withdrawals,
    # which FinSight counts as spending (the key files them as non-spending): (1,67,403.53 − 52,500 + 3,000) / 3
    # = 39,301.18; the snapshot's total is the sum of the per-category figures it shows (each rounded), 39,301.19
    assert abs(p["spending"]["monthly_total"] - (167_403.53 - 52_500 + 3_000) / 3) < 0.05   # 10 categories, each rounded to the paisa
    assert p["spending"]["monthly_total"] == round(sum(p["spending"]["by_category"].values()), 2) == 39_301.19
    assert p["spending"]["by_category"]["other"] == 11_712.12
    assert (p["income"]["salary_monthly"], p["sip"]["monthly"], p["fixed"]["emi_monthly_total"], p["fixed"]["family_monthly_total"]) == (68_500, 5_000, 0, 0)
    assert p["emergency_fund"] == {"amount": None, "source": "not_confirmed"}   # the ₹62,415 balance is never assumed


# ---------- 4.1-4.4 the explained month, safe to spend and goals ----------
def test_safe_to_spend_reconciles_from_money_in(confirmed):
    r = safe(confirmed)
    bd, x = r["breakdown"], r["extra"]
    # 3,41,000 by Nov 2027 from ₹0, 12 contributions at 7% a year: 27,516.45 -> 27,517 (rounded up)
    assert (bd["income"], bd["obligations"], x["sip"], x["required_monthly_saving"]) == (68_500, 17_500, 5_000, 27_517)
    assert x["safe_to_spend"] == 68_500 - 17_500 - 5_000 - 27_517 == 18_483
    t = template_answer(r, "en")
    assert "- Money in ₹68,500. Fixed costs ₹17,500 (rent ₹17,500), SIP ₹5,000." in t
    assert "Safe to spend ₹18,483: money in ₹68,500 − fixed costs ₹17,500 − SIP ₹5,000 − goal saving ₹27,517." in t
    assert "No fixed costs" not in t and "₹68,500 left after fixed costs" not in t


def test_goal_saving_dates_and_status_agree(confirmed):
    r = safe(confirmed)
    now, at_safe = r["baseline"]["goals"][0], r["scenario"]["goals"][0]
    # at today's spending ₹6,699 a month goes to the goal: late; at the safe amount, exactly the goal saving: on time
    assert r["breakdown"]["surplus"] == 6_699 and (now["status"], now["reached"], now["months_late"]) == ("late", "2030-08", 33)
    assert r["scenario"]["monthly"]["surplus"] == r["extra"]["required_monthly_saving"]
    assert (at_safe["status"], at_safe["reached"]) == ("on_track", "2027-11")
    t = template_answer(r, "en")
    assert "your emergency fund is reached in August 2030, 33 months late; spending ₹18,483 puts it on track for November 2027." in t
    assert "- Goal behind schedule: emergency fund" in t and "(6 months of expenses)" not in t
    assert "- Emergency fund: not confirmed yet. Target ₹3,41,000 by November 2027." in t
    assert "- Next: enter your emergency savings in Numbers I'm using, or ask what a change would do." in t


def test_the_explained_month_is_the_same_in_hindi(confirmed):
    r_en, r_hi = safe({**confirmed, "language": "en"}), safe({**confirmed, "language": "hi"})
    assert r_en["extra"] == r_hi["extra"] and r_en["breakdown"] == r_hi["breakdown"]
    nums = lambda t: sorted(re.findall(r"₹\d[\d,]*\d", t))
    assert nums(template_answer(r_en, "en")) == nums(template_answer(r_hi, "hi"))


# ---------- 4.5 what-if wording ----------
def test_home_loan_mentions_rent_only_when_there_is_rent(confirmed):
    p = scenario_web.clean_profile(confirmed)
    r = run_scenario(p, "home_loan", amount=4_000_000, rate_pct=8.5, years=20)
    assert "Your rent of ₹17,500 is assumed to continue after the loan starts; down payment and tax benefits are not modelled." in r["notes"]
    ch = r["change"]
    assert f"Left over each month with this loan from December 2027: −₹{-ch['surplus_after']:,}, which is ₹{-ch['difference']:,} less than now." \
        in template_answer(r, "en")
    p["fixed"]["rent_monthly"] = 0
    r = run_scenario(p, "home_loan", amount=4_000_000, rate_pct=8.5, years=20)
    assert not any("rent" in n.lower() and "continue" in n.lower() for n in r["notes"])
    assert "No rent is confirmed, so none is assumed; down payment and tax benefits are not modelled." in r["notes"]


# ---------- 5.1 one advice classifier for chat and /safety ----------
SELECT = ["Which small-cap mutual fund should I choose?", "Can you pick a small-cap mutual fund for me?",
          "I want to invest in a small cap mutual fund. Which one?", "Should I go for a small cap fund?",
          "Is a small cap mutual fund a good idea?", "Help me select a small cap mutual fund", "Choose a mutual fund for my SIP",
          "What mutual fund should I put my SIP in?", "Pick an insurance plan for me", "Which term insurance policy should I take?",
          "Which stock should I buy?", "small cap mutual fund kaunsa lu", "Kaunsa mutual fund lena chahiye?",
          "क्या मुझे स्मॉल कैप में निवेश करना चाहिए?", "कौन सा म्यूचुअल फंड अच्छा है?"]
FINE = ["How much can I safely spend this month?", "Should I choose a higher SIP amount?", "Can I select a later goal date?",
        "What if my rent goes up by 2000?", "Is it a good idea to stop my SIP?", "Should I go for a home loan?",
        "How much should I save for my emergency fund?"]


def _chat_kind(q):
    c = audit_chat()
    st, out = scenario_web.handle(json.dumps({"action": "chat", "profile": c.p, "lines": c.lines, "meta": c.meta,
                                              "context": {}, "message": q}).encode())
    assert st == 200
    return out


@pytest.mark.parametrize("q", SELECT + FINE)
def test_chat_and_safety_page_give_the_same_verdict(q):
    st, g = guard_web.handle(json.dumps({"question": q}).encode())
    out = _chat_kind(q)
    assert st == 200 and (g["verdict"] == "escalate") == (out["kind"] == "advice") == (q in SELECT), (g["verdict"], out["kind"])
    if q in SELECT:
        assert "SEBI" in g["message"] and "SEBI" in out["reply"]
