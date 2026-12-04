# Contributing to contract-review-skills

Thank you for helping! New checks, new skills, fixes, redacted fixtures and clearer docs are
all welcome. Comment on an issue before you start so nobody else picks the same one.

## Good first issues

1. defined_terms.py: recognise definitions written in bold without quotes
2. crossref_check.py: read Word list formats (letters, roman numerals, "Article I") from numbering.xml
3. risk_flags.py: `--side customer|supplier` to re-rank severities
4. risk_flags.py: data processing / GDPR checklist (`--type dpa`)
5. key_dates.py: business-day calendars (Bangladesh public holidays)
6. key_dates.py: Bangla month names (জানুয়ারি, ফেব্রুয়ারি, ...)
7. New skill: contract obligations tracker (see roadmap)
8. All scripts: optional PDF text input via `pdftotext` when it is installed

## Development setup

```bash
git clone https://github.com/saizul/contract-review-skills.git
cd contract-review-skills
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python tools/validate_skills.py
ruff check . && ruff format --check .
pytest
```

## Write a new skill

1. Copy `templates/skill/` to `skills/<your-skill>/` and rename it in the frontmatter.
2. Write the description with a clear "Use when ..." sentence.
3. Keep `SKILL.md` under 400 lines; move detail to `references/`.
4. Add the skill to `.claude-plugin/marketplace.json` and add tests for its script.

## Quality bar

- Scripts are read-only, offline and standard-library only.
- Findings say what is wrong, where, and how to fix it.
- No real contracts, names, prices or personal data in fixtures; use example.com companies.

## Pull request process

Run the validator, ruff and pytest locally, update `CHANGELOG.md` under *Unreleased*, and
describe what you tested in the PR.
