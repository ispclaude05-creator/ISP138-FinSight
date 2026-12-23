# Source acquisition priorities (prepared 2026-12-23)

**Nothing on this list has been collected.** Each entry names a source already recorded in `sources.json` (register rows not yet
obtained) or `proposed_sources.json` (PENDING_REVIEW, not approved). Exact current titles, dates and URLs must be confirmed on
the issuer's site when the file is downloaded; none are assumed here. Collection follows the existing rules: original file kept
unmodified, SHA-256, retrieval date, final URL, content type and size recorded, incomplete downloads rejected.

Priority reflects (a) how many blocked facts or evaluation gaps a source would resolve and (b) the harm of answering without it.

| # | Topic | Registry id | Status | Why it is needed | Access problem seen |
|---|---|---|---|---|---|
| 1 | Digital fraud, customer protection | `rbi-cb-responsible-business-conduct-2025` | proposed | Primary rule for zero/limited liability and bank timelines; resolves 2 pending cross-checks (`protection.*`) | rbidocs.rbi.org.in served a CAPTCHA page; try rbi.org.in notification page |
| 2 | Complaints | `rbi-ios-2021` (as amended) | proposed | Resolves `complaints.ombudsman_wait_days` | as above |
| 3 | Banking: inoperative accounts, KYC | `rbi-cb-interest-deposits-2025`, `rbi-cb-kyc-2025` | proposed | Resolve `banking.inoperative_account_period` and `_activation` | as above |
| 4 | Cards / failed ATM transactions | `rbi-cb-cards-2025` | proposed | Candidate home for the failed-transaction compensation rule (TAT harmonisation); the right document must be confirmed before `protection.failed_atm_txn_compensation` can be cross-checked | as above |
| 5 | NPS | `pfrda-exit-regs` (current, incl. July 2026 amendments) | proposed | Resolves NPS age-85, normal exit age and the 18-85 vs 18-70 entry-age conflict; unblocks `nps_exit_types` | none tested yet (pfrda.org.in reachable) |
| 6 | Salaried tax | Income Tax Department "Tax slabs" page for individuals, **AY 2026-27** (not yet in either registry: must be added as a proposed source first) | not registered | Slabs and standard deduction for both regimes; gap q06/i06 | none tested yet |
| 7 | Salaried tax | `it-act-1961` (as amended by Finance Act 2025), `cbdt-tds-salary-circular` | proposed | Primary text for 80C/80D/80TTA regime applicability and 87A; confirms the AY 2026-27 interpretations | none tested yet |
| 8 | EPF | `epfo-employee-booklet`, `epfo-epf-scheme-1952` (register rows 10-11); `epf-interest-rate` | register (not obtained) / proposed | EPF coverage is currently zero | epfindia.gov.in and epfo.gov.in returned **HTTP 403** to automated download; a team member may need to download manually and record provenance |
| 9 | PPF, small savings | `nsi-ppf-scheme-2019`, `nsi-small-savings-rates` (rows 20-23); `mof-ppf-2019`, `mof-small-savings-rates` | register (not obtained) / proposed | PPF and small-savings coverage is zero | nsiindia.gov.in **timed out**; the Ministry of Finance (dea.gov.in) or e-Gazette copies are the official alternatives already proposed |
| 10 | Mutual funds | `sebi-investor-education` | proposed | NAV, SIPs, risk, diversification, ELSS; gap i08/i18/i26 | none tested yet; the exact SEBI booklet must be identified on investor.sebi.gov.in |
| 11 | Deposit insurance (supporting) | `dicgc-act`, `dicgc-insured-banks` | proposed | Corroborates DICGC facts already extracted | none tested yet |
| 12 | Loans (supporting) | `rbi-cb-interest-advances-2025`, `rbi-policy-repo` | proposed | Repo-linked loan rates; gap i29 | as row 1 |

Not prioritised: `it-act-2025` and `finance-act-2026` (Tax Year 2026-27, outside the agreed AY 2026-27 scope); the remaining
small-savings scheme notifications (after PPF); `sebi-ia-list`/`sebi-ia-regulations` (advice-related, not needed for the
knowledge base's explanatory role). No official source on **emergency funds** has been identified; this stays a gap rather
than being filled from a non-official source.

Each proposed source must be approved by the team (`review_status: APPROVED`) and moved into `sources.json` before collection.
