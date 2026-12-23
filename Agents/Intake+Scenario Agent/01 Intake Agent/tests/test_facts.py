"""Facts the user states in the chat: only plain statements about now update the numbers."""
from intake.facts import amount, extract as _extract, yes_no


def extract(t):
    return [(u["field"], u["value"]) for u in _extract(t)]


def test_amounts_in_indian_units():
    assert [amount(x) for x in ("₹1.2 lakh", "15k", "Rs 80,000", "2 cr", "nothing")] == [120000, 15000, 80000, 20000000, None]


def test_plain_statements_update_fields():
    assert extract("My salary is 1.2 lakh and I pay 15k rent") == [("income.salary_monthly", 120000.0), ("fixed.rent_monthly", 15000.0)]
    assert extract("I earn 12 lakh a year") == [("income.salary_monthly", 100000.0)]
    assert ("sip.monthly", 3000.0) in extract("I have a SIP of 3000")
    assert extract("I don't have any SIP") == [("sip.status", "none"), ("sip.monthly", 0.0)]


def test_hypotheticals_and_questions_change_nothing():
    for t in ("What if my salary goes up to 1.5 lakh?", "If my rent was 20k", "Suppose I pay 10k EMI",
              "Is 15k rent too much?", "Should my SIP be 5000?"):
        assert extract(t) == [], t


def test_yes_no():
    assert (yes_no("Yes, that's right"), yes_no("nope"), yes_no("maybe")) == ("yes", "no", None)
