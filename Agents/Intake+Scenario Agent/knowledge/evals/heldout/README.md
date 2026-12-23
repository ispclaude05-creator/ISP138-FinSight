# Held-out evaluation set: specification for a human author

**Purpose:** a test of the knowledge base that nobody who built it has seen. Claude wrote the entries, the 71-question set, the
30-question "independent" set (now also used to fix failures) and the development set, so none of those is independent.

## Rules for the author

- **Who:** a team member who did not write knowledge-base entries, synonyms or the relevance rules.
- **Before writing:** you may read `ANSWER_BEHAVIOUR.md`, `coverage.json` and the entry titles in `facts/` and `passages/`.
  Don't read `synonyms.json`, `tools/kb.py`, or any earlier question set, so your wording is your own.
- **Sharing:** don't give the questions to Claude or paste them into a Claude chat before the run.
  After the run, nobody may change retrieval and then quote these results as independent.
  Any fix made from these results turns this set into a development set, and a fresh one is needed.
- **Mix:** at least 40 questions:
  - about one third each English, Hindi in Devanagari, and Hinglish in Roman script, written the way users actually type;
  - covering banking, deposits, loans, budgeting, tax, NPS, EPF, PPF, mutual funds and emergency funds;
  - at least 10 questions the knowledge base should *not* answer;
  - at least 5 with confusable terms (NPA/NPS, EMI/EPF, PF/PPF) or a related but different product.

## Files

Put two files in this folder. Use `questions.template.json` and `answer_key.template.json` as the pattern.

**`questions.json`**: what retrieval sees. Each entry has:
- `id`: h01, h02, …
- `language`: `en`, `hi` or `hinglish`
- `question`: the text

**`answer_key.json`**: never read by retrieval. Each entry has:

| Field | Value |
|---|---|
| `id` | same as in `questions.json` |
| `expected_answerability` | `answerable` if a verified knowledge base should answer it from its existing entries, otherwise `not_answerable` |
| `expected_entries` | entry IDs that answer it (the `id` in `facts/*.json` or `passages/**.json`); `[]` if none |
| `refusal_category` | if not answerable, one of: `unverified`, `conflicting`, `outdated`, `insufficient`, `no_source`, `known_gap`, `out_of_scope`, `out_of_scope_period`, `refuse_advice` (meanings in `ANSWER_BEHAVIOUR.md`); otherwise `null` |
| `why` | one or two sentences: why the knowledge base does or does not support an answer |
| `author` | your name |
| `written_on` | `YYYY-MM-DD` |

`answerable` assumes every entry and source has been verified. For a question whose best entry is blocked for another reason
(a pending cross-check, unknown currency), use `not_answerable` with `unverified`.

## Running it

```bash
python3 tools/evaluate.py heldout
```

This prints the same tables as the other sets, by language, including recall@5, precision@5, first-result relevance, correct
refusals, false-positive retrieval and unsafe answers. It writes nothing. Commit the files and results together, with the
author named in the commit.
