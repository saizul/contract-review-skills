---
name: contract-risk-flags
description: First-pass risk review of a contract (.txt, .md or .docx) with a script that classifies clauses and outputs a risk table with severity, clause excerpt and a negotiation suggestion for one-sided or uncapped indemnities, unlimited liability, auto-renewal with long notice windows, termination for convenience, unilateral price or terms changes, exclusivity, non-compete and non-solicit, IP assignment without carve-outs, governing law and forum, long payment terms, high late-payment interest, perpetual confidentiality, liquidated damages and personal guarantees, plus a missing-clause checklist for NDA, MSA/services, SaaS, employment and lease agreements. Use when the user asks to review, red-flag or summarise the risks in a contract, wants negotiation points, or asks what is missing from an agreement before signing. Not legal advice.
license: MIT
compatibility: Python 3.8+ standard library only. Offline and read-only. Reads .docx without Microsoft Word.
metadata:
  author: Saizul Amin
  version: "0.1.0"
---

# Contract risk flags

A structured first pass over a contract: which clauses deserve attention, how serious they
look, and what to ask for in negotiation. The script is deterministic pattern matching; your
job is to read each flagged clause, confirm or dismiss it, and explain it in plain language
from the user's side of the deal.

**Not legal advice.** Always say this is an automated first pass and that a qualified lawyer
in the relevant jurisdiction should review the contract before it is signed. Never tell the
user a contract is "safe to sign".

Paths below are relative to this skill's folder (in Claude Code: `${CLAUDE_SKILL_DIR}`).

## When to use

- "Review this contract", "what are the red flags?", "what should I push back on?"
- "Is anything missing from this NDA / service agreement / SaaS terms / lease / offer letter?"
- Preparing a negotiation list or a summary for a manager

## When not to use

- Proofreading definitions: `contract-defined-terms`; broken references: `contract-crossref-check`
- Building a deadline calendar: `contract-key-dates`
- Questions that need a legal opinion (enforceability in a specific court, litigation strategy):
  recommend a lawyer

## Workflow

1. **Ask two questions first:** which side is the user on (customer/supplier, employer/employee,
   landlord/tenant), and what type of contract it is if not obvious. Severity in the script
   is written from the side that carries the obligation; re-rank from the user's side.
2. **Run the script (read-only).**
   ```bash
   python3 scripts/risk_flags.py contract.docx
   python3 scripts/risk_flags.py contract.docx --type saas --json
   python3 scripts/risk_flags.py contract.docx --min-severity medium
   ```
3. **Verify each flag** by reading the full clause. Drop false positives (for example
   "exclusive jurisdiction" is not an exclusivity commitment). Look for issues the patterns
   cannot see: definitions that change a clause's meaning, caps that exclude the very risk,
   obligations hidden in schedules. Use [references/risk-catalogue.md](references/risk-catalogue.md)
   for what each category means and typical fallbacks.
4. **Check the missing-clause list** against [references/clause-checklists.md](references/clause-checklists.md);
   a clause may exist under an unusual heading, so search before reporting it missing.
5. **Report** as a table ordered by severity from the user's side, then the missing clauses,
   then 3-5 negotiation priorities. Quote at most one or two sentences of a clause.
6. **Offer next steps:** suggested redline wording for the top items (marked as a draft for
   lawyer review), and `contract-key-dates` for renewal and notice deadlines.

## Output

```text
Contract type: MSA (you are the Vendor)
| # | Clause | Severity | Issue | Ask for |
| 1 | 7.2 | HIGH | Liability unlimited | Cap at 12 months' fees; carve-outs for fraud only |
| 2 | 7.1 | HIGH | One-sided indemnity, "any and all claims" | Third-party claims only, mutual, under the cap |
| 3 | 2.2 | HIGH | Auto-renews; 90 days notice to exit | 30 days notice, renewal reminder |
Missing: limitation of liability, force majeure, entire agreement, severability
Automated first pass, not legal advice. Have a qualified lawyer review before signing.
```
