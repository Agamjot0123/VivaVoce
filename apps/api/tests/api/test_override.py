"""D68 — an instructor adjusts a question's mark; totals, band and report follow; the student sees the reason."""
from tests.conftest import login

URL = "/api/v1/vivas/VIVA-DEMO-06"


async def test_instructor_override_recomputes_and_is_visible(client):
    await login(client, "instructor")
    before = (await client.get(f"{URL}/report")).json()
    q = next(x for x in before["questions"] if x["score"] is not None and x["score"] < 4)
    put = lambda body: client.put(f"{URL}/questions/{q['id']}/override", json=body)  # noqa: E731

    assert (await put({"score": 4})).status_code == 422                  # a reason is required
    assert (await put({"score": 5, "note": "x"})).status_code == 422     # 0–4 only

    r = await put({"score": 4, "note": "Explained the retry loop well in person."})
    assert r.status_code == 200, r.text
    after = r.json()
    adj = next(x for x in after["questions"] if x["id"] == q["id"])
    assert adj["score"] == 4 and adj["computed_score"] == q["score"]
    assert adj["override_note"] == "Explained the retry loop well in person."
    assert after["total_score"] >= before["total_score"]

    # the cohort reads the stored total
    rows = {x["code"]: x for x in (await client.get("/api/v1/cohort")).json()["rows"]}
    assert rows["VIVA-DEMO-06"]["total_score"] == after["total_score"]

    # clearing restores the examiner's mark
    cleared = (await put({"score": None})).json()
    assert cleared["total_score"] == before["total_score"]
    assert next(x for x in cleared["questions"] if x["id"] == q["id"])["override_note"] is None


async def test_students_cannot_override(client):
    await login(client, "instructor")
    qid = (await client.get(f"{URL}/report")).json()["questions"][0]["id"]
    await login(client, "student")
    r = await client.put(f"/api/v1/vivas/VIVA-DEMO-01/questions/{qid}/override", json={"score": 4, "note": "me"})
    assert r.status_code == 403
