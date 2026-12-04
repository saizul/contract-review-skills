---
name: contract-key-dates
description: Extract the dates, durations, notice periods and money amounts from a contract (.txt, .md or .docx) with a script that labels each date (effective, expiry, renewal, payment, delivery, signature), classifies durations (term, notice, renewal, payment, restriction, survival), computes the expiry date and the last day to send a non-renewal notice, reads amounts in BDT/Tk/Taka/৳ with lakh and crore and Bangla digits as well as USD, EUR, GBP and INR, and exports JSON, CSV or an .ics calendar with reminders. Use when the user asks for a contract summary of key dates, renewal or notice deadlines, a contract calendar or tracker, an obligations or payment schedule, or wants to avoid missing an auto-renewal. Not legal advice.
license: MIT
compatibility: Python 3.8+ standard library only. Offline; writes only the CSV or .ics file named on the command line.
metadata:
  author: Saizul Amin
  version: "0.1.0"
---

# Contract key dates

Missed notice windows are one of the most expensive contract mistakes: an auto-renewal with
90 days notice means the real deadline is three months before the end date. This skill
turns a contract into a dated list and a calendar file the user can import.

Extraction is automated. Ask the user to verify each date against the signed copy, and to have
a lawyer confirm how notice periods are counted (business days, deemed delivery) when it matters.
Not legal advice.

Paths below are relative to this skill's folder (in Claude Code: `${CLAUDE_SKILL_DIR}`).

## When to use

- "When does this contract end?", "what is the last day to cancel?"
- "Put the contract deadlines in my calendar", "make a contract tracker row"
- Building a register of many contracts (run once per file, combine the CSVs)

## When not to use

- Judging whether a renewal or payment term is fair: `contract-risk-flags`
- Proofreading: `contract-defined-terms`, `contract-crossref-check`

## Workflow

1. **Get the signed version** if possible (the effective date is often filled in at signing).
2. **Run the extraction.**
   ```bash
   python3 scripts/key_dates.py contract.docx
   python3 scripts/key_dates.py contract.docx --json
   python3 scripts/key_dates.py contract.docx --ics contract.ics --title "Acme MSA" --remind-days 30
   python3 scripts/key_dates.py contract.docx --csv dates.csv
   ```
   Numeric dates are read day-first (03/04/2026 = 3 April). Use `--monthfirst` for US contracts.
   If the effective date is defined by an event ("the date of last signature"), ask the user for
   it and pass `--effective 2026-01-15`.
3. **Check the computed deadlines.** Expiry = effective date + initial term - 1 day; the
   non-renewal deadline = expiry - notice period. Read [references/date-rules.md](references/date-rules.md)
   for counting conventions and what the script cannot know (business days, deemed receipt,
   renewal terms after the first).
4. **Present** a short timeline (date, what happens, clause), the amounts with currency, and
   the recommended reminder date (a week or two before each deadline).
5. **Offer the .ics file** for Google Calendar, Outlook or Apple Calendar import. Only write
   files the user asked for.

## Output

```text
Effective 2026-01-15 (clause: preamble)
2027-10-16  last day to send non-renewal notice (90 days before expiry, clause 2.2)
2028-01-14  initial term ends (2 years, clause 2.1); renews for 1 year unless notice given
Amounts: BDT 150,000 per month + VAT (4.1); USD 5,000 setup fee due 2026-02-01 (4.3)
Verify against the signed contract; not legal advice.
```
