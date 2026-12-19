"""Reader B: Claude reads the same PDF (text or scanned) and returns every transaction as JSON.
Claude only transcribes and suggests a category; all totals are computed by code later."""
import base64
import json

import anthropic

from . import config as C

TXN = {
    "type": "object",
    "additionalProperties": False,
    "required": ["date", "description", "amount", "balance", "category", "needs_user_check", "question"],
    "properties": {
        "date": {"type": "string", "description": "Transaction date as YYYY-MM-DD"},
        "description": {"type": "string", "description": "Narration exactly as printed"},
        "amount": {"type": "number", "description": "Signed: money in positive, money out negative"},
        "balance": {"type": ["number", "null"], "description": "Running balance printed on the row, if any"},
        "category": {"type": "string", "enum": C.CATEGORIES},
        "needs_user_check": {"type": "boolean"},
        "question": {"type": ["string", "null"]},
    },
}
SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["statement_type", "holder", "currency", "period_start", "period_end", "opening_balance",
                 "closing_balance", "transactions"],
    "properties": {
        "statement_type": {"type": "string", "enum": ["bank", "credit_card"]},
        "holder": {"type": ["string", "null"]},
        "currency": {"type": "string", "description": "ISO code, e.g. INR"},
        "period_start": {"type": ["string", "null"]},
        "period_end": {"type": ["string", "null"]},
        "opening_balance": {"type": ["number", "null"], "description": "Credit card: previous balance"},
        "closing_balance": {"type": ["number", "null"], "description": "Credit card: total amount due"},
        "transactions": {"type": "array", "items": TXN},
    },
}

SYSTEM = f"""You are the reading step of FinSight's Intake agent. You get one bank or credit-card statement
(possibly a scan or photocopy) and transcribe it into JSON.

- Include every transaction row on every page, in the printed order. Do not skip, merge or invent rows.
- Copy numbers exactly as printed. Never calculate, round or fix a number, even if balances don't add up.
- amount is signed: money into the account (credit, deposit, "Cr", "+") is positive; money out is negative.
  On a credit-card statement, purchases and charges are negative and payments/refunds positive.
- If a field is not on the statement (missing page, no header), use null.
- category: your best guess from {", ".join(C.CATEGORIES)}. salary = regular pay or pension;
  family = money sent to parents/relatives; refund = refunds, reversals, chargebacks and bounced items coming
  back; investment = FD, mutual-fund lump sum, PPF, NPS, demat transfers (SIPs are sip); emi = any loan,
  EMI, BNPL or lease instalment.
- needs_user_check = true only when you genuinely cannot tell the category from the text, e.g. a UPI
  transfer to a person's name that could be family support, rent or a friend. Then write a short question
  for the user, e.g. "Is this money you send home?". Otherwise question is null.
- Do not give advice."""


def read(pdf: bytes, client=None) -> dict:
    """Raises anthropic.APIError (or TypeError with no credentials) when Claude can't be reached."""
    client = client or anthropic.Anthropic(max_retries=2, timeout=280)
    with client.beta.messages.stream(
        model=C.MODEL, max_tokens=64000, system=SYSTEM,
        thinking={"type": "adaptive"},
        output_config={"effort": C.EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        messages=[{"role": "user", "content": [
            {"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                            "data": base64.b64encode(pdf).decode()}},
            {"type": "text", "text": "Transcribe this statement."},
        ]}],
    ) as stream:
        msg = stream.get_final_message()
    if msg.stop_reason != "end_turn":
        raise ValueError(f"Claude stopped early ({msg.stop_reason})")
    text = next(b.text for b in msg.content if b.type == "text")
    return json.loads(text)
