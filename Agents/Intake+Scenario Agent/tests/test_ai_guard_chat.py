"""Chat -> rules -> engine -> Explainer -> Compliance Guard, end to end through the chat API, and the Sarvam path.

LOCAL tests with a stand-in Claude (Fake) and a stand-in Sarvam: they prove the wiring and every deterministic Guard
rule. They are not evidence that the real Claude or Sarvam work in production; that needs the live checks in
docs/09-testing-and-validation/production-bug-audit-2026-12.md. Synthetic data only."""
import json
import re
from types import SimpleNamespace as NS

import pytest

from explainer.pipeline import explain_checked
from scenario import sarvam
from test_audit_2026_12 import NUM, audit_chat

APPROVE = {"verdict": "approve", "reasons": []}
WHATIF = "What if my rent increases by ₹5,000 for 6 months?"


class Fake:
    """The Explainer's drafts and the Guard model's verdicts, in order; the system prompt tells the two apart."""

    def __init__(self, drafts=(), verdicts=()):
        self.drafts, self.verdicts, self.calls = list(drafts), list(verdicts), []
        self.beta = NS(messages=NS(create=self.create))

    def create(self, **kw):
        self.calls.append(kw)
        guard = "Compliance Guard." in kw["system"].split("\n")[0]
        text = json.dumps(self.verdicts.pop(0)) if guard else self.drafts.pop(0)
        return NS(stop_reason="end_turn", content=[NS(type="text", text=text)])


def chat(lang, fake):
    c = audit_chat(lang)
    c.explain = lambda p, q, e, template=None: explain_checked(p, q, e, client=fake, template=template)
    return c


def inr(n):   # Indian grouping, as the engine wording uses
    s = str(abs(round(n)))
    head, tail = s[:-3], s[-3:]
    head = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", head)
    return ("−" if n < 0 else "") + "₹" + (head + "," if head else "") + tail


def engine_for(lang, q=WHATIF):
    return audit_chat(lang).say(q)["engine"]


# ---------- the whole sequence, approved ----------
@pytest.mark.parametrize("lang", ["en", "hi"])
def test_routed_calculated_drafted_and_approved_is_an_ai_explanation(lang):
    e = engine_for(lang)
    after, diff = e["change"]["surplus_after"], e["change"]["difference"]
    draft = (f"With this change you keep {inr(after)} a month, {inr(diff)} less than now, for 6 months." if lang == "en" else
             f"इस बदलाव के साथ हर महीने {inr(after)} बचते हैं, अभी से {inr(diff)} कम, 6 महीने के लिए।")
    fake = Fake([draft], [APPROVE])
    r = chat(lang, fake).say(WHATIF)
    assert r["kind"] == "scenario" and r["engine"]["question_type"] == "monthly_change"          # Scenario agent routed it
    assert r["engine"]["params"] == {"changes": {"rent": 5000.0}, "for_months": 6}             # engine inputs, not the model's
    assert r["reply"].startswith(draft)
    c = r["check"]   # what the page's trace prints: "Explainer wrote 1 draft -> Compliance Guard Approved · AI explanation"
    assert c["source"] == "ai" and c["guard"]["drafts"] == 1 and c["status"] == {"explainer": "drafted", "guard": "passed"}
    assert not c["fallback"]
    assert len(fake.calls) == 2   # one draft, one Guard review


# ---------- the Explainer may not invent figures or give product advice ----------
@pytest.mark.parametrize("lang,bad", [
    ("en", "You will keep ₹99,999 every month."), ("hi", "आपके पास हर महीने ₹99,999 बचेंगे।"),
    ("en", "You keep {after} a month, so buy an index fund with the rest."),
    ("hi", "आपके पास {after} बचेंगे, बाकी से कोई म्यूचुअल फंड खरीदें।"),
])
def test_invented_numbers_and_product_advice_never_reach_the_user(lang, bad):
    after = inr(engine_for(lang)["change"]["surplus_after"])
    bad = bad.format(after=after)
    fake = Fake([bad, bad])
    r = chat(lang, fake).say(WHATIF)
    c = r["check"]
    assert c["source"] == "engine_template" and c["fallback"] == "guard_rejected" and c["guard"]["drafts"] == 2
    assert c["status"]["guard"] == "rejected" and "99,999" not in r["reply"] and "index fund" not in r["reply"] and "म्यूचुअल फंड" not in r["reply"]
    assert not any("Compliance Guard." in k["system"].split("\n")[0] for k in fake.calls)   # the rules caught it before the model
    assert set(NUM.findall(r["reply"])) <= set(NUM.findall(audit_chat(lang).say(WHATIF)["reply"]))   # only the engine's figures


def test_a_guard_that_fails_is_an_error_not_an_approval():
    e = engine_for("en")
    good = f"With this change you keep {inr(e['change']['surplus_after'])} a month."
    r = chat("en", Fake([good], [{"not": "a verdict"}])).say(WHATIF)
    assert r["check"]["status"]["guard"] == "error" and r["check"]["source"] == "engine_template" and not r["reply"].startswith(good)


# ---------- unsupported and product questions, in English, Hindi and Hinglish ----------
PRODUCT = ["Which mutual fund should I buy?", "Should I buy HDFC shares?", "Which term insurance policy should I buy?",
           "मुझे कौन सा म्यूचुअल फंड लेना चाहिए?", "कौन सा शेयर खरीदूँ?", "मुझे कौन सी टर्म इंश्योरेंस पॉलिसी लेनी चाहिए?",
           "kaunsa stock kharidun?", "kya mujhe HDFC ka share lena chahiye?", "kya mujhe gold ETF kharidna chahiye?",
           "क्या मुझे ELSS में निवेश करना चाहिए?", "kya mujhe small cap fund mein invest karna chahiye?",
           "mujhe kaunsi health insurance policy leni chahiye?"]


@pytest.mark.parametrize("q", PRODUCT)
def test_product_questions_are_escalated_and_never_drafted(q):
    lang = "en" if q.isascii() and not re.search(r"\b(kya|kaunsa|mujhe)\b", q) else "hi"
    fake = Fake()
    r = chat(lang, fake).say(q)
    assert r["kind"] == "advice" and not fake.calls and not r["engine"]
    assert ("SEBI-registered" if lang == "en" else "SEBI-पंजीकृत") in r["reply"]
    assert not NUM.findall(r["reply"])   # no figures, no product named back


UNSUPPORTED = ["How do I save tax under 80C?", "Which tax regime is better for me?", "80C में टैक्स कैसे बचाऊँ?",
               "old regime ya new regime, mere liye kaunsa better hai?", "section 80C mein kitna tax bachega?",
               "How much life insurance cover do I need?", "मुझे कितने का बीमा लेना चाहिए?"]


@pytest.mark.parametrize("q", UNSUPPORTED)
def test_tax_and_insurance_questions_get_no_invented_answer(q):
    fake = Fake()
    r = chat("hi" if not q.isascii() or "mere" in q or "mein" in q else "en", fake).say(q)
    assert r["kind"] in ("clarify", "advice") and not fake.calls and not r["engine"]
    assert not re.search(r"₹\s?\d", r["reply"])   # no rupee figure about tax or cover


# ---------- Sarvam: used only when the rules can't read the words, and never trusted blindly ----------
def sarvam_says(english, status="ok"):
    calls = []
    def translate(text):
        calls.append(text)
        return (english, status) if status == "ok" else (None, status)
    return translate, calls


def chat_with_sarvam(lang, translate):
    import scenario.web as W
    c = audit_chat(lang)
    real = W.sarvam.translate
    def say(msg):
        W.sarvam.translate = translate
        try:
            return type(c).say(c, msg)
        finally:
            W.sarvam.translate = real
    c.say = say
    return c


def test_words_the_rules_read_never_go_to_sarvam():
    t, calls = sarvam_says("My rent is 99000")
    r = chat_with_sarvam("hi", t).say("मेरा किराया 18000 है")
    assert not calls and r["translation"] is None and [(u["field"], u["value"]) for u in r["updates"]] == [("fixed.rent_monthly", 18000.0)]


def test_sarvam_reads_what_the_rules_cant_and_says_so():
    t, calls = sarvam_says("How much did I spend on food last month?")
    r = chat_with_sarvam("hi", t).say("गए महीने भोजन में कितने रुपये गए?")
    assert calls and r["translation"] == {"status": "ok", "text": "How much did I spend on food last month?"}
    assert r["reader"] == "sarvam" and r["kind"] == "ledger"


def test_a_translated_product_question_is_still_escalated():
    t, _ = sarvam_says("Which flexi cap fund is best for me?")
    r = chat_with_sarvam("hi", t).say("मेरे लिए कौन-सा फ्लेक्सी कैप सबसे बढ़िया रहेगा?")
    assert r["kind"] == "advice" and "SEBI-पंजीकृत" in r["reply"]


@pytest.mark.parametrize("status", ["not_configured", "refused: HTTP 403 invalid_api_key_error", "failed: TimeoutError", "figures_changed"])
def test_a_failed_translation_is_reported_and_the_words_are_read_as_typed(status):
    t, _ = sarvam_says(None, status)
    r = chat_with_sarvam("hi", t).say("गए महीने भोजन में कितने रुपये गए?")
    assert r["translation"] == {"status": status} and r["reader"] != "sarvam" and r["kind"] == "clarify"
    assert not r["engine"] and not r["updates"]


def test_translation_must_keep_every_figure():
    ok = [("मेरा किराया 18 हज़ार है", "My rent is 18 thousand"), ("मेरा किराया 18 हज़ार है", "My rent is 18,000"),
          ("AY 2025-26 में 80C की छूट", "the 80C deduction in AY 2025-26"), ("१५% बढ़ोतरी", "a 15% hike"),
          ("खाता XXXX4521 से 2,500 कटे", "2,500 was debited from account XXXX4521")]
    bad = [("मेरा किराया 5000 है", "My rent is 500"), ("AY 2025-26 में 80C", "in AY 2025-26 under 80D"),
           ("2 लाख का लोन 12% पर", "a loan of 2 lakh"), ("खाता XXXX4521", "account XXXX4512")]
    assert all(sarvam.keeps_figures(a, b) for a, b in ok)
    assert not any(sarvam.keeps_figures(a, b) for a, b in bad)


def test_sarvam_request_matches_the_documented_contract(monkeypatch):
    import io
    seen = {}
    monkeypatch.setenv("SARVAM_API_KEY", "sk-test-not-a-real-key")
    def fake_open(req, timeout):
        seen.update(url=req.full_url, key=req.get_header("Api-subscription-key"), body=json.loads(req.data))
        return io.BytesIO(json.dumps({"translated_text": "My rent is 18000", "request_id": "x"}).encode())
    monkeypatch.setattr(sarvam.urllib.request, "urlopen", fake_open)
    assert sarvam.translate("मेरा किराया 18000 है") == ("My rent is 18000", "ok")
    assert seen["url"] == "https://api.sarvam.ai/translate" and seen["key"] == "sk-test-not-a-real-key"
    assert seen["body"] == {"input": "मेरा किराया 18000 है", "source_language_code": "auto", "target_language_code": "en-IN",
                            "model": "mayura:v1", "numerals_format": "international"}
    assert sarvam.translate("क" * 1001) == (None, "too_long")
    monkeypatch.delenv("SARVAM_API_KEY")
    assert sarvam.translate("नमस्ते") == (None, "not_configured") and sarvam.to_english("नमस्ते") == "नमस्ते"
