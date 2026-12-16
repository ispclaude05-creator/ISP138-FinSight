# Product strategy

**FinSight's strategy is to win on one trustworthy number, safe-to-spend, refreshed every payday, before adding more agents.** It was a four-agent employer product until the [Roast Room](../02-market-research/research-log.md) review. Everything on this page is a strategy hypothesis; none of it is validated by customers yet.

## Vision

Young earners see, every payday, what they can spend now without delaying the goals that matter to them. See [project overview](../00-project-overview/project-overview.md).

## Target customer

Salaried professionals in India aged roughly 22–30, early in their careers, many sending money home. Persona: [Ananya](../02-market-research/target-audience-and-personas.md).

## Jobs to be done (hypotheses)

| When… | I want to… | So I can… |
|---|---|---|
| my salary lands | know how much is actually free to spend this month | enjoy it without guilt |
| I'm about to make a big purchase mid-month | check whether it hurts a goal | decide with confidence |
| money is tight before payday | see the honest number, even if negative | know which goal slips and by how long |
| I've sent money home and paid rent and EMIs | have those counted automatically | stop doing mental maths |

## Positioning (hypothesis)

> For young salaried Indians who want to enjoy their salary without derailing their goals, FinSight is a payday companion that gives one safe-to-spend number. Unlike expense trackers that show where money went, FinSight looks forward to the next payday and counts family transfers and goals.

Competitors and alternatives have **not been researched yet**; see [competitor analysis](../02-market-research/competitor-analysis.md).

## Value proposition

| For the user | Evidence |
|---|---|
| One number to act on, not a dashboard to interpret | Hypothesis |
| Honest negatives that name the goal at risk | Designed ([ADR-0001](../adr/ADR-0001-safe-to-spend-definition.md)) |
| Numbers from checked code, not an AI guess | Designed ([ADR-0002](../adr/ADR-0002-deterministic-engine-does-all-maths.md)) |
| Education, never product selling | Designed ([ADR-0005](../adr/ADR-0005-education-only-no-product-ranking.md)) |

## Strategic choices and why

1. **Small before big.** The full four-agent product needs 400+ hours; about 224 are available (team estimate). The small product needs 100–120 hours.
2. **Repeat use over one-time insight.** A one-off number is easy for free apps to copy. Refreshing at every payday gives a reason to come back.
3. **Test retention, not just the pitch.** An HR letter of intent shows the pitch works. It does not show employees keep using the product.
4. **Have a stop rule.** If fewer than 5 of the first 20 users upload a second statement, switch to a paid HR pilot.

## Product risks

See [risks and dependencies](../07-planning-and-execution/risks-and-dependencies.md). The top three: the product is seen as a commodity, statement parsing errors break trust, and nobody returns for a second payday.

## Related

[Product scope and requirements](product-scope.md) · [User journeys](user-journeys.md) · [Success metrics](success-metrics.md) · [Business model and pricing](../02-market-research/business-model-and-pricing.md)
