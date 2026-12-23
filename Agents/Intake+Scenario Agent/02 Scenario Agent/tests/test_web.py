"""API input checks and both actions, with no API key (Claude steps degrade, maths still runs)."""
import json

from scenario.profile import load_profile
from scenario.web import MAX_BODY, handle


def call(body):
    return handle(json.dumps(body).encode())


def test_rejects_bad_input():
    p = load_profile("S01")
    assert call({"action": "run", "profile": p, "question": ""})[0] == 400
    bad = json.loads(json.dumps(p)); bad["income"]["salary_monthly"] = -5
    assert call({"action": "run", "profile": bad, "question": "x", "question_type": "safe_to_spend"})[0] == 400
    bad = json.loads(json.dumps(p)); bad["goals"][0]["target_date"] = "soon"
    assert call({"action": "run", "profile": bad, "question": "x", "question_type": "safe_to_spend"})[0] == 400
    assert call({"action": "run", "profile": p, "question": "x", "question_type": "rm -rf"})[0] == 400
    assert handle(b"{" * (MAX_BODY + 1))[0] == 413   # the limit rose from 64 KB for the chat's transactions
    assert handle(b"not json")[0] == 400


def test_run_without_key_still_answers_from_engine(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    status, out = call({"action": "run", "profile": load_profile("S02"), "question": "80 lakh loan?",
                        "question_type": "home_loan", "params": {"amount": "8000000", "years": ""}})
    assert status == 200 and out["engine"]["extra"]["new_emi"] == 69426
    assert out["fallback"].startswith("claude_unavailable") and "₹" in out["answer"]


def test_understand_without_key_uses_built_in_reader(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    status, out = call({"action": "understand", "profile": load_profile("S01"), "question": "What if I take a 80 lakh home loan next year?"})
    assert status == 200 and out["reader"] == "rules" and out["question_type"] == "home_loan"
    assert out["params"]["amount"] == 8_000_000 and out["params"]["start_in_months"] == 12
    status, out = call({"action": "understand", "profile": load_profile("S01"), "question": "tell me a joke"})
    assert status == 200 and out["error"] == "not_understood"


def test_access_code(monkeypatch):
    monkeypatch.setenv("ACCESS_CODE", "secret")
    assert call({"action": "run", "profile": load_profile("S01"), "question": "x"})[0] == 401


def test_hindi_question_goes_through_sarvam(monkeypatch):
    from scenario import sarvam
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(sarvam, "to_english", lambda q: "Can I send 5000 more to my family every month?")
    p = load_profile("S01"); p["language"] = "hi"
    status, out = call({"action": "understand", "profile": p, "question": "क्या मैं हर महीने परिवार को 5000 और भेज सकता हूँ?"})
    assert status == 200 and out["question_type"] == "family_increase"


def test_sarvam_without_key_keeps_question(monkeypatch):
    from scenario import sarvam
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    assert sarvam.to_english("नमस्ते") == "नमस्ते"
