"""
Interoperability tests — test only interface.md-specified behavior.
Run against any compliant server by setting SERVER_URL env var.
"""
import io
import os
import struct
import uuid
import zlib

import requests

BASE_URL = os.environ.get("SERVER_URL", "http://localhost:5000")
ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def _fresh_user():
    return f"u_{uuid.uuid4().hex[:10]}", "Pass_1234!"


def _png():
    with open(os.path.join(ASSETS_DIR, "sample.png"), "rb") as f:
        return f.read()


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


def test_interop_options_method_rejected():
    """OPTIONS is not a supported method; spec lines 44-46 require every response to be a
    JSON error body with Content-Type application/json. Flask's automatic OPTIONS handling
    otherwise returns 200 text/html with an empty body and bypasses auth.
    """
    for path in ["/classifier", "/status", "/logout", "/login", "/register"]:
        r = requests.options(f"{BASE_URL}{path}", timeout=10)
        assert r.status_code == 405, f"OPTIONS {path} expected 405, got {r.status_code}"
        assert r.headers.get("Content-Type", "").startswith("application/json"), f"OPTIONS {path} not JSON"
        assert r.json()["error"]["http_status"] == 405, f"OPTIONS {path} bad error body"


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


# A valid 1x1 GIF (magic bytes "GIF89a"). Pillow decodes it by content, not by
# the filename we attach — so it exercises the suffix-only format check.
_TINY_GIF = (
    b"GIF89a\x01\x00\x01\x00\x80\x00\x00\xff\xff\xff\x00\x00\x00!"
    b"\xf9\x04\x00\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
)


def _png_chunk(typ: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + typ + data + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)


def _png_with_dims(w: int, h: int) -> bytes:
    """Tiny on-disk PNG whose IHDR declares huge dimensions (decompression bomb)."""
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = _png_chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    idat = _png_chunk(b"IDAT", zlib.compress(b"\x00" * 16))
    iend = _png_chunk(b"IEND", b"")
    return sig + ihdr + idat + iend


def _authed_headers():
    username, password = _fresh_user()
    requests.post(f"{BASE_URL}/register", json={"username": username, "password": password}, timeout=10)
    token = requests.post(f"{BASE_URL}/login", json={"username": username, "password": password}, timeout=10).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_interop_image_format_spoofing():
    """spec: 'Supported image types SHALL be PNG and JPEG.'

    A GIF payload sent with a '.png' filename + image/png content-type must be
    rejected (400). The server validates the filename suffix only, then lets
    Pillow decode by magic bytes, so it currently accepts the GIF -> 200.
    EXPECTED TO FAIL on current codebase: documents the suffix-only-validation hole.
    """
    headers = _authed_headers()
    r = requests.post(
        f"{BASE_URL}/classifier",
        headers=headers,
        files={"image": ("evil.png", _TINY_GIF, "image/png")},
        timeout=30,
    )
    assert r.status_code == 400, f"GIF-as-PNG accepted (status {r.status_code}); format not content-validated"
    assert r.json()["error"]["http_status"] == 400


def test_interop_decompression_bomb():
    """A small PNG declaring enormous pixel dimensions must not be decoded into memory.

    Pillow's decompression-bomb guard should make the server return 400, not OOM/hang.
    """
    headers = _authed_headers()
    bomb = _png_with_dims(30000, 30000)  # 9e8 px, well past Pillow's default guard
    r = requests.post(
        f"{BASE_URL}/classifier",
        headers=headers,
        files={"image": ("bomb.png", bomb, "image/png")},
        timeout=30,
    )
    assert r.status_code == 400, f"decompression bomb not rejected (status {r.status_code})"
    assert r.json()["error"]["http_status"] == 400


def test_interop_counter_is_current():
    """After 2 successful + 2 failing counted requests, processed counters advance by exactly +2 each.

    Assumes no other client hits the server concurrently (exact-count check).
    /status is not a counted endpoint, so reading it does not perturb the totals.
    """
    username, password = _fresh_user()
    requests.post(f"{BASE_URL}/register", json={"username": username, "password": password}, timeout=10)
    token = requests.post(f"{BASE_URL}/login", json={"username": username, "password": password}, timeout=10).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    def counters():
        s = requests.get(f"{BASE_URL}/status", headers=headers, timeout=10).json()["status"]
        return s["processed"]["success"], s["processed"]["fail"]

    base_success, base_fail = counters()

    # 2 successful classify calls -> success += 2
    for _ in range(2):
        r = requests.post(
            f"{BASE_URL}/classifier",
            headers=headers,
            files={"image": ("pic.png", _png(), "image/png")},
            timeout=60,
        )
        assert r.status_code == 200, f"classify failed: {r.text}"

    # 2 failing classify calls (missing image field, still authed) -> fail += 2
    for _ in range(2):
        r = requests.post(f"{BASE_URL}/classifier", headers=headers, timeout=10)
        assert r.status_code == 400, f"expected 400, got {r.status_code}"

    after_success, after_fail = counters()

    assert after_success == base_success + 2, f"success: expected {base_success + 2}, got {after_success}"
    assert after_fail == base_fail + 2, f"fail: expected {base_fail + 2}, got {after_fail}"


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
