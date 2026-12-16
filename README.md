# FinSight

**How much can I safely spend today without wrecking tomorrow?**

FinSight is an AI-powered personal finance and future-planning assistant for young salaried professionals in India (roughly 22–30). It reads a user's bank statement, builds a financial snapshot the user confirms, and calculates one number: how much they can safely spend until their next payday and still stay on track with their goals.

> **Repository status:** this repository was created to hold the FinSight project and is being populated. Code, specifications, decision records and prototypes developed so far have not been pushed here yet. Sections below marked **PLANNED** describe what is intended, not what is in this repository today.

Built as part of ISP138 by Shine Shah and Zeel Nahata.

---

## The problem

Young professionals on their first salaries juggle rent, EMIs, money sent home to family, SIPs and personal goals. Banking apps show what was spent; they don't say what is *safe* to spend now without delaying a goal later. FinSight connects today's balance and obligations to future plans and answers that one question in plain language.

Our working persona is **Ananya**, a composite young salaried professional. She is not a real customer.

## What "safe-to-spend" means

Safe-to-spend is the money left from today until the next payday, once these are covered:

1. Fixed costs (rent, EMIs)
2. Money sent to family
3. Goal contributions
4. A top-up to the safety buffer

If the result is negative, FinSight shows the real figure and names the goal that slips, and by how long. The emergency fund (3 months of costs) is always filled first; other goals share what is left in the order the user ranks them.

## How it works (version 1)

```mermaid
flowchart LR
    A[User uploads a bank statement PDF] --> B[Intake Agent extracts income, rent, EMIs, family transfers]
    B --> C[User reviews and confirms the snapshot]
    C --> D[Deterministic financial engine]
    D --> E[Safe-to-spend number]
```

- **The AI talks; code calculates.** The Intake Agent gathers and structures information. Every number is produced by a deterministic financial engine, never by a language model.
- **The user confirms.** No calculation runs on a snapshot the user has not checked.

## Product principles

- Financial calculations are done by deterministic code, not an LLM.
- Users confirm their financial snapshot before anything is calculated.
- FinSight never moves money on the user's behalf.
- FinSight never recommends or ranks specific investment products. It is education, not regulated investment advice.
- Individual financial data is never shown to employers.
- Development and testing use made-up (synthetic) financial data only.
- No API keys, passwords or real financial information go into this repository.

## Key decisions so far

Recorded from our Spec-Driven Development "grilling" sessions (Dec 2026). The full decision records will live in `docs/adr/`.

| Decision | Summary |
|---|---|
| Data source for version 1 | PDF statement upload only. Account Aggregator data needs a regulated partner and moves to a later version. |
| Compliance Guard role | Approves, rejects or escalates drafts; never rewrites them, so the checker is never the writer. |
| Goal ordering | Emergency fund (3 months of costs) first, as a fixed rule; other goals in the user's own ranking. |
| Safe-to-spend definition | As defined above, with negative results shown honestly. |
| Who pays first | **OPEN:** employer pilot, or individuals at ₹899/year. |

## Current direction

We first designed a four-agent, employer-facing product:

| Agent | Role | Status |
|---|---|---|
| Intake Agent | Reads statements, builds the snapshot | Version 1 focus |
| Scenario Agent | "What if" questions (new job, loan, family support, pausing an SIP) | PLANNED, later |
| Explainer Agent | Plain-language answers in English and Hindi, using engine numbers only | PLANNED, later |
| Compliance Guard | Blocks fund names, escalates risky cases to a SEBI-registered adviser | PLANNED, later |

A "Roast Room" review by a council of seven **simulated** AI advisors (personas, not real people) scored the full four-agent HR product 3.2/10 and a smaller individual product 7.4/10, verdict *Go with conditions*. The main reason was time: the full version needs 400+ hours against roughly 224 available; the small one needs 100–120.

So version 1 is the smaller product: **Intake Agent + financial engine + safe-to-spend**, refreshed every payday, tested against an individual subscription hypothesis of **₹899/year**.

These are AI opinions and our own estimates, **not** customer research. Demand and willingness to pay are **TO BE VALIDATED**.

### Validation plan and stop rule

- A ₹899 refundable-deposit page to gauge interest.
- The engine correct in 8 of 10 made-up test cases.
- Track weekly visitors and second-statement uploads.
- **Stop rule:** if fewer than 5 of the first 20 users upload a second statement, we switch to a paid HR pilot.

## Roadmap

- [ ] Push existing code, specification, glossary and decision records to this repository
- [ ] Financial engine with tests
- [ ] Intake Agent with tests (including testing against the real model)
- [ ] Simple user interface: upload → confirm snapshot → safe-to-spend
- [ ] Payday refresh of the safe-to-spend number
- [ ] Customer validation (deposit page, repeat uploads)
- [ ] Later: "what if" scenarios, Explainer (English and Hindi), Compliance Guard, mutual-fund (CAS) statements, anonymised employer usage totals, Account Aggregator via a regulated partner

## How we build: Spec-Driven Development

We write the specification before the code, using Matt Pocock's skills:

1. **grill-with-docs:** question every unclear decision; answers become glossary terms and decision records
2. **prototype:** clickable prototypes to test the flow
3. **to-spec:** a written specification with test cases
4. **to-tickets:** break the spec into engineering tickets
5. **implement:** build ticket by ticket, tests first
6. **code-review:** review before merging

## Repository layout (PLANNED)

```text
docs/
  GLOSSARY.md      defined terms (e.g. safe-to-spend)
  adr/             architecture decision records
  prototypes/      clickable prototype iterations
src/               financial engine and Intake Agent
tests/             engine, intake and agent tests (synthetic data only)
```

## Getting started

Setup instructions will be added when the code is pushed. Never use real bank statements or commit secrets; use the synthetic test data that will ship with the tests.

## Contributing

Pick an open issue, create a branch, and open a pull request that references the issue. Any significant product or technical decision needs a decision record in `docs/adr/`.
