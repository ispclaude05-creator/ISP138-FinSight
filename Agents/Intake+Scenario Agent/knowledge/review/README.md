# Human verification workflow

Everything in the knowledge base is DRAFT. Only a named team member can change that; Claude prepares the sheet and the checks
but never records a decision.

## Steps

1. Read `FACT_REVIEW.md` (regenerate with `python3 tools/review.py sheet`). Each fact shows its statement, quote, document,
   page or section, dates, interpretation, corroborating and conflicting sources, and a checklist of what to check.
2. **Review sources first.** A fact cannot be verified while any source it cites is unverified. For each source confirm it is
   issued by the named authority, the archived file in `sources/files/` matches the official URL, it is the current version,
   and its dates are recorded correctly.
3. Record each decision in `decisions.json` (format below). Allowed decisions: `VERIFIED`, `REJECTED`, `NEEDS_MORE_EVIDENCE`.
   `REJECTED` and `NEEDS_MORE_EVIDENCE` need notes.
4. Run `python3 tools/review.py check`. It refuses a `VERIFIED` decision unless:
   - the reviewer is a named person (not Claude, an AI or a bot) and the date is not in the future;
   - every required check is `true` (a fact with an interpretation must have it confirmed);
   - every cited source has its own `VERIFIED` decision;
   - any pending or conflicting cross-check is resolved as `consistent` against a source that is **collected and verified**.
     Until then use `NEEDS_MORE_EVIDENCE` (this applies today to the 8 FAME-based facts and all 4 NPS facts).
5. Run `python3 tools/review.py apply`, then `python3 tools/manifest.py`, `python3 tools/kb.py check` and the tests, and
   commit. A second team member should review the commit.

Verification alone does not make a fact retrievable: `kb.blockers()` still blocks it if the source is outdated, the period is
not in force, the review date has passed, or a cross-check is not consistent.

## decisions.json

```json
[
  {"type": "source", "id": "dicgc-leaflet-2025-26", "decision": "VERIFIED", "reviewer": "Full Name", "date": "2027-01-05",
   "checks": {"issued_by_named_authority": true, "archived_copy_matches_official_url": true, "current_version": true,
              "dates_recorded_correctly": true},
   "notes": ""},
  {"type": "fact", "id": "dicgc.cover_per_depositor_per_bank", "decision": "VERIFIED", "reviewer": "Full Name", "date": "2027-01-05",
   "checks": {"statement_matches_quote": true, "quote_matches_archived_document": true, "page_or_section_correct": true,
              "period_applies": true},
   "notes": ""},
  {"type": "fact", "id": "nps.all_citizen.entry_age_page", "decision": "NEEDS_MORE_EVIDENCE", "reviewer": "Full Name",
   "date": "2027-01-05", "notes": "Conflicts with the FAQ; needs the PFRDA exit regulations."}
]
```

A fact whose cross-check is resolved also carries
`"cross_check": {"against": "<source id>", "status": "consistent"}` and `"checks": {..., "cross_check_resolved": true}`.
