---
name: contract-crossref-check
description: Check the numbering and internal cross-references of a contract (.txt, .md or .docx, including Word auto-numbering) with a script that builds the section outline and flags references to sections, clauses, sub-items or schedules, exhibits, annexes and appendices that do not exist, duplicate section numbers, numbering gaps and attachments that are never referenced. Use when the user asks to check cross-references, renumbered a draft, deleted or moved clauses, merged templates, or wants a final proofreading pass before sending or signing an agreement. Not legal advice.
license: MIT
compatibility: Python 3.8+ standard library only. Offline and read-only. Reads .docx without Microsoft Word.
metadata:
  author: Saizul Amin
  version: "0.1.0"
---

# Contract cross-reference check

Every time a clause is added, deleted or moved, references like "subject to Section 9.2" can
silently point to the wrong place, or nowhere. A broken reference can remove a cap on
liability or a carve-out. This skill rebuilds the outline and checks every reference.

This is a drafting-quality check, not legal advice. Recommend a lawyer review before signing.

Paths below are relative to this skill's folder (in Claude Code: `${CLAUDE_SKILL_DIR}`).

## When to use

- "Check the cross-references", "did renumbering break anything?"
- A draft that went through several redlines, or clauses pasted from other templates
- Before converting a Word draft to the final signing version

## When not to use

- Definitions and capitalised terms: `contract-defined-terms`
- Whether a clause is risky or unfair: `contract-risk-flags`

## Workflow

1. **Get the file**, preferably .docx (Word auto-numbering is reconstructed from the list
   levels) or a text export with visible numbers. See the formats in
   [references/numbering-conventions.md](references/numbering-conventions.md).
2. **Run the check (read-only).**
   ```bash
   python3 scripts/crossref_check.py contract.docx --outline
   python3 scripts/crossref_check.py contract.docx --json
   ```
3. **Check the outline first.** If `--outline` does not match the document's real numbering
   (for example custom Word list formats like "Article I"), say so and verify the findings by
   reading those clauses instead of trusting them blindly.
4. **Triage.**
   - `missing-section` / `missing-attachment` (high): find what the reference was meant to
     point to (often the clause that moved after renumbering) and propose the correction.
   - `duplicate-number` (high) and `numbering-gap` (medium): propose a renumbering and list
     every reference that must change with it.
   - `unreferenced-attachment` (low): suggest adding an incorporation sentence ("Schedule B
     forms part of this Agreement").
5. **Propose edits** as a table (line, current reference, corrected reference) and wait for the
   user to confirm before changing any file. Re-run to confirm zero findings.

## Output

```text
32 sections, 2 attachments, 5 findings
HIGH   line 22: refers to Section 9.2, which does not exist (9.1 then 9.3): likely meant 9.3 Notices
HIGH   line 12: refers to Schedule C, which is not attached
HIGH   section 3.4 numbered twice (lines 23, 24): renumber to 3.3 and 3.4
Not legal advice; have a lawyer review the final draft.
```
