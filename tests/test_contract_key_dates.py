import datetime as dt
import json

from conftest import FIXTURES, load_script, make_docx, run_script

SKILL, SCRIPT = "contract-key-dates", "key_dates.py"
kd = load_script(SKILL, SCRIPT)


def test_messy_msa_dates_and_deadlines():
    r = kd.extract((FIXTURES / "msa-messy.txt").read_text())
    assert r["effective_date"] == "2026-01-15"
    deadlines = {d["label"]: d["date"] for d in r["computed_deadlines"]}
    assert deadlines["expiry (computed)"] == "2028-01-14"
    assert deadlines["non-renewal notice deadline (computed)"] == "2027-10-16"
    kinds = {d["text"]: d["kind"] for d in r["durations"]}
    assert kinds["one (1) year"] == "renewal-term"
    assert kinds["ninety (90) days"] == "notice-period"
    assert kinds["twenty-four (24) months"] == "restriction"
    assert kinds["sixty (60) days"] == "payment-period"
    amounts = {(m["amount"], m["currency"]) for m in r["amounts"]}
    assert amounts == {(150000.0, "BDT"), (5000.0, "USD")}
    assert {"date": "2026-02-01", "label": "payment"}.items() <= next(
        d for d in r["dates"] if d["date"] == "2026-02-01"
    ).items()


def test_leap_year_expiry():
    r = kd.extract((FIXTURES / "nda-clean.md").read_text())
    assert r["effective_date"] == "2026-03-01"
    assert r["computed_deadlines"][0]["date"] == "2028-02-29"


def test_date_formats():
    s = "Signed 3rd day of March, 2026; due March 5, 2026; then 07/04/2026 and 2026-12-31 and 31.01.2027."
    got = [d.isoformat() for d, _ in kd.parse_dates(s)]
    assert got == ["2026-12-31", "2026-03-03", "2026-03-05", "2026-04-07", "2027-01-31"]
    assert [d.isoformat() for d, _ in kd.parse_dates("07/04/2026", monthfirst=True)] == ["2026-07-04"]
    assert [d.isoformat() for d, _ in kd.parse_dates("13/25/2026 or 25/13/2026")] == []
    assert [d.isoformat() for d, _ in kd.parse_dates("০১/০২/২০২৬")] == ["2026-02-01"]


def test_bangla_money():
    m = kd.parse_money("মূল্য ৳ ৫,০০,০০০; 2.5 crore Tk; Tk. 50,000; 5 lakh taka; $1,200.50; EUR 900; £300")
    got = [(x["amount"], x["currency"]) for x in m]
    assert (500000.0, "BDT") in got and (25000000.0, "BDT") in got and (50000.0, "BDT") in got
    assert (500000.0, "BDT") in got and (1200.5, "USD") in got and (900.0, "EUR") in got and (300.0, "GBP") in got


def test_month_arithmetic():
    assert kd.add_duration(dt.date(2026, 1, 31), 1, "month") == dt.date(2026, 2, 28)
    assert kd.sub_duration(dt.date(2026, 3, 31), 1, "month") == dt.date(2026, 2, 28)
    assert kd.sub_duration(dt.date(2026, 1, 10), 2, "week") == dt.date(2025, 12, 27)


def test_business_days_flag():
    d = kd.parse_durations("within ten (10) business days")
    assert d[0]["value"] == 10 and d[0]["business_days"] is True


def test_ics_and_csv(tmp_path):
    ics, csvf = tmp_path / "c.ics", tmp_path / "c.csv"
    r = run_script(
        SKILL,
        SCRIPT,
        str(FIXTURES / "msa-messy.txt"),
        "--ics",
        str(ics),
        "--csv",
        str(csvf),
        "--title",
        "Acme MSA",
        "--remind-days",
        "30",
    )
    assert r.returncode == 0 and "wrote" in r.stdout
    cal = ics.read_bytes().decode()
    assert cal.startswith("BEGIN:VCALENDAR\r\n") and cal.count("BEGIN:VEVENT") == 4
    assert "DTSTART;VALUE=DATE:20271016" in cal and "TRIGGER:-P30D" in cal and "SUMMARY:Acme MSA" in cal
    assert all(len(line.encode()) <= 75 for line in cal.split("\r\n"))
    rows = csvf.read_text().splitlines()
    assert rows[0] == "type,value,label,line,context" and any(r.startswith("amount,150000 BDT") for r in rows)


def test_cli_json_effective_override_and_errors(tmp_path):
    r = run_script(SKILL, SCRIPT, str(FIXTURES / "msa-messy.txt"), "--json", "--effective", "2026-02-01")
    data = json.loads(r.stdout)
    assert data["effective_date"] == "2026-02-01"
    assert data["computed_deadlines"][0]["date"] == "2028-01-31"
    out = run_script(SKILL, SCRIPT, "-", "--csv", "-", stdin="Fee BDT 100 due 1 May 2026.")
    assert out.returncode == 0 and out.stdout.startswith("type,value")
    assert run_script(SKILL, SCRIPT, "-", stdin="nothing here").returncode == 1
    assert run_script(SKILL, SCRIPT, "x.txt", "--effective", "not-a-date").returncode == 2
    path = make_docx(tmp_path / "d.docx", ["This lease starts on 1 July 2026 for a term of 11 months."])
    d = json.loads(run_script(SKILL, SCRIPT, str(path), "--json").stdout)
    assert d["effective_date"] == "2026-07-01" and d["computed_deadlines"][0]["date"] == "2027-05-31"
