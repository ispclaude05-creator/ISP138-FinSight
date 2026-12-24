"""Sarvam AI translation (POST /translate, `api-subscription-key` header, key in SARVAM_API_KEY; docs.sarvam.ai, checked 2026-12-24).

Only a helper for reading a question: the chat tries its own rules on the user's words first and asks Sarvam only when
they can't read them. A translation is never trusted blindly: one that drops or changes a number, a tax year or a
section reference is discarded. Every call says what happened (status), so a failure is never passed off as a
translation; the caller then reads the original words."""
import json
import os
import re
import sys
import urllib.error
import urllib.request

URL = "https://api.sarvam.ai/translate"
MODEL = "mayura:v1"     # the model that supports source_language_code "auto"
MAX_INPUT = 1000        # mayura:v1's input limit
_said_unset = False

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
# words that mark Roman-script Hindi (Hinglish) whatever the profile language says
HINGLISH_WORDS = set("kya hai hain hota hoti kaise kab kitna kitni kitne kahan kyun mera meri mere mujhe ka ki ke ko se mein pe par "
                     "toh aur nahi sakte sakta sakti karu kare karna chahiye milega milta agar hoga kharch kharcha bacha rakhe".split())
PROTECTED = re.compile(r"\b\d{4}\s*-\s*\d{2,4}\b|\b\d{2,3}[a-z]{1,4}(?:\(\d+[a-z]?\))?", re.I)   # 2025-26, 80C, 139(1)


def _log(msg):
    """One line in the server log (Vercel's function logs). Never the key, never the user's words."""
    print("sarvam: " + msg, file=sys.stderr)


def needed(text):
    """Worth translating: Devanagari, or Roman Hinglish (two or more Hindi words)."""
    return bool(re.search(r"[\u0900-\u097f]", text)) or len(HINGLISH_WORDS & set(re.findall(r"[a-z]+", text.lower()))) >= 2


def keeps_figures(source, english):
    """Every number, tax year and section reference of the question is still in the translation.
    "18 हज़ार" may become "18,000" or "18 thousand", so a number only has to begin a number of the translation."""
    src, out = source.translate(DEVANAGARI_DIGITS), english.translate(DEVANAGARI_DIGITS)
    have = re.findall(r"\d+(?:\.\d+)?", out.replace(",", ""))
    if any(not any(h.startswith(n) for h in have) for n in re.findall(r"\d+(?:\.\d+)?", src.replace(",", ""))):
        return False
    squash = lambda s: re.sub(r"\s", "", s.lower())
    return all(squash(m) in squash(out) for m in PROTECTED.findall(src))


def translate(text, timeout=8):
    """(English or None, status). status: ok | not_configured | too_long | refused: HTTP n code | failed: Error |
    empty | figures_changed. Only "ok" returns a translation."""
    global _said_unset
    key = os.environ.get("SARVAM_API_KEY")
    if not key:
        if not _said_unset:
            _said_unset = True
            _log("SARVAM_API_KEY is not set; questions are read as typed")
        return None, "not_configured"
    if len(text) > MAX_INPUT:
        return None, "too_long"
    req = urllib.request.Request(URL, method="POST", headers={"api-subscription-key": key, "content-type": "application/json"},
                                 data=json.dumps({"input": text, "source_language_code": "auto", "target_language_code": "en-IN",
                                                  "model": MODEL, "numerals_format": "international"}).encode())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = (json.load(r).get("translated_text") or "").strip()
    except urllib.error.HTTPError as e:   # 403 invalid_api_key_error: the key is missing or invalid (Sarvam's docs)
        try:
            code = json.loads(e.read() or b"{}").get("error", {}).get("code")
        except (ValueError, AttributeError):
            code = None
        status = f"refused: HTTP {e.code}" + (f" {code}" if isinstance(code, str) and len(code) < 60 else "")
        _log("translate " + status)
        return None, status
    except Exception as e:  # Sarvam down or unreachable
        _log(f"translate failed: {type(e).__name__}")
        return None, f"failed: {type(e).__name__}"
    if not out:
        return None, "empty"
    if not keeps_figures(text, out):
        _log("translate discarded: a number, tax year or section changed")
        return None, "figures_changed"
    return out, "ok"


def to_english(text, timeout=8):
    """The translation, or the original words when there is none (callers that only need text)."""
    return translate(text, timeout)[0] or text
