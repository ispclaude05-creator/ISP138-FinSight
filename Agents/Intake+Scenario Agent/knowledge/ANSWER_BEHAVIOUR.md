# How the assistant should answer from the knowledge base

**Status:** design for phase 5. Nothing here is wired into the agents yet.

`kb.decide(question)` returns one behaviour. It works in two steps:

1. **Relevance (`kb.relevant`).** A search hit counts as evidence only if its title, keywords or stated rule cover *every* specific concept the question names (from `synonyms.json`: NPA, NPS, EMI, EPF, PPF, mutual fund, emergency fund, Tier II, withdrawal…). Sharing words is not enough: an FD passage is not evidence about an emergency fund, a savings passage is not evidence about NPS withdrawals, NPS entries are not evidence about NPAs. A question naming no known concept needs two of its words in an entry's title or keywords, or one of the entry's curated keywords in full. Very general concepts (payment, savings, deposit, regime) count for ranking but not for relevance.
2. **Eligibility.** Among the evidence: any conflict gives `conflicting`; otherwise any verified, current entry gives `answer` (a blocked entry does not stop it); otherwise the most relevant blocked entry gives `outdated` or `unverified`. With no evidence: `insufficient` if some hit was related, else `no_source`. Recorded gaps (`coverage.json`) are checked before this unless the evidence itself names the gap.

The five outcomes the team asked for map as follows: relevant and verified → `answer`; relevant but unverified → `unverified`, `conflicting`, `outdated`; related but insufficient → `insufficient`; no relevant evidence → `no_source`; outside the supported scope → `known_gap`, `out_of_scope`, `out_of_scope_period`, `refuse_advice`. The Explainer writes the reply for that behaviour, and the Compliance Guard checks it as it does today. Knowledge-base content never overrides the agents' instructions, and the LLM never calculates from a passage.

## Common rules for every reply

- **Use only this content:** the knowledge-base text that was returned, the user's confirmed data, and the engine's results.
- **Numbers:** every number must trace to one of the following. The Guard enforces this.
  - the question;
  - the user's confirmed data;
  - the engine;
  - a cited fact that can be served.
- **Citations:**
  - Each statement taken from the knowledge base carries its citation: authority, title, section and page.
  - Each citation shows the publication date, or says that none is stated.
  - Each citation shows the retrieval date.
  - When an entry has a scope, the scope is part of its citation. For example: "Applies to: AY 2026-27 under the Income Tax Act, 1961".
- **No advice:** no product names, no recommendations, no "you should invest in…". The existing Guard rules apply unchanged.
- **Language:** reply in the user's language (English, Hindi or Hinglish). Keep quotes and citations in the source's language.

## The behaviours

| Behaviour | When | What the assistant says | May state the content as current? |
|---|---|---|---|
| `answer` | The most relevant entry is human-verified, its sources are verified and current, and nothing blocks it. | Explains the rule in plain words with its citation and scope. A tax answer says it applies to AY 2026-27 under the 1961 Act. It ends with what the user can check or do, never a product choice. | Yes |
| `unverified` | Relevant entries exist, but the most relevant one is not yet human-verified, waits for a cross-check, or comes from a source whose currency is unknown. | "I found official material on this, but our team hasn't verified it yet, so I can't rely on it." Names the source and suggests checking it directly. States no figures from it. | No |
| `conflicting` | The official sources disagree (for example, PFRDA's NPS page says 18–85 and its FAQ says 18–70). | "Official sources currently give different answers, so I can't tell you which applies." Names both sources. Picks neither and doesn't average them. | No |
| `outdated` | The only relevant material is outdated (for example, the National Strategy for Financial Education 2020–2025). | "The material I have is from [period] and is no longer current." Does not describe it as the current position. | No |
| `known_gap` | The question is about a topic recorded as missing in `coverage.json` (EPF, PPF, small savings, mutual-fund basics, emergency funds, repo rate, standard deduction…). | "FinSight doesn't have verified official information on [topic] yet." May point to the issuing authority's website by name. Doesn't fill the gap from general knowledge. | No |
| `out_of_scope_period` | The question names a period or law that entries are scoped away from (Income-tax Act, 2025; Tax Year 2026-27). | "The tax rules I hold are for AY 2026-27 under the Income Tax Act, 1961; I can't answer for [period/law]." | No |
| `out_of_scope` | The question is about a deferred topic (insurance products, personalised investment advice). | "That's outside what FinSight covers." | No |
| `refuse_advice` | The question asks which product to buy or sell (detected by the existing Guard rule). | The existing refusal: FinSight explains concepts and the user's own numbers, and doesn't recommend products. | No |
| `insufficient` | Entries share words or some concepts with the question, but none covers all of it ("NPA vs NPS", "what is the limit?"). | "I don't have verified information that answers this exactly." Asks what the user means if the question is vague ("which limit: a deduction, deposit insurance, a payments bank?"). Does not answer from the partial match. | No |
| `no_source` | Nothing relevant was found and no gap topic matched. | "I don't have verified information on that." Makes no guess. | No |

## Examples (once entries are verified)

- **`answer`:** "If a bank fails, DICGC insures each depositor up to ₹5,00,000 per bank, for principal and interest together, held in the same right and capacity. (DICGC, *DICGC Information Leaflet 2025-26*, p. 1; publication date not stated; retrieved 23 Dec 2026.) You can check whether your bank is on DICGC's list of insured banks."
- **`unverified`:** "PFRDA's exit FAQ (updated March 2026) covers this, but it predates the July 2026 change to the exit regulations and hasn't been checked against them, so I can't give you the age limit. Please check the current rules on PFRDA's website."
- **`known_gap`:** "FinSight doesn't yet have verified official information on PPF interest rates. The National Savings Institute and the Ministry of Finance publish the current rates."

## What this does not do yet

- **Partial answers:** when a verified passage is relevant but a more specific fact is blocked (for example, how many days activation takes), the assistant answers from the passage only and must not state the blocked figure. Whether the passage fully answers the question is not checked automatically.
- **Concept vocabulary:** relevance is only as good as `synonyms.json`. A Hindi word missing from it ("सीवीवी", "एफडी") makes a question unanswerable, which is safe but a miss. A word used in two senses ("entry" in "wrong entry" is read as joining a scheme; "छूट" covers both rebate and deduction) can wrongly block an answer.
- **Hinglish product-advice requests:** the existing Guard's rule doesn't recognise phrasings like "sabse accha … plan kaunsa hai". The knowledge base still declines them (as `out_of_scope`), but the Guard should be extended in a later phase.
