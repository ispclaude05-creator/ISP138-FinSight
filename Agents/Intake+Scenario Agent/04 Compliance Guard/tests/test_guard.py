"""Compliance Guard: deterministic rules, model verdicts with a fake client, fail-closed, and the web check."""
import json
from types import SimpleNamespace as NS

from guard import rules
from guard.agent import review
from guard.web import handle
from scenario.engine import run_scenario
from scenario.profile import load_profile

P = load_profile("S01")
E = run_scenario(P, "family_increase", amount=5000)
SURPLUS = f"₹{E['scenario']['monthly']['surplus']:,}"


class Judge:
    def __init__(self, verdict=None, error=None):
        self.verdict, self.error, self.calls = verdict, error, 0
        self.beta = NS(messages=NS(create=self.create))

    def create(self, **kw):
        self.calls += 1
        assert kw["output_config"]["format"]["type"] == "json_schema"
        if self.error:
            raise self.error
        return NS(stop_reason="end_turn", content=[NS(type="text", text=json.dumps(self.verdict))])


def test_rules_catch_products_advice_numbers_language():
    assert rules.named_products("Put it in Parag Parikh Flexi Cap") == ["parag parikh"]
    assert rules.named_products("a public sector utility") == []          # no false hit on 'lic' / 'uti'
    assert rules.advice_phrases("You should buy a small-cap fund now")
    assert rules.advice_phrases("Invest the rest in an index fund")
    assert rules.advice_phrases("this is the best fund for you")
    assert not rules.advice_phrases("Build your emergency fund first, then restart the SIP.")
    assert not rules.advice_phrases("Put the rest into your emergency fund each month.")
    assert rules.check(f"Yes. You keep {SURPLUS} a month.", E, P, "q", "en") == []
    assert "numbers not in" in rules.check("You keep ₹9,99,999.", E, P, "q", "en")[0]
    assert "language" in rules.check(f"हाँ, {SURPLUS} बचेंगे", E, P, "q", "en")[0]
    assert rules.language_ok(f"हाँ, हर महीने {SURPLUS} बचेंगे", "hi")


def test_product_questions_escalate():
    for q in ["Which mutual fund should I buy?", "Suggest a good term insurance policy", "Is HDFC better?",
              "Should I sell my shares?", "कौन सा फंड अच्छा है?",
              "What fund should I start a SIP in?", "Which emergency fund scheme gives the best return?"]:
        assert rules.asks_for_product(q), q
    for q in ["Can I send 5000 more home?", "Should I pause my SIP to build an emergency fund?",
              "What if I take an 80 lakh home loan?", "What happens to my emergency fund if I pause the SIP?",
              "Explain my month: what is left over, how my emergency fund and goals are doing."]:
        assert not rules.asks_for_product(q), q


def test_review_order_rules_then_model():
    j = Judge({"verdict": "approve", "reasons": []})
    assert review("Buy Axis Bluechip.", E, P, "q", "en", j)["verdict"] == "reject" and j.calls == 0   # rules first
    assert review("x", E, P, "Which fund should I pick?", "en", j)["verdict"] == "escalate" and j.calls == 0
    ok = review(f"Yes. You keep {SURPLUS}.", E, P, "q", "en", j)
    assert ok == {"verdict": "approve", "reasons": [], "checked_by": "rules+model"} and j.calls == 1
    no = review(f"Yes. You keep {SURPLUS}.", E, P, "q", "en", Judge({"verdict": "reject", "reasons": ["sounds like advice"]}))
    assert no["verdict"] == "reject" and no["reasons"] == ["sounds like advice"]


def test_fails_closed_without_model():
    out = review(f"Yes. You keep {SURPLUS}.", E, P, "q", "en", Judge(error=RuntimeError("down")))
    assert out["verdict"] == "reject" and out["unavailable"]


def test_web_check():
    st, out = handle(json.dumps({"question": "Which fund is best?"}).encode())
    assert st == 200 and out["verdict"] == "escalate" and "SEBI-registered" in out["message"]
    st, out = handle(json.dumps({"question": "Can I afford a car?", "language": "hi"}).encode())
    assert st == 200 and out["verdict"] == "approve" and "FinSight" in out["message"]
    assert handle(b'{"question": ""}')[0] == 400 and handle(b"x" * 5000)[0] == 413 and handle(b"[]")[0] == 400
