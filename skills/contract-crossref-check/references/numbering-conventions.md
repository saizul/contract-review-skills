# Numbering and reference formats

## Headings recognised

| Format | Example |
| --- | --- |
| Decimal | `1.`, `1.1`, `12.3.4` at the start of a line, followed by a capital letter or quote |
| With a word | `Section 4`, `Clause 7.2`, `ARTICLE 3` |
| Markdown | `## 4. Fees` |
| Sub-items | `(a)`, `(b)`, `(i)`, `(ii)` at the start of a line, attached to the last numbered section |
| Attachments | `SCHEDULE A`, `Exhibit 2`, `Annex B`, `Appendix III`, `Attachment 1`, `Annexure A` as a heading line |

Word auto-numbering: in .docx files the number is not stored in the text. The script rebuilds
it from the list id and level (`1.`, `1.1`, `1.1.1`). Custom formats (letters, roman numerals,
"Article I") are rendered as decimals; compare `--outline` with the document.

## References recognised

- `Section 5`, `section 5.2(a)`, `Clauses 3.1 and 3.4`, `Sections 4.1 to 4.3`, `§ 7`
- `Schedule A`, `Schedules A and B`, `Exhibit 2`, `Annex C`, `Appendix II`

A reference to a top-level number (`Section 4`) is valid if any `4.x` exists.

## Common causes of broken references

1. A clause was deleted and everything below was renumbered, but plain-text references were not.
2. Clauses were pasted from another template with its own numbering.
3. A schedule was dropped from the final pack, or renamed from "Annex" to "Schedule".
4. Word cross-reference fields were not updated (select all, then F9 in Word).

## Recommended practice

- Use Word cross-reference fields, not typed numbers, for internal references.
- Mark deleted clauses "[Intentionally left blank]" late in negotiation to avoid renumbering.
- Every schedule should be referred to from an operative clause that says it forms part of the agreement.
