"""Statement PDF -> draft snapshot for the user to check (step 2 of the wireframe)."""
import anthropic

from . import reader_claude
from .categorize import categorize
from .config import LABELS
from .reconcile import compare_headers, reconcile
from .reader_text import check_balances, open_pdf, parse, tesseract_text

FIELD_NAMES = {"opening_balance": "Opening balance", "closing_balance": "Closing balance", "holder": "Name",
               "currency": "Currency", "period_start": "Statement start", "period_end": "Statement end",
               "statement_type": "Statement type"}


class NeedOCR(Exception):
    """Scanned PDF and no OCR text yet: the browser runs tesseract.js and sends the text back."""


def _money(x):
    return f"{x:,.2f}"


def draft(pdf: bytes, password=None, ocr_text=None, use_claude=True, client=None) -> dict:
    data, text = open_pdf(pdf, password)
    source = "pdf_text"
    if not text:
        text, source = ocr_text or tesseract_text(data), "tesseract"
        if not text:
            raise NeedOCR()
    a = parse(text)

    b, claude_note = None, None
    if use_claude:
        try:
            b = reader_claude.read(data, client)
        except TypeError:                                          # no API key configured
            claude_note = "Claude isn't set up on this server (no ANTHROPIC_API_KEY), so only one reader was used."
        except (anthropic.APIError, ValueError) as e:
            claude_note = f"Claude couldn't read this statement ({type(e).__name__}), so only one reader was used."
    else:
        claude_note = "Claude is switched off, so only one reader was used."

    lines, mode = reconcile(a["transactions"], b and b["transactions"])
    header, header_diffs = compare_headers(a["header"], b and {k: v for k, v in b.items() if k != "transactions"})

    questions = []
    for i, line in enumerate(lines):
        line["id"] = i
        if line["status"] == "mismatch":
            alt = line["alt"]
            questions.append({"line": i, "kind": "reading", "default": "claude",
                              "text": f"{line['date']} · the two readers disagree on this line.",
                              "options": [{"label": f"Claude reads: {line['description']} · {_money(line['amount'])}", "value": "claude"},
                                          {"label": f"Tesseract reads: {alt['description']} · {_money(alt['amount'])}", "value": "tesseract"}]})
        elif line["status"] == "only_claude":
            questions.append({"line": i, "kind": "reading", "default": "keep",
                              "text": f"Only Claude found “{line['description']} · {_money(line['amount'])}” on {line['date']}. Is it on your statement?",
                              "options": [{"label": "Yes, keep it", "value": "keep"}, {"label": "No, remove it", "value": "drop"}]})
        elif line["status"] == "only_tesseract":
            questions.append({"line": i, "kind": "reading", "default": "drop",
                              "text": f"Only Tesseract found “{line['description']} · {_money(line['amount'])}” on {line['date']}. Is it on your statement?",
                              "options": [{"label": "Yes, keep it", "value": "keep"}, {"label": "No, remove it", "value": "drop"}]})
        q = categorize(line)
        if q:
            questions.append({"line": i, **q})
        if line.get("alt"):
            line["alt"]["category"] = line["category"]
    for d in header_diffs:
        questions.append({"field": d["field"], "kind": "header", "default": "claude",
                          "text": f"{FIELD_NAMES[d['field']]}: the two readers disagree.",
                          "options": [{"label": f"Claude reads: {d['claude']}", "value": "claude", "number": d["claude"]},
                                      {"label": f"Tesseract reads: {d['tesseract']}", "value": "tesseract", "number": d["tesseract"]}]})

    default_lines = [l for l in lines if l["status"] != "only_tesseract"]
    problems = check_balances(header, default_lines)
    for l in lines:
        l.pop("claude", None)
        l.pop("source", None)
    return {
        "readers": {"tesseract": source, "claude": b is not None, "mode": mode, "note": claude_note},
        "header": header,
        "lines": lines,
        "questions": questions,
        "problems": problems,
        "agreed": sum(1 for l in lines if l["status"] == "matched"),
        "labels": LABELS,
    }
