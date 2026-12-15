"""Hardening for a public line: every response says how browsers may use it, and the API explorer is off."""

from fastapi.testclient import TestClient

from under150.api.app import app

HEADERS = {
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer",  # report ids ride in page URLs
    "x-frame-options": "DENY",
    "content-security-policy": "frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self'",
}


def test_pages_api_and_errors_carry_the_security_headers():
    c = TestClient(app)
    for path in ["/", "/practice.html", "/trainer", "/api/scenarios", "/healthz", "/no-such-page"]:
        r = c.get(path)
        assert {k: r.headers.get(k) for k in HEADERS} == HEADERS, path


def test_the_api_explorer_is_not_served():
    c = TestClient(app)
    assert [c.get(p).status_code for p in ["/docs", "/redoc", "/openapi.json"]] == [404, 404, 404]
