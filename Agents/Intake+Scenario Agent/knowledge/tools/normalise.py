"""Search-only query normalisation through FinSight's existing Sarvam integration (02 Scenario Agent/scenario/sarvam.py).

The translation is used for one thing: finding knowledge-base entries. The user's original question (and the conversation
context) stays unchanged and is what the engine, the Explainer, the Compliance Guard and the citations use, so a
translation error can never change an amount, date, tax year, condition or citation in an answer. On top of that, a
translation that changes any number, tax year or section reference is discarded and the search uses the original alone.
Whether to call Sarvam is decided from the question's text (wants_sarvam), so an English profile does not stop Hinglish.
Without Sarvam, kb.terms() and synonyms.json handle Hindi and Hinglish offline. Not wired into any agent (ADR-0011).
shortcut: untested against live Sarvam (key rejected, 403); run `python3 tools/evaluate.py independent` once a key works."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kb import numbers  # noqa: E402

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
# Tokens that must survive translation exactly: tax/assessment/financial years and section-style references (80C, 87A, 139(1)).
PROTECTED = re.compile(r"\b(?:a\.?y\.?|f\.?y\.?|tax year)\s*\d{4}\s*-\s*\d{2,4}\b|\b\d{4}-\d{2}\b|\b\d{2,3}[a-z]{1,4}(?:\(\d+[a-z]?\))?", re.I)


def sarvam_translate():
    """The existing Sarvam function, unchanged. It returns the input as-is when there is no key or Sarvam fails."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "02 Scenario Agent"))
    from scenario.sarvam import to_english
    return to_english


# Common Roman-script Hindi function words: their presence marks Hinglish whatever the profile language says.
HINGLISH = set("kya hai hain hota hoti kaise kab kitna kitni kahan kyun mera meri mujhe ka ki ke ko se me mein pe par toh aur nahi "
               "sakte sakta karu kare karna chahiye milega milta".split())


def wants_sarvam(question):
    """Decided from the text, not the profile: Devanagari, or Roman Hinglish (two or more Hindi function words)."""
    return bool(re.search(r"[\u0900-\u097f]", question)) or len(HINGLISH & set(re.findall(r"[a-z]+", question.lower()))) >= 2


def _squash(s):
    return re.sub(r"[\s.]", "", s.lower())


def search_text(question, translate):
    """(text to search with, note). The original question is always part of the search text and is never modified."""
    t = (translate(question) or "").strip() if translate and wants_sarvam(question) else ""
    if not t or t == question.strip():
        return question, "unchanged"   # no key, Sarvam failed, or nothing to translate: to_english cannot tell these apart
    if numbers(question.translate(DEVANAGARI_DIGITS)) != numbers(t):
        return question, "discarded: numbers changed"
    if any(_squash(m) not in _squash(t) for m in PROTECTED.findall(question.translate(DEVANAGARI_DIGITS))):
        return question, "discarded: tax year or section changed"
    return f"{question} {t}", "original + translation"
