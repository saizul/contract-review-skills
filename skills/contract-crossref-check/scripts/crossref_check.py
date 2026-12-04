#!/usr/bin/env python3
"""Check contract numbering and cross-references: missing sections or schedules, gaps and duplicate numbers.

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

HEADING_RE = re.compile(
    r"^[ \t#>*]*(?:(?:Section|SECTION|Clause|CLAUSE|Article|ARTICLE)\s+)?"
    r"(\d{1,3}(?:\.\d{1,3}){0,4})(?:\.(?!\d)|\))?[ \t]+(?=[A-Z\"“(\[])"
)
SUBITEM_RE = re.compile(r"^[ \t>*-]*\(([a-z]{1,2}|[ivx]{1,5})\)[ \t]+\S")
ATTACH_WORDS = r"Schedule|Exhibit|Annex|Appendix|Attachment|Annexure"
ATTACH_HEAD_RE = re.compile(rf"^[ \t#>*]*({ATTACH_WORDS})[ \t]+([A-Z]{{1,3}}|\d{{1,3}}|[IVX]{{1,6}})\b", re.I)
REF_NUM = r"\d{1,3}(?:\.\d{1,3}){0,4}(?:\([a-z0-9]{1,5}\))*"
SECTION_REF_RE = re.compile(
    rf"\b(?:[Ss]ections?|[Cc]lauses?|[Aa]rticles?|[Pp]aragraphs?|[Ss]s\.|§§?)\s*"
    rf"({REF_NUM}(?:\s*(?:,|and|or|to|through|-|–)\s*{REF_NUM})*)"
)
ATTACH_REF_RE = re.compile(
    r"\b(Schedules?|Exhibits?|Annex(?:es)?|Appendi(?:x|ces)|Attachments?|Annexures?)\s+"
    r"((?:[A-Z]{1,3}|\d{1,3}|[IVX]{1,6})\b(?:\s*(?:,|and|or|to)\s*(?:[A-Z]{1,3}|\d{1,3}|[IVX]{1,6})\b)*)",
    re.I,
)


def _kind(word: str) -> str:
    w = word.lower()
    for k in ("schedule", "exhibit", "annexure", "annex", "attachment"):
        if w.startswith(k):
            return k
    return "appendix"


def parse_structure(text: str) -> dict:
    sections: list[dict] = []
    subitems: dict[str, list[dict]] = {}
    attachments: list[dict] = []
    current = None
    for ln, line in enumerate(text.splitlines(), 1):
        am = ATTACH_HEAD_RE.match(line)
        if am and len(line.strip()) < 120:
            # Heading lines only: "SCHEDULE A - SERVICES", not "Schedule A lists the services."
            rest = line[am.end() :]
            if not re.match(r"\s+[a-z]", rest):
                attachments.append({"kind": _kind(am.group(1)), "id": am.group(2).upper(), "line": ln})
                current = None
                continue
        m = HEADING_RE.match(line)
        if m:
            num = m.group(1)
            top = int(num.split(".")[0])
            if top <= 300:
                sections.append({"number": num, "line": ln})
                current = num
                continue
        sm = SUBITEM_RE.match(line)
        if sm and current:
            subitems.setdefault(current, []).append({"label": sm.group(1), "line": ln})
    return {"sections": sections, "subitems": subitems, "attachments": attachments}


def _expand_refs(blob: str) -> list[str]:
    return re.findall(REF_NUM, blob)


def _roman(s: str) -> int:
    vals = {"i": 1, "v": 5, "x": 10}
    total = 0
    for i, c in enumerate(s):
        v = vals[c]
        total += -v if i + 1 < len(s) and vals[s[i + 1]] > v else v
    return total


def _label_order(label: str, roman: bool) -> int:
    if roman:
        return _roman(label)
    if len(label) == 1:
        return ord(label) - 96
    return 26 + ord(label[1]) - 96 if label[0] == label[1] else 0


def check(text: str) -> dict:
    st = parse_structure(text)
    findings = []
    numbers = [s["number"] for s in st["sections"]]
    known = set(numbers)

    # Duplicates
    seen: dict[str, int] = {}
    for s in st["sections"]:
        if s["number"] in seen:
            findings.append(
                {
                    "severity": "high",
                    "type": "duplicate-number",
                    "ref": s["number"],
                    "line": s["line"],
                    "message": f"section {s['number']} is numbered twice (lines {seen[s['number']]} and {s['line']})",
                    "fix": "Renumber the second one and update every reference to the renumbered sections.",
                }
            )
        else:
            seen[s["number"]] = s["line"]

    # Gaps: children of each parent should run 1..n.
    children: dict[str, list[tuple[int, int]]] = {}
    for s in st["sections"]:
        parts = s["number"].split(".")
        parent = ".".join(parts[:-1])
        children.setdefault(parent, []).append((int(parts[-1]), s["line"]))
    for parent, kids in children.items():
        nums = sorted({n for n, _ in kids})
        expected = 1 if parent else nums[0]
        for n in nums:
            if n > expected:
                missing = [f"{parent + '.' if parent else ''}{k}" for k in range(expected, n)]
                line = next(ln for k, ln in kids if k == n)
                findings.append(
                    {
                        "severity": "medium",
                        "type": "numbering-gap",
                        "ref": missing[0],
                        "line": line,
                        "message": f"numbering jumps to {parent + '.' if parent else ''}{n}; "
                        f"missing {', '.join(missing)}",
                        "fix": "Renumber consecutively (or mark a deleted clause as 'Intentionally left blank').",
                    }
                )
            expected = n + 1
        # Parent of a sub-number must exist (e.g. 4.2 without 4).
        if parent and parent not in known and "." in parent:
            findings.append(
                {
                    "severity": "low",
                    "type": "orphan-subsection",
                    "ref": parent,
                    "line": kids[0][1],
                    "message": f"sub-sections of {parent} exist but {parent} itself has no heading",
                    "fix": "Add the parent heading or renumber.",
                }
            )

    # Sub-item (a), (b) gaps.
    for sec, items in st["subitems"].items():
        labels = [i["label"] for i in items]
        roman = all(re.fullmatch(r"[ivx]+", lab) for lab in labels) and "i" in labels and len(labels) > 1
        if roman and "a" not in labels:
            orders = [_label_order(lab, True) for lab in labels]
        else:
            orders = [_label_order(lab, False) for lab in labels]
        expected = 1
        for lab, o, it in zip(labels, orders, items):
            if o == 0:
                continue
            if o > expected:
                findings.append(
                    {
                        "severity": "low",
                        "type": "subitem-gap",
                        "ref": f"{sec}({lab})",
                        "line": it["line"],
                        "message": f"in section {sec} the list jumps to ({lab})",
                        "fix": "Re-letter the list consecutively.",
                    }
                )
            expected = max(expected, o + 1)

    # Section references.
    refs = []
    for ln, line in enumerate(text.splitlines(), 1):
        for m in SECTION_REF_RE.finditer(line):
            for ref in _expand_refs(m.group(1)):
                base = re.sub(r"\(.*$", "", ref)
                subs = re.findall(r"\(([a-z0-9]+)\)", ref)
                refs.append({"ref": ref, "line": ln})
                if base not in known and not (base.isdigit() and any(n.startswith(base + ".") for n in known)):
                    findings.append(
                        {
                            "severity": "high",
                            "type": "missing-section",
                            "ref": ref,
                            "line": ln,
                            "message": f"line {ln} refers to section {ref}, which does not exist",
                            "fix": "Point the reference to the right section, or add the missing section.",
                        }
                    )
                elif subs and base in st["subitems"]:
                    labels = {i["label"] for i in st["subitems"][base]}
                    if subs[0] not in labels:
                        findings.append(
                            {
                                "severity": "medium",
                                "type": "missing-subitem",
                                "ref": ref,
                                "line": ln,
                                "message": f"line {ln} refers to {ref}, but section {base} has no item ({subs[0]})",
                                "fix": "Correct the item letter or add the item.",
                            }
                        )

    # Attachment references.
    have = {(a["kind"], a["id"]) for a in st["attachments"]}
    head_lines = {a["line"] for a in st["attachments"]}
    referenced = set()
    for ln, line in enumerate(text.splitlines(), 1):
        if ln in head_lines:
            continue
        for m in ATTACH_REF_RE.finditer(line):
            kind = _kind(m.group(1))
            for ident in re.findall(r"[A-Za-z]{1,6}|\d{1,3}", m.group(2)):
                if ident.lower() in ("and", "or", "to"):
                    continue
                ident = ident.upper()
                referenced.add((kind, ident))
                if (kind, ident) not in have:
                    findings.append(
                        {
                            "severity": "high",
                            "type": "missing-attachment",
                            "ref": f"{kind.title()} {ident}",
                            "line": ln,
                            "message": f"line {ln} refers to {kind.title()} {ident}, which is not attached",
                            "fix": f"Attach {kind.title()} {ident} with a heading, or correct the reference.",
                        }
                    )
    for a in st["attachments"]:
        if (a["kind"], a["id"]) not in referenced:
            findings.append(
                {
                    "severity": "low",
                    "type": "unreferenced-attachment",
                    "ref": f"{a['kind'].title()} {a['id']}",
                    "line": a["line"],
                    "message": f"{a['kind'].title()} {a['id']} is attached but never referred to in the body",
                    "fix": "Refer to it from the operative clause (otherwise it may not form part of the contract).",
                }
            )
    if not st["sections"]:
        findings.append(
            {
                "severity": "medium",
                "type": "no-numbering",
                "ref": "",
                "line": 0,
                "message": "no numbered sections found (Word auto-numbering is only read from .docx files)",
                "fix": "Check the input format; export to .docx or plain text with visible numbers.",
            }
        )
    order = {"high": 0, "medium": 1, "low": 2}
    findings.sort(key=lambda f: (order[f["severity"]], f["line"]))
    return {
        "sections": len(st["sections"]),
        "attachments": [f"{a['kind'].title()} {a['id']}" for a in st["attachments"]],
        "references": len(refs),
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("path", help="contract file (.txt, .md or .docx), or - for stdin")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.add_argument("--outline", action="store_true", help="print the detected section outline")
    args = p.parse_args(argv)
    try:
        text = read_document(args.path)
    except (OSError, KeyError, zipfile.BadZipFile, ET.ParseError, ValueError, UnicodeDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    result = check(text)
    if args.outline:
        result["outline"] = [s["number"] for s in parse_structure(text)["sections"]]
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(
            f"{result['sections']} numbered section(s), {len(result['attachments'])} attachment(s), "
            f"{result['references']} reference(s), {len(result['findings'])} finding(s)"
        )
        if args.outline:
            print("outline: " + " ".join(result["outline"]))
        for f in result["findings"]:
            print(f"[{f['severity'].upper()}] line {f['line']}: {f['message']}  fix: {f['fix']}")
    return 1 if result["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
