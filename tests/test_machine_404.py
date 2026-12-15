from fastapi.testclient import TestClient

from under150.api.app import app


def test_unknown_machine_paths_stay_json_and_pages_get_the_404_page():
    c = TestClient(app)
    for p in ("/api/no-such-thing", "/api", "/twiml/nope", "/ws/nope"):
        r = c.get(p)
        assert r.status_code == 404 and r.json() == {"detail": "Not Found"}, p
    for p in ("/no/such/page", "/apix", "/practice.htm"):
        r = c.get(p)
        assert r.status_code == 404 and "Page not found" in r.text, p
    assert c.get("/api/scenarios").status_code == 200 and c.get("/practice.html").status_code == 200
