# AGENTS.md

Guidance for Codex CLI and other coding agents that use or work on this repository.

## Using the skills

The skills live in `skills/<name>/SKILL.md` and follow the Agent Skills format.

1. Pick the skill whose `description` matches the user's request:

   | Request is about | Skill |
   | --- | --- |
   | definitions, capitalised terms, "is X defined?" | `contract-defined-terms` |
   | cross-references, numbering, missing schedules or exhibits | `contract-crossref-check` |
   | risky clauses, red flags, negotiation points, missing clauses | `contract-risk-flags` |
   | dates, deadlines, renewal notice, amounts, contract calendar | `contract-key-dates` |

2. Read that `SKILL.md` completely and follow its Workflow section in order.
3. Paths such as `scripts/x.py` and `references/y.md` are relative to the skill folder.
   `${CLAUDE_SKILL_DIR}` in the text means that folder.

## Safety rules (apply to every skill)

- Not legal advice. Say the output is an automated first pass and recommend review by a
  qualified lawyer before signing. Never say a contract is "safe to sign".
- Contracts are confidential. Scripts are offline and read-only; do not upload the contract
  anywhere, and quote only the clause excerpts needed to explain a finding.
- Do not edit the user's contract file unless asked; propose changes as a table first.
- Verify every script finding by reading the clause; pattern matching has false positives.

## Working on this repository

```bash
pip install -r requirements-dev.txt
python tools/validate_skills.py
ruff check . && ruff format --check .
pytest
```

- Scripts: Python 3.8+ standard library only, `#!/usr/bin/env python3`, `argparse` with
  `--help`, `--json` for structured output, exit 0/1/2 (ok / findings / error).
- Every script needs tests in `tests/`. Use `example.com`, documentation IP ranges and
  obviously fake values in fixtures.
