# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-05

### Added

- `contract-defined-terms`: finds definitions ("X" means..., (the "X")) and flags terms used but never defined, defined but unused, defined twice and inconsistent capitalisation
- `contract-crossref-check`: rebuilds the section outline (including Word auto-numbering) and flags missing sections, sub-items and schedules, duplicate numbers, gaps and unreferenced attachments
- `contract-risk-flags`: risk table with severity, excerpt and negotiation suggestion for indemnity, liability, auto-renewal, termination, unilateral changes, exclusivity, non-compete, IP, governing law, payment, late fees and confidentiality; missing-clause checklists for NDA, MSA, SaaS, employment and lease
- `contract-key-dates`: dates, durations, notice periods and amounts (BDT/Tk/Taka/৳, lakh/crore, Bangla digits, USD, EUR, GBP, INR); computed expiry and non-renewal deadlines; JSON, CSV and .ics export
- Reading of .docx files with the standard library only.
- Skill validator, plugin manifests, CI and release workflow.

[Unreleased]: https://github.com/saizul/contract-review-skills/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/saizul/contract-review-skills/releases/tag/v0.1.0
