"""Stretch S1/S2/S5 — cohort dashboard, ownership context and CSV export."""
import csv
import io

from app.services.cohort import _cell, ownership_note
from tests.conftest import login


async def test_cohort_is_instructor_only(client):
    await login(client, "student")
    assert (await client.get("/api/v1/cohort")).status_code == 403
    assert (await client.get("/api/v1/cohort.csv")).status_code == 403


async def test_cohort_has_seeded_class_stats_and_gaps(client):
    await login(client, "instructor")
    c = (await client.get("/api/v1/cohort")).json()
    rows = {r["code"]: r for r in c["rows"]}
    assert {"VIVA-DEMO-01", "VIVA-DEMO-02", "VIVA-DEMO-05"} <= rows.keys()
    assert rows["VIVA-DEMO-01"]["total_score"] == 10
    assert rows["VIVA-DEMO-02"]["band"] == "Viva-ready"
    assert set(rows["VIVA-DEMO-01"]["criteria"]) == {"design", "walkthrough", "tradeoff", "failure"}
    assert c["stats"]["completed"] >= 6 and 0 < c["stats"]["viva_ready_pct"] < 1
    scores = [r["total_score"] for r in c["rows"]]
    assert scores == sorted(scores, reverse=True)
    # every reported gap is missed by >= 30% of the vivas that asked it
    assert c["gaps"] and all(g["missed"] / g["asked"] >= 0.3 for g in c["gaps"])
    assert any(g["pattern"] == "*/eta.py" for g in c["gaps"])
    # S2: context, never an accusation
    assert rows["VIVA-DEMO-01"]["ownership_note"].startswith("Context for your examiner")
    assert rows["VIVA-DEMO-05"]["ownership_note"].startswith("Worth a closer look")
    assert rows["VIVA-DEMO-04"]["ownership_note"] is None          # no GitHub username given


async def test_cohort_csv_export(client):
    await login(client, "instructor")
    r = await client.get("/api/v1/cohort.csv")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(r.text)))
    arjun = next(x for x in rows if x["viva_code"] == "VIVA-DEMO-01")
    assert arjun["student"] == "Arjun Mehta" and arjun["total_score_of_16"] == "10" and arjun["failure"] == "0.00"


def test_csv_cells_cannot_run_formulas():
    assert _cell("=HYPERLINK(\"x\")") == "'=HYPERLINK(\"x\")"
    assert _cell("@SUM(A1)").startswith("'") and _cell("Priya") == "Priya" and _cell(None) == ""


def test_ownership_note_wording():
    contributors = [{"login": "a", "commits": 3}]
    assert ownership_note(None, None, contributors) is None
    assert ownership_note(0.0, "b", contributors).startswith("Worth a closer look")
    assert ownership_note(1.0, "a", contributors) == "Context for your examiner: 100% of recent commits"
