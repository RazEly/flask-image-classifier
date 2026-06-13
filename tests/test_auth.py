import io

import requests
from PIL import Image

from tests.conftest import BASE_URL


PROTECTED = [
    ("POST", "/classifier"),
    ("GET", "/status"),
    ("POST", "/logout"),
]


def test_malformed_auth_header_rejected():
    """spec line 36: a missing, *malformed*, or invalid token SHALL return 401.

    Only missing + invalid-token are covered elsewhere; these headers are present
    but not the Bearer scheme.
    """
    bad_headers = [
        {"Authorization": "Bearer"},        # scheme only, no token
        {"Authorization": "token123"},      # no scheme
        {"Authorization": "Basic abc123"},  # wrong scheme
    ]
    for method, path in PROTECTED:
        for h in bad_headers:
            r = requests.request(method, f"{BASE_URL}{path}", headers=h, timeout=10)
            assert r.status_code == 401, f"{method} {path} {h} -> {r.status_code}"
            assert r.json()["error"]["http_status"] == 401


def test_error_responses_are_json():
    """spec line 46: every response SHALL have Content-Type=application/json — including errors."""
    r = requests.get(f"{BASE_URL}/status", timeout=10)  # 401
    assert r.status_code == 401
    assert r.headers["Content-Type"].startswith("application/json")

    r = requests.get(f"{BASE_URL}/login", timeout=10)  # 405
    assert r.status_code == 405
    assert r.headers["Content-Type"].startswith("application/json")


def test_no_redirects():
    """spec line 15: clients MUST NOT follow redirects — the server must not emit 3xx."""
    checks = [
        ("POST", "/register"),
        ("POST", "/login"),
        ("GET", "/status"),
        ("POST", "/classifier"),
    ]
    for method, path in checks:
        r = requests.request(method, f"{BASE_URL}{path}", allow_redirects=False, timeout=10)
        assert not (300 <= r.status_code < 400), f"{method} {path} redirected: {r.status_code}"


def test_unknown_route_returns_spec_error_body():
    """spec lines 46-50: error responses carry the {"error":{...}} body, even for 404."""
    r = requests.get(f"{BASE_URL}/no_such_endpoint", timeout=10)
    assert r.status_code == 404
    assert r.headers["Content-Type"].startswith("application/json")
    assert r.json()["error"]["http_status"] == 404
