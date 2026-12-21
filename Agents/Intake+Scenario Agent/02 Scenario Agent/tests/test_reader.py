"""The built-in reader that takes over when Claude is unavailable."""
import pytest

from scenario.reader import amounts, read

CASES = [
    ("What if I take a Rs 80 lakh home loan next year?", "home_loan", {"amount": 8_000_000, "start_in_months": 12}),
    ("home loan of 1.2 crore at 9% for 25 years starting now", "home_loan",
     {"amount": 12_000_000, "rate_pct": 9, "years": 25, "start_in_months": 0}),
    ("What if I switch jobs for a 30% hike but move to Bangalore?", "job_switch", {"hike_pct": 30, "city": "bangalore"}),
    ("I got an offer with 20 percent raise in Pune", "job_switch", {"hike_pct": 20, "city": "pune"}),
    ("Should I pause my SIP to build an emergency fund first?", "pause_sip_for_ef", {}),
    ("Can I restart my SIP at 8k and still save for the flat?", "restart_sip", {"amount": 8000}),
    ("Can I afford to send ₹5,000 more home every month?", "family_increase", {"amount": 5000}),
    ("my parents need 10k extra each month", "family_increase", {"amount": 10000}),
    ("How much can I safely spend this month and still reach my goals?", "safe_to_spend", {}),
    ("क्या मैं हर महीने परिवार को 5000 ज़्यादा भेज सकता हूँ?", "family_increase", {"amount": 5000}),
]


@pytest.mark.parametrize("q,qtype,params", CASES)
def test_reads_common_questions(q, qtype, params):
    out = read(q)
    assert out["question_type"] == qtype
    for k, v in params.items():
        assert out["params"][k] == v, (k, out)


def test_unknown_question():
    assert read("what's the weather like") == {"error": "not_understood"}


def test_amounts_skip_percent_and_years():
    assert amounts("30% hike, 20 years, 80 lakh and 5,000") == [8_000_000, 5000]
