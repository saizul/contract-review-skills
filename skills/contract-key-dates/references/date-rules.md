# Date rules and limits

## Formats read

| Input | Read as |
| --- | --- |
| `2026-01-15` | ISO date |
| `15 January 2026`, `15th day of January, 2026`, `15 Jan 2026` | day-month-year |
| `January 15, 2026` | month-day-year |
| `15/01/2026`, `15.01.2026` | day-first by default; `--monthfirst` for US style; impossible combinations are swapped |
| Bangla digits `১৫/০১/২০২৬` | converted to 15/01/2026 |

Durations: `30 days`, `thirty (30) days`, `10 business days`, `6 months`, `two (2) years`.

Amounts: `BDT 1,50,000`, `Tk. 50,000`, `৳ ৫,০০,০০০`, `2.5 crore Tk`, `5 lakh taka`, `USD 5,000`,
`$1,200`, `EUR 900`, `£300`, `INR 10,000`. South Asian grouping (1,50,000) is handled.

## Computations

- **Expiry** = effective date + first term-type duration (months or years) - 1 day.
  A 2-year term from 15 January 2026 ends on 14 January 2028.
- **Non-renewal deadline** = expiry - the notice period found in a sentence that mentions
  renewal. "At least 90 days prior to the end of the term" from 14 January 2028 is 16 October 2027.
- The effective date is the first date labelled effective/commencement, else the signature date.
  Override with `--effective` when the contract uses an event ("date of last signature").

## What the script cannot know

- Business-day calendars and public holidays (Bangladesh, bank holidays, etc.)
- Deemed-delivery rules in the notices clause (for example, email received next business day):
  send notice earlier than the computed deadline
- Later renewal terms (each renewal has its own notice deadline; re-run with the new start date)
- Dates in schedules or order forms that were not included in the file
- Whether "within 30 days of invoice" means receipt or issue date

Always recommend a reminder at least one or two weeks before each deadline.
