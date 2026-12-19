"""Claude loop with a fake client: tool call -> engine -> answer checks. No API key needed."""
from types import SimpleNamespace as NS

from scenario.agent import answer
from scenario.profile import load_profile


class FakeClient:
    """Replays scripted responses; the text callback sees the engine result so it can quote real numbers."""

    def __init__(self, tool_input, texts):
        self.tool_input, self.texts, self.calls = tool_input, list(texts), []
        self.beta = NS(messages=NS(create=self.create))

    def create(self, **kw):
        self.calls.append(kw)
        if len(self.calls) == 1:
            return NS(stop_reason="tool_use", content=[NS(type="tool_use", id="t1", input=self.tool_input)])
        return NS(stop_reason="end_turn", content=[NS(type="text", text=self.texts.pop(0)(kw["messages"]))])


def _engine(messages):
    import json
    return json.loads(messages[0]["content"].split("Engine result:\n", 1)[1])


TOOL = {"question_type": "family_increase", "amount": 5000, "hike_pct": None, "city": None,
        "rate_pct": None, "years": None, "start_in_months": None}


def test_good_answer_passes():
    good = lambda m: f"Yes. Surplus after: ₹{_engine(m)['scenario']['monthly']['surplus']:,}"
    out = answer(load_profile("S01"), client=FakeClient(TOOL, [good]))
    assert out["question_type"] == "family_increase" and not out["regenerated"] and not out["fallback"]
    assert out["engine"]["params"] == {"amount": 5000}


def test_made_up_number_regenerates_then_falls_back():
    bad = lambda m: "Yes, you will have ₹9,99,999 left."
    out = answer(load_profile("S01"), client=FakeClient(TOOL, [bad, bad]))
    assert out["regenerated"] and out["fallback"] == "number_or_language_check"
    assert "9,99,999" not in out["answer"]


def test_wrong_language_regenerates():
    eng = lambda m: f"Yes. Surplus: ₹{_engine(m)['scenario']['monthly']['surplus']:,}"
    hindi = lambda m: f"हाँ। बचत: ₹{_engine(m)['scenario']['monthly']['surplus']:,}"
    p = load_profile("S09")  # Hindi case
    out = answer(p, client=FakeClient(TOOL, [eng, hindi]))
    assert out["regenerated"] and not out["fallback"] and out["answer"].startswith("हाँ")
