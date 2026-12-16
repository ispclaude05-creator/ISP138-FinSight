# User journeys

Scenarios use the composite persona [Ananya](../02-market-research/target-audience-and-personas.md). All figures are **illustrative synthetic numbers**, not outputs of the real engine.

## Journey 1: first safe-to-spend (MVP)

1. Ananya hears about FinSight and opens it a few days after payday.
2. She uploads last month's bank statement PDF.
3. The Intake Agent reads it and shows a snapshot: salary, rent, an EMI, a transfer home, an SIP.
4. She corrects one line (the agent mislabelled a transfer) and confirms.
5. The engine shows her safe-to-spend until next payday.
6. Her raw statement is deleted after confirmation.

**Illustrative example.** She has ₹40,000 available until payday. Rent ₹15,000, EMI ₹5,000, family transfer ₹8,000, goal contributions ₹6,000, buffer top-up ₹2,000. Safe-to-spend = 40,000 − 36,000 = **₹4,000**.

## Journey 2: negative number (MVP)

Same month, but an unexpected ₹7,000 medical bill has already left her account. Safe-to-spend is **−₹3,000**. FinSight shows −₹3,000 as it is and names the goal that slips and by how long. How the slip is calculated is **UNKNOWN**; see [financial engine](../04-system-architecture/financial-engine.md).

## Journey 3: next payday (PLANNED)

Next month she gets a payday reminder, uploads the new statement and sees a fresh number. This second upload is the [stop-rule](../09-testing-and-validation/validation-plan.md#stop-rule) metric.

## Journey 4: "what if" (PLANNED, later)

She asks "what if I pause my SIP for three months?" The Scenario Agent sets up the question, the engine recalculates and the Explainer describes the effect. No product is recommended.

Screens: [user flows and screens](../03-product-design/user-flows-and-screens.md).
