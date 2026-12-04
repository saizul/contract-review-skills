#!/usr/bin/env python3
"""Extract contract dates, durations, notice periods, renewal deadlines and amounts to JSON, CSV or .ics.

Understands BDT/Tk/Taka/৳, lakh/crore and Bangla digits as well as USD, EUR, GBP and INR.
Reads .txt, .md or .docx (standard library only, offline, read-only; writes only the --ics/--csv file you name).
Exit codes: 0 = ok, 1 = nothing found, 2 = error.
"""

from __future__ import annotations

import argparse
import calendar
import csv
import datetime as dt
import io
import json
import re
import sys
import zipfile
from xml.etree import ElementTree as ET

# --------------------------------------------------------------------------- reading

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def read_docx(path: str) -> str:
    """Return the text of a .docx, one paragraph per line, with Word list numbers rendered as 1., 1.1."""
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml")
    if b"<!DOCTYPE" in xml[:2000].upper():
        raise ValueError("refusing a .docx with a DOCTYPE (possible XML entity attack)")
    root = ET.fromstring(xml)
    counters: dict[str, list[int]] = {}
    lines = []
    for p in root.iter(W + "p"):
        parts = []
        for el in p.iter():
            if el.tag == W + "t":
                parts.append(el.text or "")
            elif el.tag == W + "tab":
                parts.append("\t")
            elif el.tag in (W + "br", W + "cr"):
                parts.append("\n")
        text = "".join(parts)
        num = p.find(f"{W}pPr/{W}numPr")
        if num is not None and text.strip():
            num_id_el, lvl_el = num.find(W + "numId"), num.find(W + "ilvl")
            num_id = num_id_el.get(W + "val") if num_id_el is not None else "0"
            lvl = int(lvl_el.get(W + "val")) if lvl_el is not None else 0
            if num_id != "0":
                c = counters.setdefault(num_id, [0] * 9)
                c[lvl] += 1
                for deeper in range(lvl + 1, 9):
                    c[deeper] = 0
                label = ".".join(str(n) for n in c[: lvl + 1] if n)
                text = f"{label}{'.' if lvl == 0 else ''} {text}"
        lines.append(text)
    return "\n".join(lines)


def read_document(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    if path.lower().endswith(".docx"):
        return read_docx(path)
    with open(path, encoding="utf-8-sig") as fh:
        return fh.read()


# --------------------------------------------------------------------------- dates

BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
MONTHS.update({m.lower(): i for i, m in enumerate(calendar.month_abbr) if m})
MONTHS["sept"] = 9
MON = r"(?:" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\.?"
ORD = r"(?:st|nd|rd|th)?"
DATE_PATTERNS = [
    ("iso", re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")),
    ("dmy_text", re.compile(rf"\b(\d{{1,2}}){ORD}\s+(?:day\s+of\s+)?({MON}),?\s+(\d{{4}})\b", re.I)),
    ("mdy_text", re.compile(rf"\b({MON})\s+(\d{{1,2}}){ORD},?\s+(\d{{4}})\b", re.I)),
    ("numeric", re.compile(r"\b(\d{1,2})[/.](\d{1,2})[/.](\d{4})\b")),
]
LABELS = [
    ("effective", r"effective|commence|commencement|start(?:s|ing)?\s+on|begin"),
    ("expiry", r"expir|end\s+on|ends\s+on|until|terminat\w+\s+on|valid\s+(?:up\s*)?to"),
    ("renewal", r"renew"),
    ("payment", r"pay|invoice|due|instal"),
    ("delivery", r"deliver|complet|milestone|go-?live|deadline"),
    ("signature", r"dated|made\s+on|entered\s+into|signed|executed|this\s+\w+\s+day"),
]


def sentences(text: str) -> list[tuple[int, str]]:
    """Split into (line, sentence) pairs."""
    out = []
    for ln, line in enumerate(text.splitlines(), 1):
        for s in re.split(r"(?<=[.;])\s+(?=[A-Z(])", line):
            if s.strip():
                out.append((ln, s.strip()))
    return out


def parse_dates(sentence: str, monthfirst: bool = False) -> list[tuple[dt.date, str]]:
    found = []
    taken: list[tuple[int, int]] = []
    s = sentence.translate(BN_DIGITS)
    for kind, rx in DATE_PATTERNS:
        for m in rx.finditer(s):
            if any(a <= m.start() < b for a, b in taken):
                continue
            try:
                if kind == "iso":
                    d = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                elif kind == "dmy_text":
                    d = dt.date(int(m.group(3)), MONTHS[m.group(2).lower().rstrip(".")], int(m.group(1)))
                elif kind == "mdy_text":
                    d = dt.date(int(m.group(3)), MONTHS[m.group(1).lower().rstrip(".")], int(m.group(2)))
                else:
                    a, b = int(m.group(1)), int(m.group(2))
                    day, mon = (b, a) if monthfirst else (a, b)
                    if mon > 12 and day <= 12:
                        day, mon = mon, day
                    d = dt.date(int(m.group(3)), mon, day)
            except (ValueError, KeyError):
                continue
            taken.append(m.span())
            found.append((d, m.group(0)))
    return found


def label_for(sentence: str) -> str:
    for name, pat in LABELS:
        if re.search(pat, sentence, re.I):
            return name
    return "other"


# --------------------------------------------------------------------------- durations

NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "fourteen": 14,
    "fifteen": 15,
    "eighteen": 18,
    "twenty": 20,
    "twenty-four": 24,
    "thirty": 30,
    "forty-five": 45,
    "sixty": 60,
    "ninety": 90,
    "one hundred twenty": 120,
    "one hundred and twenty": 120,
    "one hundred eighty": 180,
    "one hundred and eighty": 180,
}
NUM_WORD_RE = "|".join(sorted((re.escape(k) for k in NUMBER_WORDS), key=len, reverse=True))
DUR_RE = re.compile(
    rf"(?:(\d{{1,4}})|({NUM_WORD_RE})(?:\s*\((\d{{1,4}})\))?)\s*(calendar\s+|business\s+|working\s+)?"
    r"(day|week|month|year)s?\b",
    re.I,
)


def parse_durations(sentence: str) -> list[dict]:
    out = []
    s = sentence.translate(BN_DIGITS)
    for m in DUR_RE.finditer(s):
        n = int(m.group(1) or m.group(3) or NUMBER_WORDS[m.group(2).lower()])
        unit = m.group(5).lower()
        business = bool(m.group(4) and m.group(4).strip().lower() in ("business", "working"))
        window = s[max(0, m.start() - 70) : m.end() + 25]
        out.append(
            {
                "value": n,
                "unit": unit,
                "business_days": business,
                "text": m.group(0),
                "kind": "restriction" if re.search(r"compet|solicit", s, re.I) else duration_kind(window),
            }
        )
    return out


def duration_kind(window: str) -> str:
    """Classify a duration by the words around it (about 70 characters before, 25 after)."""
    checks = [
        ("notice-period", r"notice"),
        ("restriction", r"compet|solicit"),
        ("renewal-term", r"renew"),
        ("payment-period", r"\bpay|invoice"),
        ("survival", r"surviv|confidential"),
        ("warranty", r"warrant"),
        ("term", r"\bterm\b|period\s+of|remains?\s+in\s+(?:force|effect)|continue"),
    ]
    for name, pat in checks:
        if re.search(pat, window, re.I):
            return name
    return "other"


def add_duration(d: dt.date, value: int, unit: str) -> dt.date:
    if unit == "day":
        return d + dt.timedelta(days=value)
    if unit == "week":
        return d + dt.timedelta(weeks=value)
    months = value * (12 if unit == "year" else 1)
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    return dt.date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def sub_duration(d: dt.date, value: int, unit: str) -> dt.date:
    if unit in ("day", "week"):
        return d - dt.timedelta(days=value * (7 if unit == "week" else 1))
    months = value * (12 if unit == "year" else 1)
    y, m = divmod(d.month - 1 - months, 12)
    year, month = d.year + y, m + 1
    return dt.date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


# --------------------------------------------------------------------------- money

CUR = {
    "bdt": "BDT",
    "tk": "BDT",
    "tk.": "BDT",
    "taka": "BDT",
    "\u09f3": "BDT",
    "usd": "USD",
    "us$": "USD",
    "$": "USD",
    "dollars": "USD",
    "eur": "EUR",
    "\u20ac": "EUR",
    "euros": "EUR",
    "gbp": "GBP",
    "\u00a3": "GBP",
    "pounds": "GBP",
    "inr": "INR",
    "rs.": "INR",
    "\u20b9": "INR",
    "rupees": "INR",
}
CUR_PRE = r"(BDT|Tk\.?|Taka|\u09f3|USD|US\$|\$|EUR|\u20ac|GBP|\u00a3|INR|Rs\.|\u20b9)"
CUR_POST = r"(BDT|Tk\.?|Taka|taka|USD|dollars|EUR|euros|GBP|pounds|INR|rupees)"
AMOUNT = r"(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
SCALE = r"(?:\s*(lakh|lac|crore|million|thousand|k|m|bn|billion))?"
MONEY_PRE_RE = re.compile(CUR_PRE + r"\s?" + AMOUNT + SCALE + r"\b", re.I)
MONEY_POST_RE = re.compile(AMOUNT + SCALE + r"\s?" + CUR_POST + r"\b", re.I)
MULT = {
    "lakh": 1e5,
    "lac": 1e5,
    "crore": 1e7,
    "million": 1e6,
    "m": 1e6,
    "thousand": 1e3,
    "k": 1e3,
    "bn": 1e9,
    "billion": 1e9,
}


def parse_money(sentence: str) -> list[dict]:
    s = sentence.translate(BN_DIGITS)
    out = []
    spans: list[tuple[int, int]] = []
    for rx, pre in ((MONEY_PRE_RE, True), (MONEY_POST_RE, False)):
        for m in rx.finditer(s):
            if any(a <= m.start() < b or a < m.end() <= b for a, b in spans):
                continue
            cur, amt, scale = (m.group(1), m.group(2), m.group(3)) if pre else (m.group(3), m.group(1), m.group(2))
            value = float(amt.replace(",", "")) * MULT.get((scale or "").lower(), 1)
            spans.append(m.span())
            out.append({"amount": round(value, 2), "currency": CUR[cur.lower()], "text": m.group(0).strip()})
    return out


# --------------------------------------------------------------------------- extraction


def extract(text: str, monthfirst: bool = False, effective: dt.date | None = None) -> dict:
    dates, durations, money = [], [], []
    for ln, s in sentences(text):
        ctx = s if len(s) <= 200 else s[:197] + "..."
        for d, raw in parse_dates(s, monthfirst):
            dates.append({"date": d.isoformat(), "label": label_for(s), "text": raw, "line": ln, "context": ctx})
        for du in parse_durations(s):
            du.update({"line": ln, "context": ctx})
            durations.append(du)
        for mo in parse_money(s):
            mo.update({"line": ln, "context": ctx})
            money.append(mo)

    deadlines = []
    eff = effective
    if eff is None:
        for label in ("effective", "signature"):
            cand = [d for d in dates if d["label"] == label]
            if cand:
                eff = dt.date.fromisoformat(cand[0]["date"])
                break
    terms = [d for d in durations if d["kind"] == "term" and d["unit"] in ("month", "year")]
    if eff and terms:
        t = terms[0]
        end = add_duration(eff, t["value"], t["unit"]) - dt.timedelta(days=1)
        deadlines.append(
            {
                "date": end.isoformat(),
                "label": "expiry (computed)",
                "line": t["line"],
                "basis": f"start {eff.isoformat()} + {t['text']} - 1 day",
                "context": t["context"],
            }
        )
        renew_notice = [
            d for d in durations if d["kind"] == "notice-period" and re.search(r"renew", d["context"], re.I)
        ]
        if renew_notice:
            n = renew_notice[0]
            last = sub_duration(end, n["value"], n["unit"])
            deadlines.append(
                {
                    "date": last.isoformat(),
                    "label": "non-renewal notice deadline (computed)",
                    "line": n["line"],
                    "basis": f"expiry {end.isoformat()} - {n['text']}",
                    "context": n["context"],
                }
            )
    return {
        "effective_date": eff.isoformat() if eff else None,
        "dates": dates,
        "computed_deadlines": deadlines,
        "durations": durations,
        "amounts": money,
        "disclaimer": "Automated extraction; verify every date against the signed contract.",
    }


def to_ics(result: dict, title: str, remind_days: int) -> str:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//contract-review-skills//contract-key-dates//EN",
        "CALSCALE:GREGORIAN",
    ]
    events = [(d["date"], d["label"], d["context"]) for d in result["dates"]]
    events += [(d["date"], d["label"], d["basis"]) for d in result["computed_deadlines"]]
    for i, (date, label, desc) in enumerate(sorted(set(events))):
        day = dt.date.fromisoformat(date)
        uid = f"{date}-{i}-{re.sub(r'[^a-z0-9]+', '-', label.lower())}@contract-key-dates"
        desc = desc.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", " ")
        lines += [
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
            f"DTEND;VALUE=DATE:{day + dt.timedelta(days=1):%Y%m%d}",
            _fold(f"SUMMARY:{title}: {label}"),
            _fold(f"DESCRIPTION:{desc}"),
        ]
        if remind_days > 0:
            lines += [
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                f"DESCRIPTION:{title}: {label}",
                f"TRIGGER:-P{remind_days}D",
                "END:VALARM",
            ]
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def _fold(line: str) -> str:
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode("utf-8")) > 73:
            out.append(cur)
            cur = " " + ch
        else:
            cur += ch
    out.append(cur)
    return "\r\n".join(out)


def to_csv(result: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["type", "value", "label", "line", "context"])
    for d in result["dates"]:
        w.writerow(["date", d["date"], d["label"], d["line"], d["context"]])
    for d in result["computed_deadlines"]:
        w.writerow(["deadline", d["date"], d["label"], d["line"], d["basis"]])
    for d in result["durations"]:
        w.writerow(["duration", d["text"], d["kind"], d["line"], d["context"]])
    for m in result["amounts"]:
        w.writerow(["amount", f"{m['amount']:g} {m['currency']}", m["text"], m["line"], m["context"]])
    return buf.getvalue()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("path", help="contract file (.txt, .md or .docx), or - for stdin")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.add_argument("--csv", metavar="FILE", help="write a CSV of everything found (- for stdout)")
    p.add_argument("--ics", metavar="FILE", help="write an iCalendar file with dates and computed deadlines")
    p.add_argument("--title", default="Contract", help="event title prefix for --ics (default: Contract)")
    p.add_argument("--remind-days", type=int, default=14, help="alarm N days before each event (0 = none)")
    p.add_argument("--monthfirst", action="store_true", help="read 03/04/2026 as March 4 (default: 3 April)")
    p.add_argument("--effective", help="override the effective date (YYYY-MM-DD) used for computed deadlines")
    args = p.parse_args(argv)
    try:
        eff = dt.date.fromisoformat(args.effective) if args.effective else None
        text = read_document(args.path)
    except (OSError, KeyError, zipfile.BadZipFile, ET.ParseError, ValueError, UnicodeDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    result = extract(text, args.monthfirst, eff)
    try:
        if args.ics:
            with open(args.ics, "w", encoding="utf-8", newline="") as fh:
                fh.write(to_ics(result, args.title, args.remind_days))
        if args.csv:
            data = to_csv(result)
            if args.csv == "-":
                sys.stdout.write(data)
            else:
                with open(args.csv, "w", encoding="utf-8", newline="") as fh:
                    fh.write(data)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif args.csv != "-":
        print(f"effective date: {result['effective_date'] or 'not found'}")
        for d in result["dates"]:
            print(f"  {d['date']}  {d['label']:<10} line {d['line']}: {d['text']}")
        for d in result["computed_deadlines"]:
            print(f"  {d['date']}  {d['label']}  ({d['basis']})")
        for d in result["durations"]:
            print(f"  duration {d['text']!r:<26} {d['kind']:<15} line {d['line']}")
        for m in result["amounts"]:
            print(f"  amount   {m['amount']:,.2f} {m['currency']:<4} line {m['line']}: {m['text']}")
        if args.ics:
            print(f"wrote {args.ics}")
    found = result["dates"] or result["durations"] or result["amounts"]
    return 0 if found else 1


if __name__ == "__main__":
    sys.exit(main())
