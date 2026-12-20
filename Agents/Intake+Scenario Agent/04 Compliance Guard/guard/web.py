"""POST /api/guard {"question": "...", "language": "en"|"hi"} -> can FinSight answer it? Rules only, no API key needed."""
import json

from .agent import check_question

MAX_BODY = 4_000


def handle(raw: bytes):
    if len(raw) > MAX_BODY:
        return 413, {"error": "request too large"}
    try:
        body = json.loads(raw or b"{}")
        q = body.get("question") if isinstance(body, dict) else None
        if not isinstance(q, str) or not q.strip() or len(q) > 500:
            raise ValueError("question must be 1-500 characters")
        return 200, check_question(q.strip(), body.get("language"))
    except (ValueError, json.JSONDecodeError) as e:
        return 400, {"error": str(e)}
