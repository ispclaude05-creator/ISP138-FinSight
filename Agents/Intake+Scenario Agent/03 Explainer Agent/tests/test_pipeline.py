"""Explainer -> Compliance Guard loop with a fake client. No API key needed."""
import json
from types import SimpleNamespace as NS

from explainer.pipeline import explain_checked
from scenario.engine import run_scenario
from scenario.profile import load_profile

P = load_profile("S01")
E = run_scenario(P, "family_increase", amount=5000)
GOOD = f"Yes. You will still keep ₹{E['scenario']['monthly']['surplus']:,} each month."


class Fake:
    """Explainer drafts and guard verdicts come from two scripts; the system prompt tells them apart."""

    def __init__(self, drafts, verdicts=()):
        self.drafts, self.verdicts, self.calls = list(drafts), list(verdicts), []
        self.beta = NS(messages=NS(create=self.create))

    def create(self, **kw):
        self.calls.append(kw)
        if "Compliance Guard." in kw["system"].split("\n")[0]:
            return NS(stop_reason="end_turn", content=[NS(type="text", text=json.dumps(self.verdicts.pop(0)))])
        return NS(stop_reason="end_turn", content=[NS(type="text", text=self.drafts.pop(0))])


APPROVE = {"verdict": "approve", "reasons": []}


def test_approved_draft_is_the_answer():
    out = explain_checked(P, "Can I send 5000 more home?", E, Fake([GOOD], [APPROVE]))
    assert out["answer"] == GOOD and out["guard"]["verdict"] == "approve" and out["guard"]["drafts"] == 1
    assert not out["fallback"] and not out["regenerated"]


def test_rejected_by_rules_gets_one_rewrite_with_reasons():
    f = Fake(["Yes, and buy an index fund with the rest.", GOOD], [APPROVE])
    out = explain_checked(P, "Can I send 5000 more home?", E, f)
    assert out["answer"] == GOOD and out["regenerated"] and out["guard"]["drafts"] == 2
    assert "Compliance Guard rejected" in f.calls[-2]["messages"][-1]["content"]   # writer told why


def test_two_rejections_fall_back_to_template():
    bad = "You will have ₹9,99,999 left."
    out = explain_checked(P, "Can I send 5000 more home?", E, Fake([bad, bad]))
    assert out["fallback"] == "guard_rejected" and "9,99,999" not in out["answer"] and "₹" in out["answer"]


def test_product_question_escalates_without_drafting():
    f = Fake([])
    out = explain_checked(P, "Which mutual fund should I buy with my savings?", E, f)
    assert out["guard"]["verdict"] == "escalate" and "SEBI-registered" in out["answer"] and not f.calls


def test_model_escalation_and_unavailable():
    out = explain_checked(P, "Can I send 5000 more home?", E, Fake([GOOD], [{"verdict": "escalate", "reasons": ["needs adviser"]}]))
    assert out["fallback"] == "escalated" and "SEBI-registered" in out["answer"]
    out = explain_checked(P, "Can I send 5000 more home?", E, Fake([GOOD], [{"bad": "json"}]))   # guard broke: fail closed
    # changed (audit 2026-12, bug 8): a guard that errors is reported as an error, not as a rejection of the draft
    assert out["fallback"] == "guard_error" and out["answer"] != GOOD
    assert out["status"] == {"explainer": "drafted", "guard": "error"} and out["source"] == "engine_template"
    assert out["diagnostics"] == {"guard_error": "KeyError"}


def test_no_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    out = explain_checked(P, "Can I send 5000 more home?", E)
    assert out["fallback"].startswith("claude_unavailable") and "₹" in out["answer"]
    assert out["guard"]["verdict"] == "skipped"


def test_hindi():
    hi = f"हाँ। हर महीने ₹{E['scenario']['monthly']['surplus']:,} बचेंगे।"
    out = explain_checked({**P, "language": "hi"}, "क्या मैं घर 5000 और भेज सकता हूँ?", E, Fake([GOOD, hi], [APPROVE]))
    assert out["answer"] == hi and out["regenerated"]   # English draft rejected by the language rule
