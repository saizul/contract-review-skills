import json

from conftest import FIXTURES, load_script, make_docx, run_script

SKILL, SCRIPT = "contract-defined-terms", "defined_terms.py"
dt = load_script(SKILL, SCRIPT)


def types(result):
    return {(f["type"], f["term"]) for f in result["findings"]}


def test_messy_contract_findings():
    r = dt.analyse((FIXTURES / "msa-messy.txt").read_text())
    t = types(r)
    assert ("defined-twice", "Services") in t
    assert ("defined-unused", "Affiliate") in t
    assert ("defined-unused", "Fees") in t
    assert ("used-undefined", "Effective Date") in t
    assert ("used-undefined", "Service Levels") in t
    assert ("inconsistent-capitalisation", "Confidential Information") in t
    terms = {x["term"] for x in r["terms"]}
    assert {"Agreement", "Client", "Vendor", "Party", "Parties", "Deliverables"} <= terms


def test_no_false_positives_for_possessives_and_headings():
    r = dt.analyse((FIXTURES / "msa-messy.txt").read_text())
    t = types(r)
    assert not any(term.endswith("'s") for _, term in t)
    assert ("inconsistent-capitalisation", "Agreement") not in t  # only the all-caps title


def test_clean_nda_has_no_serious_findings():
    r = dt.analyse((FIXTURES / "nda-clean.md").read_text())
    assert all(f["severity"] == "low" for f in r["findings"]), r["findings"]


def test_definition_styles():
    text = (
        '“Fees” shall mean the charges. "Term" has the meaning given in clause 2. '
        'Example Ltd (hereinafter the "Supplier") and Buyer Ltd ("Buyer") agree. '
        "The Supplier invoices Fees to the Buyer for the Term."
    )
    r = dt.analyse(text)
    assert {x["term"] for x in r["terms"]} == {"Fees", "Term", "Supplier", "Buyer"}
    assert not [f for f in r["findings"] if f["type"] in ("defined-unused", "used-undefined")]


def test_plural_links_to_singular():
    r = dt.analyse('"Party" means a signatory. The Parties agree that each Party may act.')
    assert not [f for f in r["findings"] if f["type"] == "defined-unused"]


def test_ignore_option():
    r = dt.analyse("The Business Day rule applies on the Business Day.", {"Business Day"})
    assert not r["findings"]


def test_docx_input(tmp_path):
    path = make_docx(tmp_path / "c.docx", ['"Goods" means the products.', "The Seller ships the Goods."])
    r = run_script(SKILL, SCRIPT, str(path), "--json")
    data = json.loads(r.stdout)
    assert r.returncode == 1
    assert any(f["term"] == "Seller" and f["type"] == "used-undefined" for f in data["findings"])


def test_docx_with_doctype_rejected(tmp_path):
    import zipfile

    p = tmp_path / "evil.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><x/>')
    r = run_script(SKILL, SCRIPT, str(p))
    assert r.returncode == 2 and "DOCTYPE" in r.stderr


def test_cli_text_and_exit_codes(tmp_path):
    r = run_script(SKILL, SCRIPT, str(FIXTURES / "msa-messy.txt"), "--list", "--min-severity", "high")
    assert r.returncode == 1 and "defined-twice" in r.stdout and "Affiliate: defined line" in r.stdout
    clean = tmp_path / "ok.txt"
    clean.write_text('"Goods" means the products. The Goods are delivered.')
    assert run_script(SKILL, SCRIPT, str(clean)).returncode == 0
    assert run_script(SKILL, SCRIPT, str(tmp_path / "missing.txt")).returncode == 2
    stdin = run_script(SKILL, SCRIPT, "-", "--json", stdin='"X Item" means a thing. The X Item is here.')
    assert stdin.returncode == 0 and json.loads(stdin.stdout)["terms"][0]["uses"] == 1
