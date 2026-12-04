---
name: contract-defined-terms
description: Audit the defined terms in a contract or legal agreement (.txt, .md or .docx) with a script that finds every definition ("X" means..., (the "X")), then flags capitalised terms used but never defined, terms defined but never used, terms defined twice with different meanings, and inconsistent capitalisation that can change the meaning. Use when the user asks to proofread, clean up or check the definitions of a contract, NDA, MSA, SaaS terms, employment or lease agreement, mentions undefined terms, or wants a final consistency pass before sending a draft. Not legal advice.
license: MIT
compatibility: Python 3.8+ standard library only. Offline and read-only. Reads .docx without Microsoft Word.
metadata:
  author: Saizul Amin
  version: "0.1.0"
---

# Contract defined terms

Defined terms carry the meaning of a contract. A term used but never defined, defined twice,
or written in lower case in one clause creates the ambiguity that disputes are made of. This
skill finds those problems mechanically so the reviewer can spend time on substance.

This is a drafting-quality check, not legal advice. Tell the user to have a qualified lawyer
review the contract before signing.

Paths below are relative to this skill's folder (in Claude Code: `${CLAUDE_SKILL_DIR}`).

## When to use

- "Check the definitions in this agreement", "are all capitalised terms defined?"
- A final proofreading pass on a contract draft or a redline
- Merging clauses from several templates (duplicate or orphan definitions are likely)

## When not to use

- Broken section or schedule references: `contract-crossref-check`
- Commercial or legal risk in the clauses: `contract-risk-flags`
- Dates, deadlines and amounts: `contract-key-dates`

## Workflow

1. **Get the file.** Ask for the contract as .docx, .txt or .md. For PDF, ask the user for the
   Word or text version (copying text from a PDF works too). Do not paste the whole contract
   back into the chat.
2. **Run the check (read-only).**
   ```bash
   python3 scripts/defined_terms.py contract.docx
   python3 scripts/defined_terms.py contract.docx --list --json
   ```
   `--ignore "Business Day"` skips terms the user knows are defined elsewhere (for example in
   a master agreement). `--min-severity medium` hides capitalisation notes.
3. **Triage the findings** with [references/defined-terms-guide.md](references/defined-terms-guide.md):
   - `defined-twice` (high): read both definitions; if meanings differ, rename one.
   - `used-undefined` (high/medium): confirm it is meant as a defined term. Proper names of
     laws, organisations and places are false positives; drop them.
   - `defined-unused` (medium): delete, or use it where the concept appears.
   - `inconsistent-capitalisation` (low): decide clause by clause whether the defined meaning
     is intended.
4. **Propose edits** as a short table (clause, current text, suggested text). Do not rewrite the
   contract file unless the user asks; when asked, change only the listed words.
5. **Re-run** the script on the revised draft and confirm the findings are gone.

## Output

```text
Defined terms: 10 found, 9 findings
HIGH   "Services" defined twice (lines 7, 12): the second definition points to Schedule C
HIGH   "Effective Date" used but never defined: add to clause 1
MEDIUM "Affiliate" defined but never used: delete 1.5
LOW    "services" in lower case 3 times (3.1, ...): capitalise where the defined meaning is meant
Not legal advice; have a lawyer review the final draft.
```
