# FinSight Intake Agent

Agent 1 of FinSight (**Intake** → Scenario → Explainer → Compliance Guard). It takes a bank or credit-card
statement PDF, has Claude read it, sorts every line into categories, asks the user only about what's unclear, and
hands a confirmed snapshot to the Scenario agent.

## How it works

1. **Claude reads it** (`intake/reader_claude.py`): Claude reads the PDF (text or scan) and returns every
   transaction as JSON (structured output, model and effort in `intake/config.py`). There is no OCR.
2. **Backup, only if Claude can't be reached** (`intake/reader_text.py`): a plain parser reads the PDF's own text
   layer, quietly. A scan has no text layer, so without Claude it gets a "try again in a few minutes" error.
3. The user checks every line, fixes amounts and categories, and can add lines the statement doesn't show.
4. **Categorise** (`intake/categorize.py`): keyword rules first, then Claude's suggestion for lines the rules
   don't know. A transfer to a person's name gets the wireframe's question: "Is this money you send home?"
5. **Check balances** (`reader_text.check_balances`): every running balance must follow from the line before,
   and opening + transactions must equal closing. If not, the snapshot is flagged `balance_mismatch` and the
   Scenario agent warns that a page may be missing.
6. **Snapshot** (`intake/snapshot.py`): plain code turns the confirmed lines into monthly averages in the
   Scenario agent's profile format (`../02 Scenario Agent/docs/profile_schema.md`). Claude never does maths.

Nothing is stored: the PDF only exists for the length of the request, and the snapshot lives in the user's
browser tab until they confirm it.

### Categories

| Group | Categories |
|---|---|
| Money in | salary, other_income, refund (refunds, reversals and card payments: not counted as income) |
| Fixed costs | rent, emi, family (money sent home), sip, credit_card_bill |
| Savings | investment (FD, mutual-fund lump sums, PPF, NPS, demat): not counted as spending |
| Spending | food_delivery, groceries, dining, shopping, transport, fuel, bills_utilities, subscriptions, health, education, cash_withdrawal, other |

## Run it

The website for both agents is run from the parent folder (see `../README.md`). For this agent alone:

```bash
cd "Agents/Intake+Scenario Agent/01 Intake Agent"
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...                    # without it, only Reader A is used
python -m intake tests/data/sample_statements/01_salaried_stable.pdf
python -m intake tests/data/sample_statements/26_password_protected.pdf --password TANV1505
python -m intake some-statement.pdf --no-claude # backup text reader only, no API call
python -m pytest -q tests                       # no key needed: Claude is replaced by a stand-in
```

## Test data

`tests/data/sample_statements/` holds 30 synthetic statements (fictional banks and people) covering salaried,
freelancer, student, overdraft, 7 loans, gambling, subscriptions, a business account, a retiree, bounced
cheques, a windfall, USD and GBP accounts, dormant and empty accounts, a 10-page statement, a credit-card
statement, a joint account, a gig worker, an investor, paycheck-to-paycheck, cash-heavy, a layoff, a medical
emergency, fraud with reversals, a **scan**, a **password-protected** PDF (`TANV1505`), a US-format statement, a
**tampered** statement whose balances don't add up, and a **partial** upload (page 2 of 3).
`manifest.json` lists each file's expected totals, which the tests check Reader A against.
Regenerate the PDFs with
`python tools/generate_statements.py tests/data/sample_statements`.

## Files

- `intake/config.py`: model, effort, size limits, categories and keyword rules
- `intake/reader_text.py`: backup reader (PDF text layer) and the balance checks
- `intake/reader_claude.py`: the Claude reader
- `intake/reconcile.py`: comparing the two readers
- `intake/categorize.py`, `intake/snapshot.py`, `intake/pipeline.py`: categories, profile, the whole flow
- `intake/web.py`: the `/api/intake` handler (`read` = draft snapshot, `snapshot` = recompute after the user's answers)
- `public/index.html`: upload + "Check your snapshot" page (one file, no build step)

## Author
Shine Shah
