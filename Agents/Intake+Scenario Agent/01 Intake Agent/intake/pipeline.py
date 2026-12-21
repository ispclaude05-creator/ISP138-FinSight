"""Statement PDF -> draft snapshot for the user to check (step 2 of the wireframe)."""
import anthropic

from . import reader_claude
from .categorize import categorize
from .config import LABELS
from .reconcile import compare_headers, reconcile
from .reader_text import check_balances, open_pdf

FIELD_NAMES = {"opening_balance": "Opening balance", "closing_balance": "Closing balance", "holder": "Name",
               "currency": "Currency", "period_start": "Statement start", "period_end": "Statement end",
               "statement_type": "Statement type"}


class Unreadable(Exception):
    """Claude couldn't read the statement (no API key, outage, or it stopped early)."""


def _money(x):
    return f"{x:,.2f}"


def draft(pdf: bytes, password=None, client=None) -> dict:
    """Claude is the only reader."""
    data, _ = open_pdf(pdf, password)                               # checks the password, decrypts
    try:
        b = reader_claude.read(data, client)
    except (TypeError, anthropic.APIError, ValueError) as e:        # TypeError: no API key configured
        raise Unreadable() from e
    lines, _ = reconcile([], b["transactions"])
    header, _ = compare_headers({k: v for k, v in b.items() if k != "transactions"}, None)

    questions = []
    for i, line in enumerate(lines):
        line["id"] = i
        q = categorize(line)
        if q:
            questions.append({"line": i, **q})

    problems = check_balances(header, lines)
    for l in lines:
        l.pop("claude", None)
        l.pop("source", None)
    return {
        "header": header,
        "lines": lines,
        "questions": questions,
        "problems": problems,
        "agreed": sum(1 for l in lines if l["status"] == "matched"),
        "labels": LABELS,
    }
