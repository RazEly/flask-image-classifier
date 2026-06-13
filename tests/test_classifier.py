import io
import requests
from PIL import Image
from tests.conftest import BASE_URL


def _make_png_bytes():
    img = Image.new("RGB", (64, 64), color=(100, 150, 200))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def _make_jpeg_bytes():
    img = Image.new("RGB", (64, 64), color=(200, 100, 50))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)
    return buf


def test_classifier_png_success(auth_token):
    r = requests.post(
        f"{BASE_URL}/classifier",
        headers={"Authorization": f"Bearer {auth_token}"},
        files={"image": ("test.png", _make_png_bytes(), "image/png")},
        timeout=60,
    )
    assert r.status_code == 200, r.text
    assert r.headers["Content-Type"].startswith("application/json")
    body = r.json()
    assert "matches" in body
    matches = body["matches"]
    assert len(matches) > 0
    for m in matches:
        assert "name" in m and isinstance(m["name"], str)
        assert "score" in m and isinstance(m["score"], float)
        assert 0 < m["score"] <= 1.0
    assert sum(m["score"] for m in matches) <= 1.0


def test_classifier_jpeg_success(auth_token):
    r = requests.post(
        f"{BASE_URL}/classifier",
        headers={"Authorization": f"Bearer {auth_token}"},
        files={"image": ("test.jpeg", _make_jpeg_bytes(), "image/jpeg")},
        timeout=60,
    )
    assert r.status_code == 200, r.text


def test_classifier_no_token():
    r = requests.post(
        f"{BASE_URL}/classifier",
        files={"image": ("test.png", _make_png_bytes(), "image/png")},
        timeout=10,
    )
    assert r.status_code == 401
    assert r.json()["error"]["http_status"] == 401


def test_classifier_bad_extension(auth_token):
    r = requests.post(
        f"{BASE_URL}/classifier",
        headers={"Authorization": f"Bearer {auth_token}"},
        files={"image": ("file.bin", io.BytesIO(b"notanimage"), "application/octet-stream")},
        timeout=10,
    )
    assert r.status_code == 400
    assert r.json()["error"]["http_status"] == 400


def test_classifier_corrupt_image(auth_token):
    r = requests.post(
        f"{BASE_URL}/classifier",
        headers={"Authorization": f"Bearer {auth_token}"},
        files={"image": ("bad.png", io.BytesIO(b"\x89PNG corrupt garbage"), "image/png")},
        timeout=10,
    )
    assert r.status_code == 400
    assert r.json()["error"]["http_status"] == 400


def test_classifier_missing_image_field(auth_token):
    """spec line 178: the form field 'image' is required; omitting it is a 400 (distinct from a bad file)."""
    r = requests.post(
        f"{BASE_URL}/classifier",
        headers={"Authorization": f"Bearer {auth_token}"},
        files={"notimage": ("x.png", _make_png_bytes(), "image/png")},
        timeout=10,
    )
    assert r.status_code == 400
    assert r.headers["Content-Type"].startswith("application/json")
    assert r.json()["error"]["http_status"] == 400


def test_classifier_valid_image_wrong_suffix(auth_token):
    """spec line 182: uploads MUST end in .png or .jpeg. Valid PNG bytes named .txt -> 400."""
    r = requests.post(
        f"{BASE_URL}/classifier",
        headers={"Authorization": f"Bearer {auth_token}"},
        files={"image": ("pic.txt", _make_png_bytes(), "image/png")},
        timeout=10,
    )
    assert r.status_code == 400
    assert r.json()["error"]["http_status"] == 400


def test_classifier_jpg_suffix_rejected(auth_token):
    """spec line 182: suffix must be '.jpeg'; '.jpg' is not accepted -> 400."""
    r = requests.post(
        f"{BASE_URL}/classifier",
        headers={"Authorization": f"Bearer {auth_token}"},
        files={"image": ("pic.jpg", _make_jpeg_bytes(), "image/jpeg")},
        timeout=10,
    )
    assert r.status_code == 400
    assert r.json()["error"]["http_status"] == 400


def test_classifier_wrong_method(auth_token):
    r = requests.get(
        f"{BASE_URL}/classifier",
        headers={"Authorization": f"Bearer {auth_token}"},
        timeout=10,
    )
    assert r.status_code == 405
    assert r.json()["error"]["http_status"] == 405
