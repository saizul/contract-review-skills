import json

from conftest import FIXTURES, load_script, make_docx, run_script

SKILL, SCRIPT = "contract-crossref-check", "crossref_check.py"
cr = load_script(SKILL, SCRIPT)


def kinds(result):
    return {(f["type"], f["ref"]) for f in result["findings"]}


def test_messy_contract():
    r = cr.check((FIXTURES / "msa-messy.txt").read_text())
    k = kinds(r)
    assert ("missing-section", "9.2") in k
    assert ("missing-attachment", "Schedule C") in k
    assert ("duplicate-number", "3.4") in k
    assert ("numbering-gap", "3.3") in k
    assert ("numbering-gap", "9.2") in k
    assert ("missing-section", "3.4") not in k
    assert r["attachments"] == ["Schedule A", "Schedule B"]


def test_clean_nda():
    r = cr.check((FIXTURES / "nda-clean.md").read_text())
    assert r["findings"] == [] and r["sections"] == 15


def test_ranges_lists_and_subitems():
    text = "\n".join(
        [
            "1. Scope",
            "1.1 The Supplier provides services under Sections 1.2 to 1.3 and Section 2(b).",
            "1.2 Fees apply.",
            "1.3 Taxes apply.",
            "2. Liability",
            "(a) First item.",
            "(c) Third item.",
            "See Sections 1.1, 1.2 or 4.1 and section 2(d). Exhibit 1 and Annex B apply.",
            "EXHIBIT 1",
        ]
    )
    r = cr.check(text)
    k = kinds(r)
    assert ("missing-section", "4.1") in k
    assert ("missing-subitem", "2(d)") in k
    assert ("missing-subitem", "2(b)") in k
    assert ("subitem-gap", "2(c)") in k
    assert ("missing-attachment", "Annex B") in k
    assert ("missing-attachment", "Exhibit 1") not in k


def test_top_level_reference_valid_when_subsections_exist():
    r = cr.check("4.1 Payment terms apply.\n4.2 Late fees apply as in Section 4.")
    assert not [f for f in r["findings"] if f["type"] == "missing-section"]


def test_unreferenced_attachment_and_no_numbering():
    r = cr.check("Plain text without numbers.\nSCHEDULE A - PRICES")
    k = {f["type"] for f in r["findings"]}
    assert {"unreferenced-attachment", "no-numbering"} <= k


def test_docx_auto_numbering(tmp_path):
    path = make_docx(
        tmp_path / "n.docx",
        [
            ("Definitions", 1, 0),
            ("Terms are defined here.", 1, 1),
            ("Payment", 1, 0),
            ("The Client pays as set out in Section 2.3.", 1, 1),
            ("Interest applies under Section 1.1.", 1, 1),
        ],
    )
    r = run_script(SKILL, SCRIPT, str(path), "--json", "--outline")
    data = json.loads(r.stdout)
    assert data["outline"] == ["1", "1.1", "2", "2.1", "2.2"]
    assert [f["ref"] for f in data["findings"]] == ["2.3"]
    assert r.returncode == 1


def test_cli(tmp_path):
    r = run_script(SKILL, SCRIPT, str(FIXTURES / "msa-messy.txt"), "--outline")
    assert r.returncode == 1 and "outline: 1 1.1" in r.stdout and "Schedule C" in r.stdout
    assert run_script(SKILL, SCRIPT, str(FIXTURES / "nda-clean.md")).returncode == 0
    bad = tmp_path / "bad.docx"
    bad.write_text("not a zip")
    assert run_script(SKILL, SCRIPT, str(bad)).returncode == 2
