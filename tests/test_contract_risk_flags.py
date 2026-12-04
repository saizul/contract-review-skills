import json

import pytest

from conftest import FIXTURES, load_script, make_docx, run_script

SKILL, SCRIPT = "contract-risk-flags", "risk_flags.py"
rf = load_script(SKILL, SCRIPT)


def by_cat(result):
    return {f["category"]: f for f in result["flags"]}


def test_messy_msa_flags():
    r = rf.analyse((FIXTURES / "msa-messy.txt").read_text())
    c = by_cat(r)
    assert r["type"] == "msa"
    assert c["limitation-of-liability"]["severity"] == "high"
    assert c["indemnity"]["severity"] == "high" and "one-sided" in c["indemnity"]["note"]
    assert c["auto-renewal"]["severity"] == "high" and "90 days" in c["auto-renewal"]["note"]
    assert c["late-fees"]["severity"] == "high" and "24% a year" in c["late-fees"]["note"]
    assert c["ip-assignment"]["severity"] == "high"
    assert c["non-compete"]["severity"] == "high" and "24 months" in c["non-compete"]["note"]
    assert c["payment-terms"]["note"] == "payment due in 60 days"
    assert c["confidentiality-term"]["severity"] == "medium"
    assert c["termination-for-convenience"]["section"] == "8.1"
    assert "Bangladesh" in c["governing-law"]["note"] and "Dhaka" in c["governing-law"]["note"]
    assert "exclusivity" not in c  # "exclusive jurisdiction" is not exclusivity
    assert "force majeure" in r["missing"] and "entire agreement" in r["missing"]


def test_clean_nda():
    r = rf.analyse((FIXTURES / "nda-clean.md").read_text())
    assert r["type"] == "nda" and r["missing"] == []
    assert not [f for f in r["flags"] if f["severity"] == "high"]
    assert "England and Wales" in by_cat(r)["governing-law"]["note"]


@pytest.mark.parametrize(
    ("clause", "category", "severity"),
    [
        ("Each Party shall indemnify the other against third-party claims.", "indemnity", "low"),
        (
            "The aggregate liability of either party shall not exceed the fees paid in 12 months.",
            "limitation-of-liability",
            "info",
        ),
        ("The Provider may modify these terms at any time by posting a new version.", "unilateral-amendment", "high"),
        ("The Distributor shall be the exclusive distributor in Bangladesh.", "exclusivity", "medium"),
        (
            "Either party may terminate this Agreement for convenience on 30 days notice.",
            "termination-for-convenience",
            "low",
        ),
        ("The Company may terminate at any time without cause.", "termination-for-convenience", "high"),
        ("The Employee shall not solicit clients for 6 months after leaving.", "non-solicitation", "low"),
        (
            "The Supplier hereby assigns all IP, excluding pre-existing materials, upon full payment.",
            "ip-assignment",
            "medium",
        ),
        ("Overdue amounts bear interest at 8% per annum.", "late-fees", "low"),
        ("Late delivery incurs liquidated damages of 1% per week.", "liquidated-damages", "medium"),
        ("The director shall personally guarantee all payments.", "personal-guarantee", "high"),
        ("The Customer shall pay within net 90 of invoice date.", "payment-terms", "medium"),
        ("Information shall remain confidential for 3 years after termination.", "confidentiality-term", "info"),
    ],
)
def test_single_clause_rules(clause, category, severity):
    r = rf.analyse("1. Clause\n1.1 " + clause, "nda")
    cats = {(f["category"], f["severity"]) for f in r["flags"]}
    assert (category, severity) in cats, r["flags"]


def test_quantities_and_type_detection():
    assert rf.quantities("ninety (90) days and 6 months and two years") == [(90, "day"), (6, "month"), (2, "year")]
    assert rf.detect_type("RESIDENTIAL LEASE between the Landlord and the Tenant") == "lease"
    assert rf.detect_type("EMPLOYMENT CONTRACT. Salary and probation.") == "employment"
    assert rf.detect_type("Subscription terms for the platform") == "saas"


def test_missing_liability_cap_for_saas():
    r = rf.analyse("1. Subscription\n1.1 The Customer subscribes to the platform with uptime of 99.9%.", "saas")
    assert any(f["category"] == "limitation-of-liability" and f["line"] == 0 for f in r["flags"])
    assert "security" in r["missing"]


def test_markdown_has_disclaimer():
    out = rf.to_markdown(rf.analyse((FIXTURES / "nda-clean.md").read_text()))
    assert "not legal advice" in out and "| # | Section |" in out


def test_cli_json_docx_and_filters(tmp_path):
    r = run_script(SKILL, SCRIPT, str(FIXTURES / "msa-messy.txt"), "--json", "--min-severity", "high")
    data = json.loads(r.stdout)
    assert r.returncode == 1 and {f["severity"] for f in data["flags"]} == {"high"}
    assert "not legal advice" in data["disclaimer"]
    path = make_docx(tmp_path / "c.docx", ["Mutual NDA", "Liability shall be unlimited."])
    r2 = run_script(SKILL, SCRIPT, str(path), "--type", "msa")
    assert r2.returncode == 1 and "uncapped liability" in r2.stdout
    assert run_script(SKILL, SCRIPT, str(FIXTURES / "nda-clean.md")).returncode == 0
    assert run_script(SKILL, SCRIPT, str(tmp_path / "nope.txt")).returncode == 2
