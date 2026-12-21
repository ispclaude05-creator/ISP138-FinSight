"""Sarvam AI translation: a question typed in Hindi becomes English before Claude or the built-in reader reads it.
Needs SARVAM_API_KEY; without it, or if Sarvam fails, the question is used as typed."""
import json
import os
import urllib.request

URL = "https://api.sarvam.ai/translate"


def to_english(text, timeout=8):
    key = os.environ.get("SARVAM_API_KEY")
    if not key:
        return text
    req = urllib.request.Request(URL, method="POST", headers={"api-subscription-key": key, "content-type": "application/json"},
                                 data=json.dumps({"input": text, "source_language_code": "auto",
                                                  "target_language_code": "en-IN"}).encode())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r).get("translated_text") or text
    except Exception:  # Sarvam down or English typed: Claude and the reader still get the original words
        return text
