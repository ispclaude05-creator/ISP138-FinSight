"""HTTP-facing logic for POST /api/intake, shared by the Vercel function and the local server.
Everything from the browser is untrusted. Nothing is stored: the PDF lives only for the request."""
import base64
import binascii
import json
import math
import os
import re
from datetime import date

from . import config as C
from .pipeline import Unreadable, draft
from .reader_text import PasswordRequired, WrongPassword, check_balances
from .snapshot import build

MAX_BODY = 4_400_000
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _num(v, name, nullable=False):
    if v is None and nullable:
        return None
    if isinstance(v, bool) or not isinstance(v, int | float) or not math.isfinite(v) or abs(v) > 1e10:
        raise ValueError(f"{name} must be a number")
    return float(v)


def _date(v, name, nullable=False):
    if v is None and nullable:
        return None
    if not isinstance(v, str) or not _ISO.match(v):
        raise ValueError(f"{name} must look like 2026-10-31")
    date.fromisoformat(v)
    return v


def clean_lines(lines):
    if not isinstance(lines, list) or len(lines) > 5000:
        raise ValueError("lines must be a list of at most 5000 transactions")
    out = []
    for i, l in enumerate(lines):
        if not isinstance(l, dict) or l.get("category") not in C.CATEGORIES:
            raise ValueError(f"line {i}: unknown category")
        out.append({"date": _date(l.get("date"), f"line {i} date"),
                    "description": str(l.get("description") or "")[:200],
                    "amount": _num(l.get("amount"), f"line {i} amount"),
                    "balance": _num(l.get("balance"), f"line {i} balance", nullable=True),
                    "category": l["category"],
                    "basis": l.get("basis") if l.get("basis") in ("rule", "ai", "guess", "user") else None,
                    "one_off": l.get("one_off") is True,    # the user marked it one-off: kept out of monthly figures
                    "manual": l.get("manual") is True})   # added by the user, not on the statement
    return out


def clean_header(h):
    h = h if isinstance(h, dict) else {}
    return {"period_start": _date(h.get("period_start"), "period_start", True),
            "period_end": _date(h.get("period_end"), "period_end", True),
            "opening_balance": _num(h.get("opening_balance"), "opening_balance", True),
            "closing_balance": _num(h.get("closing_balance"), "closing_balance", True),
            "currency": h.get("currency") if isinstance(h.get("currency"), str) and len(h["currency"]) == 3 else "INR",
            "statement_type": "credit_card" if h.get("statement_type") == "credit_card" else "bank",
            "pages": h["pages"] if isinstance(h.get("pages"), int) and 0 < h["pages"] < 10_000 else None}


def clean_goals(goals):
    if goals is None:
        return None
    if not isinstance(goals, list) or len(goals) > 8:   # [] is a real answer: the user has deleted every goal
        raise ValueError("add up to 8 goals")
    out = []
    for g in goals:
        g = g if isinstance(g, dict) else {}
        name = str(g.get("name") or "").strip()[:60]
        if not name or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", str(g.get("target_date"))):
            raise ValueError("each goal needs a name and a date like 2027-11")
        goal = {"name": name, "target_amount": abs(_num(g.get("target_amount"), "goal amount")),
                "target_date": g["target_date"]}
        # labels from the goal picker; the engine never reads them, so a custom goal is calculated like any other
        if g.get("kind") in ("predefined", "custom"):
            goal["kind"] = g["kind"]
        if isinstance(g.get("category"), str) and g["category"].strip():
            goal["category"] = g["category"].strip()[:40]
        out.append(goal)
    return out


def handle(raw: bytes):
    """Returns (status, json-able dict)."""
    if len(raw) > MAX_BODY:
        return 413, {"error": "file too large (max 3 MB)"}
    try:
        body = json.loads(raw or b"{}")
        code = os.environ.get("ACCESS_CODE")   # optional: keeps strangers from spending your API credit
        if code and body.get("access_code") != code:
            return 401, {"error": "wrong access code"}
        if body.get("action") == "read":
            try:
                pdf = base64.b64decode(body.get("pdf") or "", validate=True)
            except (binascii.Error, TypeError):
                raise ValueError("pdf must be base64")
            if not pdf.startswith(b"%PDF"):
                raise ValueError("that file is not a PDF")
            if len(pdf) > C.MAX_PDF_BYTES:
                return 413, {"error": "file too large (max 3 MB)"}
            pw = body.get("password") if isinstance(body.get("password"), str) else None
            ocr = body.get("ocr_text")
            ocr = ocr[:C.MAX_OCR_CHARS] if isinstance(ocr, str) else None
            try:
                return 200, draft(pdf, password=pw, ocr_text=ocr)
            except PasswordRequired:
                return 200, {"need_password": True}
            except WrongPassword:
                return 200, {"need_password": True, "error": "wrong password"}
            except Unreadable:   # a scan with no OCR text yet: the browser runs tesseract.js and sends the text back
                return (200, {"need_ocr": True}) if ocr is None else (
                    422, {"error": "We couldn't read any text in this scan. Try a clearer scan, or the PDF your bank emails you."})
        if body.get("action") == "snapshot":
            header, lines = clean_header(body.get("header")), clean_lines(body.get("lines"))
            problems = check_balances(header, lines)
            ef = body.get("emergency_savings")   # optional: savings the user says they hold, all accounts
            ef = None if ef in (None, "") else _num(ef, "emergency savings")
            if ef is not None and ef < 0:
                raise ValueError("emergency savings can't be negative")
            profile = build(header, lines, clean_goals(body.get("goals")), body.get("language"), problems, ef)
            return 200, {"profile": profile, "problems": problems}
        raise ValueError("action must be read or snapshot")
    except (ValueError, json.JSONDecodeError) as e:
        return 400, {"error": str(e)}
