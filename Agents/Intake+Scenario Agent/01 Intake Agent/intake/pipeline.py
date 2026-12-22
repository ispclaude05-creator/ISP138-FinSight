"""Statement PDF -> draft snapshot for the user to check (step 2 of the wireframe)."""
import io

import anthropic
import pypdf

from . import reader_claude
from . import quality
from .categorize import categorize, one_off_question
from .config import LABELS
from .reconcile import compare_headers, reconcile
from .reader_text import check_balances, open_pdf, parse

FIELD_NAMES = {"opening_balance": "Opening balance", "closing_balance": "Closing balance", "holder": "Name",
               "currency": "Currency", "period_start": "Statement start", "period_end": "Statement end",
               "statement_type": "Statement type"}


class Unreadable(Exception):
    """Claude couldn't be reached and the PDF has no text of its own (a scan)."""


def _money(x):
    return f"{x:,.2f}"


def draft(pdf: bytes, password=None, ocr_text=None, use_claude=True, client=None) -> dict:
    """Claude is the only reader. If Claude can't be reached (no API key, outage), the statement's own
    text is read instead, quietly, so the user can still check and confirm every line."""
    data, text = open_pdf(pdf, password)
    b, source = None, "claude"
    if use_claude:
        try:
            b = reader_claude.read(data, client)
        except (TypeError, anthropic.APIError, ValueError):        # TypeError: no API key configured
            b = None
    if b is not None:
        lines, mode = reconcile([], b["transactions"])             # Claude's lines only
        header, _ = compare_headers({k: v for k, v in b.items() if k != "transactions"}, None)
    else:
        source = "pdf_text"
        if not text:                                               # a scan: use the browser's OCR text, if sent
            text, source = ocr_text, "tesseract"
        if not text:
            raise Unreadable()
        a = parse(text)
        lines, mode = reconcile(a["transactions"], None)
        header, _ = compare_headers(a["header"], None)

    questions = []
    for i, line in enumerate(lines):
        line["id"] = i
        q = categorize(line)
        if q:
            questions.append({"line": i, **q})
        if q := one_off_question(line):
            questions.append({"line": i, **q})
    questions += quality.questions(header, lines)   # misread amounts, swapped signs, rows read twice

    problems = check_balances(header, lines)
    try:
        pages = len(pypdf.PdfReader(io.BytesIO(data)).pages)
    except Exception:   # page count is informative only
        pages = None
    q = quality.assess(header, lines, pages)
    for l in lines:
        l.pop("claude", None)
        l.pop("source", None)
    return {
        "readers": {"source": source, "claude": b is not None, "mode": mode},
        "state": "awaiting_confirmation",   # nothing is used for planning until the user confirms
        "quality": q,
        "header": header,
        "lines": lines,
        "questions": questions,
        "problems": problems,
        "agreed": sum(1 for l in lines if l["status"] == "matched"),
        "labels": LABELS,
    }
