#!/usr/bin/env python3
"""Check defined terms in a contract: undefined, unused, duplicate and inconsistently capitalised terms.

Reads .txt, .md or .docx (standard library only, offline, read-only).
Exit codes: 0 = no findings, 1 = findings, 2 = error.
"""

from __future__ import annotations

import argparse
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


# --------------------------------------------------------------------------- analysis

Q_OPEN = '"\u201c\u2018'
Q_CLOSE = '"\u201d\u2019'
TERM = rf"[{Q_OPEN}]([A-Z0-9][^{Q_CLOSE}\n]{{0,60}}?)[{Q_CLOSE}]"
VERB_DEF_RE = re.compile(
    TERM + r"\s*(?:,\s*)?(?:shall\s+mean|means|shall\s+have\s+the\s+meaning|has\s+the\s+meaning|"
    r"refers\s+to|shall\s+refer\s+to|includes|shall\s+include|is\s+defined)\b"
)
PAREN_RE = re.compile(r"\(([^()\n]{0,160})\)")
PAREN_TERM_RE = re.compile(TERM)
REF_CAND_RE = re.compile(
    r"\b(?i:the|this|that|these|those|such|any|each|every|all|its|their|his|her|our|your|no|either|both)\s+"
    r"((?:[A-Z][A-Za-z0-9'-]*)(?:\s+(?:of\s+|and\s+|for\s+)?[A-Z][A-Za-z0-9'-]*){0,3})"
)
NOT_TERMS = {
    "section",
    "sections",
    "clause",
    "clauses",
    "article",
    "articles",
    "schedule",
    "schedules",
    "exhibit",
    "exhibits",
    "annex",
    "annexes",
    "appendix",
    "appendices",
    "attachment",
    "attachments",
    "paragraph",
    "part",
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
    "i",
    "ii",
    "iii",
    "iv",
    "v",
    "vi",
    "united",
    "people's",
    "republic",
    "state",
    "laws",
    "courts",
    "court",
    "government",
    "internet",
    "english",
}


def _norm(term: str) -> str:
    return re.sub(r"\s+", " ", term.strip())


def _variants(term: str) -> list[str]:
    out = [term]
    if term.endswith("y") and not term.endswith(("ay", "ey", "oy")):
        out.append(term[:-1] + "ies")
    elif term.endswith("ies"):
        out.append(term[:-3] + "y")
    elif term.endswith("s"):
        out.append(term[:-1])
    else:
        out.append(term + "s")
    return out


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def find_definitions(text: str) -> list[dict]:
    defs = []
    seen_spans = set()
    for m in VERB_DEF_RE.finditer(text):
        defs.append({"term": _norm(m.group(1)), "line": line_of(text, m.start()), "style": "means", "span": m.span(1)})
        seen_spans.add(m.span(1))
    for pm in PAREN_RE.finditer(text):
        inner = pm.group(1)
        for tm in PAREN_TERM_RE.finditer(inner):
            start = pm.start(1) + tm.start(1)
            span = (start, start + len(tm.group(1)))
            if span in seen_spans:
                continue
            term = _norm(tm.group(1))
            if len(term) > 1 and not term.isdigit():
                defs.append({"term": term, "line": line_of(text, pm.start()), "style": "parenthetical", "span": span})
                seen_spans.add(span)
    return sorted(defs, key=lambda d: d["span"])


def analyse(text: str, ignore: set[str] | None = None) -> dict:
    ignore = {i.lower() for i in (ignore or set())}
    defs = find_definitions(text)
    def_spans = [d["span"] for d in defs]

    def in_def(pos: int) -> bool:
        return any(a - 2 <= pos <= b + 1 for a, b in def_spans)

    by_term: dict[str, list[dict]] = {}
    for d in defs:
        by_term.setdefault(d["term"], []).append(d)

    findings = []
    terms = []
    defined_lower = set()
    for term, items in by_term.items():
        for v in _variants(term):
            defined_lower.add(v.lower())
        exact_re = re.compile(r"(?<![\w-])(?:" + "|".join(re.escape(v) for v in _variants(term)) + r")(?![\w-])")
        uses = [m for m in exact_re.finditer(text) if not in_def(m.start())]
        loose_re = re.compile(exact_re.pattern, re.I)
        wrong_case = [
            m
            for m in loose_re.finditer(text)
            if not in_def(m.start())
            and m.group(0) not in _variants(term)
            and not m.group(0).isupper()
            and not _sentence_start(text, m.start())
        ]
        terms.append(
            {
                "term": term,
                "defined_at": [i["line"] for i in items],
                "uses": len(uses),
                "lowercase_uses": len(wrong_case),
            }
        )
        if term.lower() in ignore:
            continue
        if len(items) > 1:
            findings.append(
                {
                    "severity": "high",
                    "type": "defined-twice",
                    "term": term,
                    "lines": [i["line"] for i in items],
                    "message": f'"{term}" is defined {len(items)} times '
                    f"(lines {', '.join(str(i['line']) for i in items)})",
                    "fix": "Keep one definition, delete or rename the others, and check both meanings were the same.",
                }
            )
        if not uses:
            findings.append(
                {
                    "severity": "medium",
                    "type": "defined-unused",
                    "term": term,
                    "lines": [items[0]["line"]],
                    "message": f'"{term}" is defined (line {items[0]["line"]}) but never used',
                    "fix": "Delete the definition, or use the term where the concept appears in lower case.",
                }
            )
        if wrong_case:
            sample = sorted({m.group(0) for m in wrong_case})[:3]
            findings.append(
                {
                    "severity": "low",
                    "type": "inconsistent-capitalisation",
                    "term": term,
                    "lines": sorted({line_of(text, m.start()) for m in wrong_case})[:10],
                    "message": f'"{term}" also appears as {", ".join(repr(s) for s in sample)} '
                    f"{len(wrong_case)} time(s); lower case may not carry the defined meaning",
                    "fix": "Capitalise where the defined meaning is intended; "
                    "leave lower case only for the ordinary meaning.",
                }
            )

    # Capitalised terms used like defined terms but never defined.
    candidates: dict[str, list[int]] = {}
    for m in REF_CAND_RE.finditer(text):
        cand = _norm(m.group(1))
        cand = re.sub(r"\s+(?:of|and|for)$", "", cand)
        cand = re.sub(r"['\u2019]s?$", "", cand)
        line_start = text.rfind("\n", 0, m.start()) + 1
        line_end = text.find("\n", m.end())
        line = text[line_start : line_end if line_end != -1 else len(text)]
        if in_def(m.start(1)) or _is_heading(line):
            continue
        if re.match(r"\s*\([^()\n]{0,40}[\"\u201c]", text[m.end(1) : m.end(1) + 60]):
            continue  # the name being given a short form: This Master Services Agreement (the "Agreement")
        if cand.lower() in defined_lower or cand.lower() in ignore:
            continue
        first = cand.split()[0].lower()
        if first in NOT_TERMS or cand.lower() in NOT_TERMS or cand.isupper():
            continue
        # A longer phrase that starts with a defined term ("the Services Fee" vs "Services") is still undefined.
        candidates.setdefault(cand, []).append(line_of(text, m.start()))
    for cand, lines in sorted(candidates.items()):
        findings.append(
            {
                "severity": "high" if len(lines) > 1 else "medium",
                "type": "used-undefined",
                "term": cand,
                "lines": lines[:10],
                "message": f'"{cand}" is used like a defined term {len(lines)} time(s) but never defined',
                "fix": "Add a definition, point to where it is defined (e.g. another document), or use lower case.",
            }
        )
    order = {"high": 0, "medium": 1, "low": 2}
    findings.sort(key=lambda f: (order[f["severity"]], f["type"], f["term"]))
    return {"terms": sorted(terms, key=lambda t: t["term"].lower()), "findings": findings}


def _sentence_start(text: str, pos: int) -> bool:
    before = text[max(0, pos - 4) : pos].rstrip(" \t\"'(“")
    return not before or before.endswith((".", "\n", ":", ";")) or bool(re.search(r"\n\s*[\d.()a-z]*\s*$", before))


def _is_heading(line: str) -> bool:
    s = line.strip()
    letters = [c for c in s if c.isalpha()]
    return bool(letters) and (s.isupper() or (len(s) < 60 and not s.endswith((".", ";", ","))))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("path", help="contract file (.txt, .md or .docx), or - for stdin")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.add_argument("--list", action="store_true", help="also list every defined term with use counts")
    p.add_argument("--ignore", action="append", default=[], help="term to skip (repeatable)")
    p.add_argument(
        "--min-severity", choices=["low", "medium", "high"], default="low", help="hide findings below this level"
    )
    args = p.parse_args(argv)
    try:
        text = read_document(args.path)
    except (OSError, KeyError, zipfile.BadZipFile, ET.ParseError, ValueError, UnicodeDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    result = analyse(text, set(args.ignore))
    rank = {"low": 0, "medium": 1, "high": 2}
    findings = [f for f in result["findings"] if rank[f["severity"]] >= rank[args.min_severity]]
    if args.json:
        print(json.dumps({"terms": result["terms"], "findings": findings}, indent=2, ensure_ascii=False))
    else:
        print(f"{len(result['terms'])} defined term(s), {len(findings)} finding(s)")
        if args.list:
            for t in result["terms"]:
                print(f"  {t['term']}: defined line {t['defined_at'][0]}, used {t['uses']}x")
        for f in findings:
            print(f"[{f['severity'].upper()}] {f['type']}: {f['message']}  fix: {f['fix']}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
