# Project overview

FinSight is an AI-powered personal finance and future-planning assistant for young salaried professionals in India. It answers one question: **"How much can I safely spend today without wrecking tomorrow?"**

> **Evidence note.** This repository does not yet contain FinSight's code, specification, decision records or prototypes. This overview is built from two team reflection documents dated 15 Dec 2026 and from the project brief. See [Sources and evidence](#sources-and-evidence) and the [status labels](../README.md#status-labels).

## Background and original idea

FinSight is being built by Shine Shah and Zeel Nahata as part of ISP138. The original idea, presented in an 18-slide deck, was a **four-agent "safe-to-spend co-pilot" for India's first-salary generation**, sold to employers as an employee benefit:

| Agent | Original job |
|---|---|
| Intake Agent | Read the user's financial documents and build a snapshot |
| Scenario Agent | Answer "what if" questions |
| Explainer Agent | Explain results in plain language |
| Compliance Guard | Check drafts so nothing crosses into regulated advice |

The team then ran two exercises that reshaped the project:

1. **Spec-Driven Development "grilling"** questioned the deck one decision at a time. It found that the headline number, safe-to-spend, appeared on four slides but was never defined. See [project history](project-history.md).
2. **The Roast Room**, a council of simulated AI advisors, scored the full four-agent employer product 3.2/10 and a smaller individual product 7.4/10. See [research log](../02-market-research/research-log.md).

## Vision and mission

- **Vision (team statement, TO BE VALIDATED with users):** young earners can see, every payday, what they can spend now without delaying the goals that matter to them.
- **Mission:** turn a bank statement into one trustworthy, explained safe-to-spend number, with all money maths done by deterministic code and confirmed by the user.

## The problem

See [problem statement](problem-statement.md).

## How it works (version 1)

1. The user uploads a made-up (synthetic during development) bank statement PDF.
2. The **Intake Agent** extracts income, rent, EMIs and family transfers into a **snapshot**.
3. The user **checks and confirms** the snapshot.
4. The **financial engine**, deterministic code and not an LLM, calculates **safe-to-spend**.

Details: [system overview](../04-system-architecture/system-overview.md), [financial engine](../04-system-architecture/financial-engine.md), [Intake Agent](../05-agents/intake-agent.md).

## Current direction

Version 1 is the smaller product the Roast Room favoured: **Intake Agent + financial engine + safe-to-spend**, for individuals. A subscription of **₹899 per year** is a pricing hypothesis. **Who pays first (individuals or an employer pilot) is still open**; see [open decisions](../08-decisions/open-decisions.md). The Scenario Agent, Explainer Agent and Compliance Guard are later possibilities.

## Target audience

Salaried young professionals in India, roughly 22–30. The working persona, **Ananya**, is a composite, not a real customer. See [target audience and personas](../02-market-research/target-audience-and-personas.md).

## What could make FinSight different (hypothesis)

These are **TO BE VALIDATED**. None has been tested with users.

- One forward-looking number (safe-to-spend) instead of a record of past spending.
- The number accounts for money sent home to family, which matters for many young Indian earners.
- When the number is negative, FinSight names the goal that slips and by how long, instead of hiding it.
- It refreshes every payday, giving a reason to come back. The Roast Room warned that a one-off number is easy for free apps to copy.

## Current development status

See the single [project status dashboard](../07-planning-and-execution/project-status.md).

## Key unvalidated assumptions

| Assumption | Status |
|---|---|
| Young salaried Indians want a forward-looking safe-to-spend number | TO BE VALIDATED |
| Users will upload a bank statement PDF | TO BE VALIDATED |
| Users return to upload a second statement next payday | TO BE VALIDATED (stop-rule metric) |
| Individuals will pay ₹899/year | TO BE VALIDATED |
| Employers would sponsor it (fallback route) | TO BE VALIDATED |
| Statement parsing is accurate enough for users to trust the snapshot | TO BE VALIDATED |

Full list: [customer validation](../02-market-research/customer-validation.md).

## Sources and evidence

| Source | Date | What it supports |
|---|---|---|
| Reflection doc: "FinSight reflection: Spec-Driven Development and Roast Room" (team, private) | 15 Dec 2026 | Grilling outcomes, Roast Room scores, v1 scope, plan dates |
| Reflection doc: "FinSight reflection (version 2): building our first agent spec-first" (team, private) | 15 Dec 2026 | Same, reworded; feature list |
| Project brief given to the documentation author | 16 Dec 2026 | Principles, test counts, decision areas (all unverified) |
| This repository | 16 Dec 2026 | README only |
