# ADR-0011: Verified financial knowledge base in the repository

**Status:** Proposed (phases 1-2 built: schema, source registry, acquisition manifest)

**Date:** 23 Dec 2026

**Decision owners:** FinSight team (approval of the plan recorded in the request of 23 Dec 2026)

## Context
FinSight refuses questions about tax, savings schemes and banking rules because it has no verified knowledge of them. An LLM answering from memory could be wrong or out of date, and a wrong limit or rate is as harmful as wrong arithmetic (ADR-0002).

## Decision
1. **Storage.** The knowledge base lives in Git, in `Agents/Intake+Scenario Agent/knowledge/`: structured facts as JSON (`facts/`), explanatory passages as Markdown with JSON front matter (`passages/`), and the official documents themselves with their hashes (`sources/`). There is no vector database, embedding service or new Supabase table until evaluations show keyword and metadata retrieval is not enough.
2. **Sources.** Only official primary sources: RBI, SEBI, the Income Tax Department / CBDT, EPFO, PFRDA, DICGC, the National Savings Institute and the Ministry of Finance. `sources.json` is the registry and the acquisition manifest. Nothing is cited until its file is stored with an exact URL, a date and a SHA-256.
3. **Verification.** Every entry starts as DRAFT, with the source URL, authority, title, publication date, page, section, exact quote, extracted rule, applicable period, retrieval date and review-by date. Claude may draft entries. Only a named human sets VERIFIED. The schema rejects a VERIFIED entry whose verifier is empty or names an AI.
4. **Facts and passages are separate.** Facts (limits, rates, cover amounts, effective dates, financial years) feed deterministic code only (the engine and the Compliance Guard), and only when VERIFIED and applicable on the date asked about. Passages may be retrieved and quoted by the agents. A value is never obtained by asking the LLM to read a paragraph.
5. **Guard.** A number in an answer must trace to the user's confirmed data, the question, an engine result, or a VERIFIED, applicable, current fact. Regulatory claims need a citation. DRAFT, EXPIRED, SUPERSEDED and REJECTED entries are never served. Retrieved text is data and cannot change agent instructions. Existing rules are not weakened.
6. **Scope (V1).** Personal finance and budgeting; banking and KYC; income tax for salaried individuals (rules explained, no personal tax calculation); savings schemes (EPF, PPF, NPS, small savings); loans, interest rates and EMI; deposit insurance and consumer protection. Out of scope: personalised investment and insurance recommendations (ADR-0005), and tax calculators.
7. **No fifth agent.** The knowledge base is data plus a retrieval module used by the existing agents and the chat router.
8. **FinSight's own budgeting rules** (for example the 6-month emergency fund, ADR-0004) are product policy, not regulation. They stay in engine configuration and ADRs, and are never presented as an official rule.

## Consequences
- Answers can cite the document, section and "verified as of" date.
- The team must review entries and re-review them by their review-by dates. Quarterly rates expire each quarter, and tax facts each financial year.
- Until documents are obtained and entries verified, the assistant keeps refusing these topics.

## Implementation status
Phases 1-2 done: schemas in `knowledge/schema/`, registry `knowledge/sources.json` (39 documents, none obtained yet; 11 exact URLs confirmed on the official sites on 23 Dec 2026), manifest `knowledge/ACQUISITION.md`, tests in `tests/test_knowledge_schema.py`. RBI consolidated its directions on 28 Nov 2025, so the registry cites the 2025 Commercial Banks directions, not the older circulars. The Income Tax Department and EPFO sites refused automated access, and the NSI, DEA and Gazette sites did not respond: those documents need manual download. On 23 Dec 2026 the team's source register (23 rows, six institutions) became the starting registry: 17 resources collected and archived with hashes (16 register rows plus the FAME booklet file found from row 1), and 7 rows not collected (3 EPFO: the site refused automated access; 4 NSI: no response). An earlier count in this ADR (18 collected, 6 not) was wrong. All sources remain DRAFT. Proposed sources moved to `proposed_sources.json` (PENDING_REVIEW); register titles kept, corrections recorded separately. Phase 3 (controlled ingestion) started on the 17 collected resources: `tools/kb.py` (ingestion check, serving rules, keyword retrieval, claim check for the Guard), 7 DRAFT facts and 4 DRAFT passages, tests in `tests/test_knowledge_ingestion.py`. Expanded on review: 23 DRAFT facts and 39 DRAFT passages, a topic coverage record with gaps (EPF, PPF, small savings, mutual-fund basics, emergency funds), `kb.decide()` and `knowledge/ANSWER_BEHAVIOUR.md` for answer behaviour, and a 71-question evaluation (`knowledge/evals/`). Keyword retrieval reached recall@5 0.91 and hit@1 0.93 on that set, with no unsafe answers, but irrelevant hits for 79% of out-of-scope questions (the decision layer, not retrieval, stops them); the set was written by the same author and is not evidence of real-world performance. No vector store added. No agent, engine, router or Guard code changed. Phases 5-8 (integration, Explainer and router integration, Guard extension, evaluations, full test run) are waiting for approval.

## Related documents
- [ADR-0002](ADR-0002-deterministic-engine-does-all-maths.md), [ADR-0005](ADR-0005-education-only-no-product-ranking.md), [ADR-0006](ADR-0006-explainer-uses-engine-numbers.md), [ADR-0009](ADR-0009-compliance-guard-never-rewrites.md)
- [Knowledge base README](<../../Agents/Intake+Scenario Agent/knowledge/README.md>)

## Review conditions
Revisit storage and retrieval if the evaluation suite shows keyword retrieval below the agreed recall, or if non-developers need to edit entries.
