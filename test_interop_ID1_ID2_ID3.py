"""
Interoperability tests — test only interface.md-specified behavior.
Run against any compliant server by setting SERVER_URL env var.
"""
import io
import os
import uuid

import requests
from PIL import Image

BASE_URL = os.environ.get("SERVER_URL", "http://localhost:5000")


def _fresh_user():
    return f"u_{uuid.uuid4().hex[:10]}", "Pass_1234!"


def _png():
    img = Image.new("RGB", (32, 32), color=(80, 120, 160))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def test_interop_full_lifecycle():
    """Register -> login -> classify PNG -> logout full flow."""
    username, password = _fresh_user()

    r = requests.post(f"{BASE_URL}/register", json={"username": username, "password": password}, timeout=10)
    assert r.status_code == 201, f"register failed: {r.text}"

    r = requests.post(f"{BASE_URL}/login", json={"username": username, "password": password}, timeout=10)
    assert r.status_code == 200, f"login failed: {r.text}"
    token = r.json()["token"]
    assert token

    r = requests.post(
        f"{BASE_URL}/classifier",
        headers={"Authorization": f"Bearer {token}"},
        files={"image": ("photo.png", _png(), "image/png")},
        timeout=60,
    )
    assert r.status_code == 200, f"classifier failed: {r.text}"
    assert "matches" in r.json()

    r = requests.post(f"{BASE_URL}/logout", headers={"Authorization": f"Bearer {token}"}, timeout=10)
    assert r.status_code == 200, f"logout failed: {r.text}"


def test_interop_auth_required():
    """Protected endpoints return 401 with spec-shaped error body when token absent."""
    for method, url in [
        ("POST", f"{BASE_URL}/classifier"),
        ("GET",  f"{BASE_URL}/status"),
        ("POST", f"{BASE_URL}/logout"),
    ]:
        r = requests.request(method, url, timeout=10)
        assert r.status_code == 401, f"{method} {url} expected 401, got {r.status_code}"
        assert r.headers.get("Content-Type", "").startswith("application/json"), f"{url} wrong Content-Type"
        body = r.json()
        assert "error" in body, f"{url} missing 'error' key"
        assert body["error"]["http_status"] == 401, f"{url} error.http_status mismatch"


def test_interop_classifier_response_schema():
    """Classifier 200 response has valid matches: name str, score in (0,1], sum in [0,1]."""
    username, password = _fresh_user()
    requests.post(f"{BASE_URL}/register", json={"username": username, "password": password}, timeout=10)
    token = requests.post(f"{BASE_URL}/login", json={"username": username, "password": password}, timeout=10).json()["token"]

    r = requests.post(
        f"{BASE_URL}/classifier",
        headers={"Authorization": f"Bearer {token}"},
        files={"image": ("pic.png", _png(), "image/png")},
        timeout=60,
    )
    assert r.status_code == 200
    matches = r.json()["matches"]
    assert isinstance(matches, list) and len(matches) > 0
    for m in matches:
        assert isinstance(m["name"], str) and m["name"]
        assert isinstance(m["score"], (int, float))
        assert 0 < m["score"] <= 1.0, f"score out of range: {m['score']}"
    assert sum(m["score"] for m in matches) <= 1.0 + 1e-9


def test_interop_status_schema():
    """GET /status returns correct schema with api_version == 1."""
    username, password = _fresh_user()
    requests.post(f"{BASE_URL}/register", json={"username": username, "password": password}, timeout=10)
    token = requests.post(f"{BASE_URL}/login", json={"username": username, "password": password}, timeout=10).json()["token"]

    r = requests.get(f"{BASE_URL}/status", headers={"Authorization": f"Bearer {token}"}, timeout=10)
    assert r.status_code == 200
    s = r.json()["status"]
    assert isinstance(s["uptime"], (int, float)) and s["uptime"] >= 0
    assert isinstance(s["processed"]["success"], int) and s["processed"]["success"] >= 0
    assert isinstance(s["processed"]["fail"], int) and s["processed"]["fail"] >= 0
    assert s["health"] in ("ok", "error")
    assert s["api_version"] == 1


def test_interop_error_body_invariant():
    """409 on duplicate register and 400 on missing fields both return matching http_status in error body."""
    username, password = _fresh_user()
    requests.post(f"{BASE_URL}/register", json={"username": username, "password": password}, timeout=10)

    # duplicate -> 409
    r = requests.post(f"{BASE_URL}/register", json={"username": username, "password": password}, timeout=10)
    assert r.status_code == 409
    assert r.headers.get("Content-Type", "").startswith("application/json")
    body = r.json()
    assert body["error"]["http_status"] == 409

    # missing fields -> 400
    r = requests.post(f"{BASE_URL}/register", json={"username": username}, timeout=10)
    assert r.status_code == 400
    assert r.headers.get("Content-Type", "").startswith("application/json")
    assert r.json()["error"]["http_status"] == 400
