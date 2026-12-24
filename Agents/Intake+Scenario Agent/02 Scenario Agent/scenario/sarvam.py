"""Sarvam AI translation: a question typed in Hindi becomes English before Claude or the built-in reader reads it.
Needs SARVAM_API_KEY; without it, or if Sarvam fails, the question is used as typed."""
import json
import os
import sys
import urllib.error
import urllib.request

URL = "https://api.sarvam.ai/translate"
_said_unset = False


def _log(msg):
    """One line in the server log (Vercel's function logs). Never the key, never the user's words."""
    print("sarvam: " + msg, file=sys.stderr)


def to_english(text, timeout=8):
    global _said_unset
    key = os.environ.get("SARVAM_API_KEY")
    if not key:
        if not _said_unset:
            _said_unset = True
            _log("SARVAM_API_KEY is not set; Hindi questions are read as typed")
        return text
    req = urllib.request.Request(URL, method="POST", headers={"api-subscription-key": key, "content-type": "application/json"},
                                 data=json.dumps({"input": text, "source_language_code": "auto",
                                                  "target_language_code": "en-IN"}).encode())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r).get("translated_text") or text
    except urllib.error.HTTPError as e:   # 403 invalid_api_key_error: the key was refused; the question is used as typed
        try:
            code = json.loads(e.read() or b"{}").get("error", {}).get("code")
        except (ValueError, AttributeError):
            code = None
        _log(f"translate refused: HTTP {e.code}" + (f" {code}" if isinstance(code, str) and len(code) < 60 else ""))
        return text
    except Exception as e:  # Sarvam down or unreachable: Claude and the reader still get the original words
        _log(f"translate failed: {type(e).__name__}")
        return text
