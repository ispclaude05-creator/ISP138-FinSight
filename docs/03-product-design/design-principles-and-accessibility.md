# Design principles and accessibility

| Principle | Why | Source |
|---|---|---|
| One number first | The product's value is a single safe-to-spend figure | Reflection docs |
| Confirm before calculate | Users must trust the inputs; the agent can misread a statement | Brief, reflection docs |
| Honest negatives | Show the real figure and the goal that slips; never hide bad news | [ADR-0001](../adr/ADR-0001-safe-to-spend-definition.md) |
| Plain language | The target user is not a finance expert | Brief |
| Education, not advice | No fund names or product rankings | [ADR-0005](../adr/ADR-0005-education-only-no-product-ranking.md) |

## Accessibility

Not yet specified (**UNKNOWN**). Minimum to establish before the UI is built:

- [ ] Text contrast and font size for the safe-to-spend number
- [ ] Negative values marked by text and sign, not colour alone
- [ ] Keyboard and screen-reader support for upload and confirm
- [ ] Hindi support (planned with the Explainer)
- [ ] Rupee formatting with Indian digit grouping (₹1,00,000)
