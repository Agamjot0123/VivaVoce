from tests.conftest import login


async def test_health(client):
    r = await client.get("/healthz")
    assert r.status_code == 200 and r.json()["db"] is True


async def test_login_and_me(client):
    r = await client.post("/api/v1/auth/login", json={"email": "arjun@demo.vivavoce.app", "password": "demo1234"})
    assert r.status_code == 200 and r.json()["role"] == "student"
    assert (await client.get("/api/v1/auth/me")).json()["name"] == "Arjun Mehta"


async def test_wrong_password_problem_json(client):
    r = await client.post("/api/v1/auth/login", json={"email": "arjun@demo.vivavoce.app", "password": "nope"})
    assert r.status_code == 401
    assert r.headers["content-type"].startswith("application/problem+json")
    body = r.json()
    assert body["code"] == "auth.invalid_credentials" and body["request_id"]


async def test_me_without_cookie(client):
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_require_role(client):
    await login(client, "instructor")
    r = await client.post("/api/v1/vivas", json={"repo_url": "https://github.com/a/b", "report_document_id": "x"})
    assert r.status_code == 403


async def test_preview_from_cache_and_bad_url(client):
    await login(client, "student")
    r = await client.get("/api/v1/repos/preview", params={"url": "https://github.com/vivavoce-demo/campus-canteen-queue"})
    assert r.status_code == 200 and r.json()["name"] == "campus-canteen-queue"
    r = await client.get("/api/v1/repos/preview", params={"url": "https://gitlab.com/x/y"})
    assert r.status_code == 422
