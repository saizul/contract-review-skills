# Defined terms: what the script looks for and how to fix it

## Definition styles recognised

| Style | Example |
| --- | --- |
| Definitions clause | `"Services" means the services in Schedule A.` |
| Variants of "means" | `shall mean`, `has the meaning given in`, `refers to`, `includes`, `is defined` |
| Parenthetical | `Example Ltd (the "Vendor")`, `(each a "Party" and together the "Parties")` |
| Curly quotes | `“Fees” means ...` (Word's smart quotes are handled) |

Plurals and singulars are linked: defining "Party" also covers "Parties", and
"Deliverable"/"Deliverables" are treated as one term.

## How "used but undefined" is detected

A capitalised phrase that follows a determiner (`the`, `this`, `such`, `any`, `each`, `its`...)
mid-sentence, for example "in accordance with the Service Levels", is treated as a defined-term
use. Headings, months, days, Section/Schedule words and all-caps text are ignored.

False positives to drop after reading the context:

- Names of laws, regulators and courts ("the Labour Act", "the High Court Division")
- Names of organisations, products and places
- Terms defined in another document the contract incorporates (use `--ignore`)

## Fix patterns

| Finding | Typical fix |
| --- | --- |
| Defined twice, same meaning | Delete the second definition |
| Defined twice, different meaning | Rename one ("Support Services") and update its uses |
| Used but undefined | Add a definition in clause 1, or write it in lower case if the ordinary meaning is fine |
| Defined but unused | Delete it; unused definitions suggest a clause was removed or a template was copied |
| Lower-case use of a defined term | Capitalise if the defined meaning is intended; otherwise rephrase to avoid confusion |

## Drafting conventions worth recommending

- One definitions clause (or one per schedule), in alphabetical order.
- Define a term once, use it consistently, and do not define terms you never use.
- Avoid putting obligations inside definitions ("Fees" means the fees, which the Client shall pay within 30 days).
- Defined terms in a schedule that the main body also uses should live in the main definitions clause.
