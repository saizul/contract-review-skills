# Risk catalogue

Severity in the script: **high** = can create large or open-ended exposure, **medium** =
commercially important, negotiate, **low** = worth tidying, **info** = recorded for the summary.
Always re-rank from the user's side of the contract.

| Category | What triggers it | Why it matters | Typical fallback position |
| --- | --- | --- | --- |
| indemnity | "indemnify", "hold harmless" | Pays the other side's losses, often outside the liability cap | Mutual; third-party claims only; caused by breach/negligence/IP infringement; subject to cap; notice and control of defence |
| limitation-of-liability | "unlimited", no cap found (MSA/SaaS) | Unlimited exposure for one mistake | Cap at fees paid in the last 12 months (or a fixed amount); carve-outs limited to fraud, wilful misconduct, confidentiality |
| consequential-loss | "indirect", "consequential", "loss of profit" | Can exclude the losses that actually occur | Mutual exclusion; keep direct losses like data restoration costs recoverable |
| auto-renewal | "automatically renew", "successive periods" | Missed notice window locks in another term | 30 days notice; reminder from supplier; terminate for convenience in renewal terms |
| termination-for-convenience | "may terminate at any time / for convenience" | One side can walk away after you invested | Mutual right; notice; payment for work done and committed costs |
| unilateral-amendment | "may modify ... at any time / by posting" | Prices or terms change without consent | Changes need written agreement, or notice plus right to exit |
| exclusivity | "exclusive", "sole supplier" | Blocks other business | Narrow scope and territory, time limit, minimum performance |
| non-compete | "non-compete", "shall not compete" | Restricts future work; enforceability varies by country | Specific activity, territory, 6-12 months, paid where required |
| non-solicitation | "solicit" | Limits hiring | 12 months, only people you worked with, general job adverts excluded |
| ip-assignment | "hereby assigns", "work made for hire" | Supplier may lose its own tools and know-how | Pre-existing/background IP excluded and licensed; assignment on full payment |
| governing-law | "governed by", "jurisdiction", "arbitration" | Cost and practicality of enforcing | Home law and courts, or neutral arbitration with a convenient seat |
| payment-terms | "within N days", "net N" | Cash flow | 15-30 days for suppliers; clock starts on valid invoice for buyers |
| late-fees | "interest at X% per month/annum" | 2% a month is 24% a year | Lower rate, grace period, no interest on disputed amounts |
| confidentiality-term | "in perpetuity", "indefinitely" | Endless obligation, hard to comply | 2-5 years after termination; trade secrets while secret |
| liquidated-damages | "liquidated damages", "penalty" | Fixed payments regardless of actual loss | Cap, sole remedy, genuine pre-estimate |
| personal-guarantee | "personally guarantee" | Directors' personal assets at risk | Remove, or cap in amount and time |
| rights-waiver | "waive jury trial", "class action waiver" | Gives up procedural rights | Check enforceability; accept knowingly |
| sole-discretion | "sole discretion" | Decisions cannot be challenged | "Reasonable discretion" or objective criteria |

## Limits of pattern matching

- It cannot tell who benefits from a clause without knowing the user's side.
- A cap may exist in a different clause than the indemnity; the script notes "not tied to the
  liability cap" when the indemnity clause does not mention it. Check the cap clause.
- Definitions can change everything ("Losses" defined to include indirect loss).
- Schedules, order forms and policies incorporated by reference are often where the real
  terms are (price increases, SLAs, data processing). Ask for them.
