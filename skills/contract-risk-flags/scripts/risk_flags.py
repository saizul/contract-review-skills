#!/usr/bin/env python3
"""Flag risky contract clauses (indemnity, liability, renewal, non-compete, IP, payment) and missing clauses.

Heuristic pattern matching: a first-pass issue list for a human reviewer, not legal advice.
Reads .txt, .md or .docx (standard library only, offline, read-only).
Exit codes: 0 = nothing high or missing, 1 = high-severity flags or missing clauses, 2 = error.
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


# --------------------------------------------------------------------------- clauses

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
QTY_RE = re.compile(
    rf"(?:(\d{{1,4}})|({NUM_WORD_RE})(?:\s*\((\d{{1,4}})\))?)\s*(?:calendar\s+|business\s+|working\s+)?"
    r"(day|week|month|year)s?\b",
    re.I,
)
CLAUSE_START_RE = re.compile(r"^\s*(?:(?:Section|Clause|Article)\s+)?(\d{1,3}(?:\.\d{1,3}){0,4})[.)]?\s+\S")


def quantities(text: str) -> list[tuple[int, str]]:
    """Return (number, unit) pairs such as (90, 'day') from '90 days' or 'ninety (90) days'."""
    out = []
    for m in QTY_RE.finditer(text):
        n = int(m.group(1) or m.group(3) or NUMBER_WORDS.get(m.group(2).lower(), 0))
        out.append((n, m.group(4).lower()))
    return out


def to_days(n: int, unit: str) -> int:
    return n * {"day": 1, "week": 7, "month": 30, "year": 365}[unit]


def split_clauses(text: str) -> list[dict]:
    clauses: list[dict] = []
    cur: dict | None = None
    for ln, line in enumerate(text.splitlines(), 1):
        m = CLAUSE_START_RE.match(line)
        if m or not line.strip() or cur is None:
            if cur and cur["text"].strip():
                clauses.append(cur)
            cur = {"section": m.group(1) if m else "", "line": ln, "text": line.strip()}
        else:
            cur["text"] += " " + line.strip()
    if cur and cur["text"].strip():
        clauses.append(cur)
    return [c for c in clauses if len(c["text"]) > 25]


# --------------------------------------------------------------------------- rules

ONE_SIDED = re.compile(r"\b(?:the\s+)?([A-Z][A-Za-z]+)\s+(?:shall|will|agrees to|must)\s+indemnif", re.I)
MUTUAL = re.compile(r"\b(each|either|both)\s+part(?:y|ies)\b.{0,40}indemnif|\bmutual(?:ly)?\b", re.I)


def rule_indemnity(t: str) -> dict | None:
    if not re.search(r"indemnif|hold\s+harmless", t, re.I):
        return None
    broad = re.search(r"any\s+and\s+all|whatsoever|howsoever|regardless\s+of", t, re.I)
    if MUTUAL.search(t):
        sev, note = "medium" if broad else "low", "mutual indemnity"
    else:
        who = ONE_SIDED.search(t)
        sev, note = "high", f"one-sided indemnity{' by ' + who.group(1) if who else ''}"
    if broad:
        note += "; broad wording ('any and all')"
    capped = re.search(r"subject\s+to\s+(?:section|clause)|limitation\s+of\s+liability|shall\s+not\s+exceed", t, re.I)
    if not capped:
        note += "; not tied to the liability cap"
    return {
        "category": "indemnity",
        "severity": sev,
        "note": note,
        "suggestion": "Limit to third-party claims caused by the indemnifier's breach, negligence or IP infringement; "
        "make it mutual; subject it to the liability cap; require prompt notice and control of defence.",
    }


def rule_liability(t: str) -> dict | None:
    if not re.search(r"liabilit|liable", t, re.I):
        return None
    if re.search(r"\bunlimited\b|shall\s+not\s+be\s+limited|without\s+limit(?:ation)?\b", t, re.I):
        return {
            "category": "limitation-of-liability",
            "severity": "high",
            "note": "uncapped liability",
            "suggestion": "Add a cap (commonly fees paid in the previous 12 months) with narrow carve-outs "
            "(fraud, wilful misconduct, confidentiality, IP indemnity).",
        }
    cap = re.search(r"(?:shall\s+not\s+exceed|aggregate\s+liability|capped\s+at|limited\s+to)\s+([^.;]{0,90})", t, re.I)
    if cap:
        return {
            "category": "limitation-of-liability",
            "severity": "info",
            "note": "cap: " + cap.group(1).strip(),
            "suggestion": "Check the cap amount is proportionate, applies to both parties and lists the carve-outs.",
        }
    if re.search(r"indirect|consequential|loss\s+of\s+profit", t, re.I):
        return {
            "category": "consequential-loss",
            "severity": "info",
            "note": "exclusion of indirect/consequential loss",
            "suggestion": "Make the exclusion mutual and check that direct losses you care about are not excluded.",
        }
    return None


def rule_auto_renewal(t: str) -> dict | None:
    if not re.search(
        r"automatic(?:ally)?\s+renew|auto-?renew|renew\s+automatically|successive\s+(?:renewal\s+)?"
        r"(?:periods?|terms?)|evergreen",
        t,
        re.I,
    ):
        return None
    notice = [to_days(n, u) for n, u in quantities(t)]
    notice_days = None
    m = re.search(r"notice[^.]{0,140}", t, re.I)
    if m:
        q = quantities(m.group(0)) or quantities(t[max(0, m.start() - 80) : m.start()])
        if q:
            notice_days = to_days(*q[0])
    sev = "high" if notice_days and notice_days >= 60 else "medium"
    note = "automatic renewal"
    if notice_days:
        note += f"; non-renewal notice needed {notice_days} days before term end"
    elif notice:
        note += "; check the notice window"
    return {
        "category": "auto-renewal",
        "severity": sev,
        "note": note,
        "suggestion": "Diary the notice deadline (see contract-key-dates); ask for 30 days notice, a renewal reminder "
        "from the other party, or termination for convenience during a renewal term.",
    }


def rule_termination(t: str) -> dict | None:
    m = re.search(
        r"(?:the\s+)?(\w+(?:\s+\w+)?)\s+may\s+(?:immediately\s+)?terminate[^.]{0,120}?"
        r"(at\s+any\s+time|for\s+convenience|without\s+cause|for\s+any\s+(?:or\s+no\s+)?reason|in\s+its\s+sole\s+discretion)",
        t,
        re.I,
    )
    if not m:
        return None
    who = m.group(1)
    mutual = bool(re.search(r"either|each|both", who, re.I))
    q = quantities(t)
    note = f"termination for convenience by {who}" + (
        f" on {q[0][0]} {q[0][1]}(s) notice" if q else " (no notice period)"
    )
    return {
        "category": "termination-for-convenience",
        "severity": "low" if mutual else ("medium" if q else "high"),
        "note": note,
        "suggestion": "Make the right mutual, require reasonable notice, and pay for work done plus committed costs "
        "on termination.",
    }


def rule_unilateral_change(t: str) -> dict | None:
    if re.search(
        r"may\s+(?:at\s+any\s+time\s+)?(?:modify|amend|change|update|vary|revise)\s+(?:these\s+terms|this\s+agreement|"
        r"the\s+(?:fees|prices|pricing|terms|services))[^.]{0,120}(?:at\s+any\s+time|sole\s+discretion|without\s+"
        r"(?:prior\s+)?notice|by\s+posting)",
        t,
        re.I,
    ):
        return {
            "category": "unilateral-amendment",
            "severity": "high",
            "note": "one party can change terms or prices on its own",
            "suggestion": "Require written agreement of both parties, or advance notice plus a right to terminate "
            "without penalty if you reject the change.",
        }
    return None


def rule_exclusivity(t: str) -> dict | None:
    s = re.sub(
        r"non-?exclusive|exclusive\s+jurisdiction|exclusive\s+remed\w+|exclusive\s+of\s+(?:vat|tax\w*)",
        "",
        t,
        flags=re.I,
    )
    if re.search(r"\bexclusiv\w*|\bsole\s+(?:and\s+exclusive\s+)?(?:supplier|provider|distributor)", s, re.I):
        return {
            "category": "exclusivity",
            "severity": "medium",
            "note": "exclusivity commitment",
            "suggestion": "Limit scope (product, territory), duration and tie it to minimum performance; add an exit "
            "if targets are missed.",
        }
    return None


def rule_restrictive(t: str) -> dict | None:
    nc = re.search(r"non-?compet\w*|shall\s+not[^.]{0,80}\bcompet\w*", t, re.I)
    ns = re.search(r"non-?solicit\w*|\bsolicit\w*", t, re.I)
    if not (nc or ns):
        return None
    q = [to_days(n, u) for n, u in quantities(t)]
    months = round(max(q) / 30) if q else None
    if nc:
        sev = "high" if (months is None or months > 12) else "medium"
        note = "non-compete" + (f" for about {months} months" if months else " with no time limit")
    else:
        sev = "medium" if (months is None or months > 12) else "low"
        note = "non-solicitation" + (f" for about {months} months" if months else " with no time limit")
    return {
        "category": "non-compete" if nc else "non-solicitation",
        "severity": sev,
        "note": note,
        "suggestion": "Narrow to a defined activity, territory and 6-12 months; check enforceability under the "
        "governing law (many places limit or ban employee non-competes).",
    }


def rule_ip(t: str) -> dict | None:
    if not re.search(
        r"hereby\s+assign|assigns?\s+(?:to\s+\w+\s+)?all\s+right|work\s+(?:made\s+)?for\s+hire|"
        r"(?:intellectual\s+property|ip)\s+(?:rights\s+)?(?:shall\s+)?(?:vest|belong|be\s+owned)",
        t,
        re.I,
    ):
        return None
    carve = re.search(
        r"pre-?existing|background\s+(?:ip|intellectual)|retain(?:s|ed)?\s+ownership|licen[cs]e\s+back", t, re.I
    )
    on_pay = re.search(r"upon\s+(?:full\s+)?payment|subject\s+to\s+payment|on\s+payment", t, re.I)
    sev = "medium" if carve else "high"
    note = "IP assignment" + ("" if carve else " with no carve-out for pre-existing/background IP")
    if not on_pay:
        note += "; transfer not conditional on payment"
    return {
        "category": "ip-assignment",
        "severity": sev,
        "note": note,
        "suggestion": "Exclude pre-existing and generic tools/know-how (licence them instead), and make assignment "
        "effective on full payment.",
    }


def rule_governing_law(t: str) -> dict | None:
    if not re.search(r"governed\s+by|governing\s+law|jurisdiction|arbitration|\bvenue\b", t, re.I):
        return None
    law = re.search(r"laws?\s+of\s+(?:the\s+)?([A-Z][\w']*(?:\s+(?:of\s+)?[A-Z][\w']*)*(?:\s+and\s+[A-Z][\w']*)?)", t)
    forum = re.search(
        r"(?:courts?\s+of|arbitration\s+in|seated\s+in|venue\s+(?:shall\s+be\s+)?in)\s+([A-Z][\w ]{1,30}?)"
        r"(?=[,.;]|\s+(?:have|shall|and|under))",
        t,
    )
    note = "governing law: " + (law.group(1).strip() if law else "unclear")
    if forum:
        note += "; forum: " + forum.group(1).strip()
    return {
        "category": "governing-law",
        "severity": "info",
        "note": note,
        "suggestion": "Prefer your home law and courts, or neutral arbitration; "
        "check foreign judgments are enforceable "
        "where the other party has assets.",
    }


def rule_payment(t: str) -> dict | None:
    if not re.search(r"\b(?:pay|paid|payable|payment|invoice)", t, re.I):
        return None
    m = re.search(
        r"(?:within|no\s+later\s+than)\s+[^.]{0,30}?(\d{1,3}|" + NUM_WORD_RE + r")\s*(?:\(\d+\))?\s*"
        r"(?:calendar\s+|business\s+|working\s+)?days|\bnet\s*(\d{1,3})\b",
        t,
        re.I,
    )
    if not m:
        if re.search(r"in\s+advance|upfront|prior\s+to\s+(?:the\s+)?commencement", t, re.I):
            return {
                "category": "payment-terms",
                "severity": "info",
                "note": "payment in advance",
                "suggestion": "Check refund terms if services are not delivered.",
            }
        return None
    raw = m.group(1) or m.group(2)
    days = int(raw) if raw.isdigit() else NUMBER_WORDS.get(raw.lower(), 0)
    sev = "medium" if days > 45 else "info"
    return {
        "category": "payment-terms",
        "severity": sev,
        "note": f"payment due in {days} days",
        "suggestion": "As supplier, aim for 15-30 days with late interest; as buyer, ensure the clock starts on a "
        "valid invoice and undisputed amounts only.",
    }


def rule_late_fee(t: str) -> dict | None:
    if not re.search(r"late\s+(?:payment|fee|charge)|interest\s+(?:at|of)|overdue", t, re.I):
        return None
    m = re.search(r"(\d+(?:\.\d+)?)\s*%\s*(?:per|a|each)\s*(month|annum|year)", t, re.I)
    if not m:
        return {
            "category": "late-fees",
            "severity": "low",
            "note": "late payment charge (rate not stated)",
            "suggestion": "State a clear rate and grace period; check against statutory caps.",
        }
    rate, per = float(m.group(1)), m.group(2).lower()
    annual = rate * 12 if per == "month" else rate
    return {
        "category": "late-fees",
        "severity": "high" if annual >= 18 else "medium" if annual >= 10 else "low",
        "note": f"late interest {rate:g}% per {per} (~{annual:g}% a year)",
        "suggestion": "Negotiate a lower rate, a grace period, and no interest on amounts disputed in good faith.",
    }


def rule_confidentiality(t: str) -> dict | None:
    if not re.search(r"confidential", t, re.I) or re.search(r"\bmeans\b", t):
        return None
    if re.search(r"perpetu|indefinite|no\s+time\s+limit|forever", t, re.I):
        return {
            "category": "confidentiality-term",
            "severity": "medium",
            "note": "confidentiality lasts forever",
            "suggestion": "Use a fixed term (2-5 years) after termination, with trade secrets protected as long as "
            "they remain secret.",
        }
    q = [x for x in quantities(t) if x[1] in ("year", "month")]
    if q:
        return {
            "category": "confidentiality-term",
            "severity": "info",
            "note": f"confidentiality term {q[-1][0]} {q[-1][1]}(s)",
            "suggestion": "Check the term is long enough for the information shared.",
        }
    return None


def rule_misc(t: str) -> list[dict]:
    out = []
    if re.search(r"liquidated\s+damages|\bpenalt(?:y|ies)\b", t, re.I):
        out.append(
            {
                "category": "liquidated-damages",
                "severity": "medium",
                "note": "liquidated damages or penalties",
                "suggestion": "Cap them, make them the sole remedy for that breach, and check they are a genuine "
                "pre-estimate of loss.",
            }
        )
    if re.search(r"personal(?:ly)?\s+guarant", t, re.I):
        out.append(
            {
                "category": "personal-guarantee",
                "severity": "high",
                "note": "personal guarantee",
                "suggestion": "Remove it or cap it in amount and time.",
            }
        )
    if re.search(r"waive\w*[^.]{0,40}jury|class\s+action\s+waiver", t, re.I):
        out.append(
            {
                "category": "rights-waiver",
                "severity": "medium",
                "note": "waiver of jury trial or class action",
                "suggestion": "Check enforceability and whether you accept it.",
            }
        )
    if re.search(r"sole\s+(?:and\s+absolute\s+)?discretion", t, re.I):
        out.append(
            {
                "category": "sole-discretion",
                "severity": "low",
                "note": "decision in one party's sole discretion",
                "suggestion": "Replace with 'reasonable discretion' or objective criteria.",
            }
        )
    return out


RULES = [
    rule_indemnity,
    rule_liability,
    rule_auto_renewal,
    rule_termination,
    rule_unilateral_change,
    rule_exclusivity,
    rule_restrictive,
    rule_ip,
    rule_governing_law,
    rule_payment,
    rule_late_fee,
    rule_confidentiality,
]

# --------------------------------------------------------------------------- checklists

COMMON = {
    "governing law": r"governed\s+by|governing\s+law",
    "dispute resolution": r"arbitration|jurisdiction|courts?\s+of|dispute",
    "termination": r"terminat",
    "notices": r"\bnotices?\b",
    "entire agreement": r"entire\s+agreement|whole\s+agreement",
    "amendments in writing": r"amend\w*[^.]{0,60}writing|vari\w+[^.]{0,60}writing|modif\w+[^.]{0,60}writing",
    "severability": r"severab|held\s+(?:to\s+be\s+)?invalid|unenforceable",
    "assignment": r"\bassign\w*\b[^.]{0,60}(?:consent|without)",
}
CHECKLISTS = {
    "nda": {
        "definition of confidential information": r"confidential\s+information\W{0,3}\s+means",
        "exclusions (public, already known)": r"public(?:ly)?\s+(?:available|known|domain)|already\s+known",
        "disclosure required by law": r"required\s+by\s+(?:law|court|regulat)",
        "return or destruction": r"return\s+or\s+destroy|destroy|destruction",
        "term / survival": r"surviv|for\s+a\s+period\s+of|remain\s+in\s+(?:force|effect)",
        "no licence granted": r"no\s+licen[cs]e|not\s+grant\w*\s+any\s+licen",
        "injunctive relief": r"injunct|equitable\s+relief",
    },
    "msa": {
        "scope / statement of work": r"statement\s+of\s+work|\bsow\b|scope|services\s+described",
        "fees and payment": r"\bfees?\b|payment",
        "acceptance": r"accept(?:ance)?\s+(?:test|criteria|of\s+deliverables)|deemed\s+accepted",
        "warranties": r"warrant",
        "indemnity": r"indemnif",
        "limitation of liability": r"limitation\s+of\s+liability|shall\s+not\s+exceed|aggregate\s+liability",
        "intellectual property": r"intellectual\s+property",
        "confidentiality": r"confidential",
        "data protection": r"data\s+protection|personal\s+data|privacy",
        "independent contractor": r"independent\s+contractor|no\s+(?:partnership|agency|employment)",
        "insurance": r"insurance",
        "force majeure": r"force\s+majeure|beyond\s+(?:its|their)\s+reasonable\s+control",
    },
    "saas": {
        "service levels / uptime": r"service\s+level|uptime|availability|\bsla\b",
        "fees and renewal": r"subscription|renew",
        "data protection": r"data\s+protection|personal\s+data|privacy|processing",
        "customer data ownership and export": r"customer\s+data|export|return\s+of\s+data",
        "security": r"security|encrypt",
        "suspension": r"suspen",
        "acceptable use": r"acceptable\s+use|prohibited\s+use|shall\s+not\s+use",
        "limitation of liability": r"limitation\s+of\s+liability|shall\s+not\s+exceed|aggregate\s+liability",
        "IP infringement indemnity": r"indemnif[^.]{0,120}infring|infring[^.]{0,120}indemnif",
        "force majeure": r"force\s+majeure|beyond\s+(?:its|their)\s+reasonable\s+control",
    },
    "employment": {
        "job title and duties": r"position|job\s+title|duties|designation",
        "salary / compensation": r"salary|remuneration|compensation|wage",
        "working hours": r"working\s+hours|hours\s+of\s+work|office\s+hours",
        "leave": r"\bleave\b|holiday|vacation",
        "probation": r"probation",
        "notice period": r"notice\s+period|\bnotice\b",
        "confidentiality": r"confidential",
        "IP assignment": r"intellectual\s+property|invention|work\s+product",
        "benefits": r"benefit|provident\s+fund|gratuity|bonus|insurance",
    },
    "lease": {
        "rent amount and due date": r"\brent\b",
        "security deposit": r"security\s+deposit|advance",
        "lease term": r"\bterm\b|period\s+of\s+(?:the\s+)?lease",
        "maintenance and repairs": r"repair|maintenance",
        "utilities": r"utilit|electricity|gas|water",
        "permitted use": r"\buse\s+(?:of\s+)?the\s+premises|permitted\s+use|residential|commercial\s+purpose",
        "rent increase": r"increase|escalat|revision",
        "subletting": r"sub-?let|sub-?lease",
        "handover condition": r"vacant\s+possession|hand\s*over|original\s+condition|wear\s+and\s+tear",
    },
}
TYPE_HINTS = {
    "nda": r"non-?disclosure|confidentiality\s+agreement|\bnda\b",
    "saas": r"subscription|software\s+as\s+a\s+service|\bsaas\b|platform|uptime",
    "employment": r"employ(?:ment|ee|er)|salary|probation",
    "lease": r"\blease\b|landlord|tenant|premises|\brent\b",
    "msa": r"services\s+agreement|statement\s+of\s+work|\bservices\b|contractor|vendor|supplier",
}


def detect_type(text: str) -> str:
    head = text[:1500]
    for kind in ("nda", "lease", "employment", "saas", "msa"):
        if re.search(TYPE_HINTS[kind], head, re.I):
            return kind
    scores = {k: len(re.findall(v, text, re.I)) for k, v in TYPE_HINTS.items()}
    return max(scores, key=lambda k: scores[k]) if any(scores.values()) else "msa"


def missing_clauses(text: str, kind: str) -> list[str]:
    items = dict(COMMON)
    items.update(CHECKLISTS[kind])
    return [name for name, pat in items.items() if not re.search(pat, text, re.I)]


# --------------------------------------------------------------------------- main analysis

SEV_ORDER = {"high": 0, "medium": 1, "low": 2, "info": 3}


def analyse(text: str, kind: str = "auto") -> dict:
    kind = detect_type(text) if kind == "auto" else kind
    flags = []
    for c in split_clauses(text):
        hits = []
        for rule in RULES:
            r = rule(c["text"])
            if r:
                hits.append(r)
        hits += rule_misc(c["text"])
        for h in hits:
            excerpt = re.sub(r"\s+", " ", c["text"])
            h.update(
                {
                    "section": c["section"],
                    "line": c["line"],
                    "excerpt": excerpt if len(excerpt) <= 220 else excerpt[:217] + "...",
                }
            )
            flags.append(h)
    cats = {f["category"] for f in flags}
    if "limitation-of-liability" not in cats and kind in ("msa", "saas"):
        flags.append(
            {
                "category": "limitation-of-liability",
                "severity": "high",
                "section": "",
                "line": 0,
                "note": "no limitation of liability clause found",
                "excerpt": "",
                "suggestion": "Add a mutual cap on liability and an exclusion of indirect loss.",
            }
        )
    flags.sort(key=lambda f: (SEV_ORDER[f["severity"]], f["line"]))
    return {"type": kind, "flags": flags, "missing": missing_clauses(text, kind)}


def to_markdown(result: dict) -> str:
    lines = [
        f"Contract type: {result['type']}",
        "",
        "| # | Section | Severity | Issue | Clause excerpt | Suggestion |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for i, f in enumerate(result["flags"], 1):
        cells = [
            str(i),
            f["section"] or (f"line {f['line']}" if f["line"] else "-"),
            f["severity"].upper(),
            f"{f['category']}: {f['note']}",
            f["excerpt"] or "-",
            f["suggestion"],
        ]
        lines.append("| " + " | ".join(c.replace("|", "/") for c in cells) + " |")
    lines.append("")
    if result["missing"]:
        lines.append("Missing standard clauses:")
        lines += [f"- [ ] {m}" for m in result["missing"]]
    else:
        lines.append("Missing standard clauses: none detected")
    lines += ["", "Automated first pass, not legal advice. Have a qualified lawyer review before signing."]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("path", help="contract file (.txt, .md or .docx), or - for stdin")
    p.add_argument(
        "--type",
        choices=["auto", "nda", "msa", "saas", "employment", "lease"],
        default="auto",
        help="contract type for the missing-clause checklist (default: auto-detect)",
    )
    p.add_argument(
        "--min-severity", choices=["info", "low", "medium", "high"], default="info", help="hide flags below this level"
    )
    p.add_argument("--json", action="store_true", help="print JSON")
    args = p.parse_args(argv)
    try:
        text = read_document(args.path)
    except (OSError, KeyError, zipfile.BadZipFile, ET.ParseError, ValueError, UnicodeDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    result = analyse(text, args.type)
    limit = SEV_ORDER[args.min_severity]
    result["flags"] = [f for f in result["flags"] if SEV_ORDER[f["severity"]] <= limit]
    if args.json:
        result["disclaimer"] = "Automated first pass, not legal advice."
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(to_markdown(result))
    high = any(f["severity"] == "high" for f in result["flags"])
    return 1 if high or result["missing"] else 0


if __name__ == "__main__":
    sys.exit(main())
