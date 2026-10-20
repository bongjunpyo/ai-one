from server.core.deps import get_db
from tests.api.dbutil import UNREACHABLE, override_db, session_factory


def test_health_ok(client, seeded):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "db": True}


def test_health_db_down_still_200(app, client):
    app.dependency_overrides[get_db] = override_db(session_factory(UNREACHABLE))
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "db": False}


def test_health_needs_no_cookie(client):
    client.cookies.clear()
    assert client.get("/api/v1/health").status_code == 200
