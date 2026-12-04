# contract-review-skills

[![CI](https://github.com/saizul/contract-review-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/saizul/contract-review-skills/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/saizul/contract-review-skills?sort=semver)](https://github.com/saizul/contract-review-skills/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Stars](https://img.shields.io/github/stars/saizul/contract-review-skills?style=social)](https://github.com/saizul/contract-review-skills/stargazers)

**Agent Skills that give Claude Code and Codex a repeatable first pass over any contract: proofread definitions and cross-references, flag risky clauses with negotiation points, list missing clauses, and turn deadlines into a calendar.**

Founders, freelancers, agencies, HR and procurement teams sign NDAs, service agreements,
SaaS terms, offer letters and leases every week, usually without a lawyer reading every
draft. These four skills catch the mechanical problems and the classic traps before the
contract goes to a lawyer or gets signed: an uncapped liability, a 90-day auto-renewal
notice window, a non-compete with no end date, a reference to a schedule that was never
attached.

- **Deterministic checks.** Each skill ships a standard-library-only Python script that reads
  `.docx`, `.txt` or `.md` (Word auto-numbering included, no Microsoft Word needed) and reports
  findings as text or JSON, with CI-friendly exit codes.
- **Private by default.** Scripts are offline and read-only. Nothing is uploaded anywhere; the
  contract stays on your machine.
- **Built for Bangladesh and beyond.** Amounts in BDT, Tk, Taka and ৳, lakh and crore, Bangla
  digits, day-first dates, plus USD, EUR, GBP and INR.
- **Tested.** 80+ unit tests on Python 3.11-3.13 in CI, plus a validator for the skill format
  and the plugin manifests.

> **Not legal advice.** These skills produce an automated first pass for a human reviewer.
> Have a qualified lawyer in the relevant jurisdiction review any contract before you sign it.

## Skills

| Skill | What it does | Try asking |
| --- | --- | --- |
| [contract-defined-terms](skills/contract-defined-terms/SKILL.md) | Finds every definition and flags terms used but never defined, defined but unused, defined twice, and inconsistent capitalisation | "Are all the capitalised terms in this MSA defined?" |
| [contract-crossref-check](skills/contract-crossref-check/SKILL.md) | Rebuilds the section outline and flags references to missing sections, sub-items and schedules, duplicate numbers, gaps and unreferenced attachments | "I deleted clause 4, did anything break?" |
| [contract-risk-flags](skills/contract-risk-flags/SKILL.md) | Risk table with severity, excerpt and negotiation suggestion for indemnity, liability caps, auto-renewal, termination, unilateral changes, exclusivity, non-compete, IP, governing law, payment, late fees, confidentiality; missing-clause checklist for NDA, MSA, SaaS, employment and lease | "What should I push back on in this vendor contract?" |
| [contract-key-dates](skills/contract-key-dates/SKILL.md) | Extracts dates, durations, notice periods and amounts; computes expiry and the last day to cancel an auto-renewal; exports JSON, CSV and .ics with reminders | "When is the last day to cancel this and add it to my calendar" |

## Examples

```bash
# Definitions: duplicates, unused, undefined, capitalisation
python3 skills/contract-defined-terms/scripts/defined_terms.py contract.docx --list

# Cross-references and numbering
python3 skills/contract-crossref-check/scripts/crossref_check.py contract.docx --outline

# Risk table and missing clauses (Markdown, or --json)
python3 skills/contract-risk-flags/scripts/risk_flags.py contract.docx --type saas --min-severity medium

# Key dates to a calendar with reminders 30 days ahead
python3 skills/contract-key-dates/scripts/key_dates.py contract.docx --ics contract.ics --title "Acme MSA" --remind-days 30
```

Sample risk table (from `tests/fixtures/msa-messy.txt`):

```text
| # | Section | Severity | Issue |
| 1 | 2.2 | HIGH | auto-renewal: non-renewal notice needed 90 days before term end |
| 2 | 4.2 | HIGH | late-fees: late interest 2% per month (~24% a year) |
| 3 | 5.1 | HIGH | ip-assignment: no carve-out for pre-existing IP; not conditional on payment |
| 4 | 7.1 | HIGH | indemnity: one-sided indemnity by Vendor; broad wording ('any and all') |
| 5 | 7.2 | HIGH | limitation-of-liability: uncapped liability |
| 6 | 8.2 | HIGH | non-compete: about 24 months |
Missing standard clauses: entire agreement, severability, warranties, force majeure, ...
```

Sample key dates:

```text
effective date: 2026-01-15
  2027-10-16  non-renewal notice deadline (computed)  (expiry 2028-01-14 - ninety (90) days)
  2028-01-14  expiry (computed)  (start 2026-01-15 + two (2) years - 1 day)
  amount   150,000.00 BDT  line 28: BDT 1,50,000
```

## Install

### Claude Code: plugin marketplace (recommended)

```text
/plugin marketplace add saizul/contract-review-skills
/plugin install contract-review-skills@contract-review-skills
```

Plugin skills are namespaced, e.g. `/contract-review-skills:contract-risk-flags`. Claude also picks them up when your
request matches a skill's description.

### Claude Code: copy the skills

```bash
git clone https://github.com/saizul/contract-review-skills.git
mkdir -p ~/.claude/skills && cp -r contract-review-skills/skills/* ~/.claude/skills/
```

Each release has one zip per skill and an all-skills zip under
[Releases](https://github.com/saizul/contract-review-skills/releases).

### Codex CLI

```bash
git clone https://github.com/saizul/contract-review-skills.git
mkdir -p ~/.agents/skills && cp -r contract-review-skills/skills/* ~/.agents/skills/
```

[AGENTS.md](AGENTS.md) explains how Codex and other agents should use these skills.

### Any other agent

The skills follow the open [Agent Skills format](https://agentskills.io/specification): a
folder with `SKILL.md`, `scripts/` and `references/`. Every script also works on its own
with `--help`.

## How skills work

At startup the agent loads only each skill's `name` and `description`. When a request
matches, it reads that `SKILL.md` and follows its workflow; `references/` is read only when
a step points to it. Scripts run as normal commands, so their output is exact and repeatable.

## FAQ

**Is this a replacement for a lawyer?**
No. It is a checklist that never gets tired: it finds mechanical errors and common risk
patterns so the human review (yours or your lawyer's) can focus on the deal.

**Does my contract leave my computer?**
The scripts are offline and read-only. Your agent reads the findings; avoid pasting whole
confidential contracts into chats you do not control.

**What about PDF contracts?**
Use the Word original, or export or copy the PDF text to a `.txt` file. Scanned PDFs need OCR first.

**Which jurisdictions?**
The patterns are jurisdiction-neutral English contract drafting. Checklists mention
Bangladesh specifics (Labour Act minimums, lease registration) where they commonly matter;
enforceability always depends on local law.

## Roadmap

Ideas for new skills and checks (good first contributions):

- `contract-obligations-tracker` - who must do what, by when, as a task list
- `contract-redline-summary` - summarise changes between two drafts
- `contract-bangla` - Bangla-language clause patterns and dates
- `dpa-review` - data processing agreement checklist (GDPR and similar laws)
- `contract-playbook` - compare a contract against your own fallback positions

## Contributing

New checks, redacted sample clauses and fixes are welcome. See
[CONTRIBUTING.md](CONTRIBUTING.md):

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python tools/validate_skills.py && ruff check . && ruff format --check . && pytest
```

Please follow the [Code of Conduct](CODE_OF_CONDUCT.md) and report security issues privately
as described in [SECURITY.md](SECURITY.md). Microsoft Word is a trademark of its owner; this project is independent.

## License

[MIT](LICENSE) (c) Saizul Amin
