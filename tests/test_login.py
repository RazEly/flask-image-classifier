import requests
from tests.conftest import BASE_URL


def test_login_success(registered_user):
    username, password = registered_user
    r = requests.post(f"{BASE_URL}/login", json={"username": username, "password": password}, timeout=10)
    assert r.status_code == 200
    assert r.headers["Content-Type"].startswith("application/json")
    body = r.json()
    assert "token" in body
    assert isinstance(body["token"], str) and len(body["token"]) > 0


def test_login_wrong_password(registered_user):
    username, _ = registered_user
    r = requests.post(f"{BASE_URL}/login", json={"username": username, "password": "wrongpass"}, timeout=10)
    assert r.status_code == 401
    assert r.json()["error"]["http_status"] == 401


def test_login_unknown_user():
    r = requests.post(f"{BASE_URL}/login", json={"username": "nobody_xyz", "password": "pass"}, timeout=10)
    assert r.status_code == 401
    assert r.json()["error"]["http_status"] == 401


def test_login_missing_fields():
    r = requests.post(f"{BASE_URL}/login", json={"username": "someone"}, timeout=10)
    assert r.status_code == 400
    assert r.json()["error"]["http_status"] == 400


def test_login_non_string_credentials():
    """Non-string username/password is a malformed request -> 400 (mirrors /register validation)."""
    r = requests.post(f"{BASE_URL}/login", json={"username": 123, "password": "x"}, timeout=10)
    assert r.status_code == 400
    assert r.json()["error"]["http_status"] == 400

    r = requests.post(f"{BASE_URL}/login", json={"username": "someone", "password": None}, timeout=10)
    assert r.status_code == 400
    assert r.json()["error"]["http_status"] == 400


def test_login_wrong_method():
    r = requests.get(f"{BASE_URL}/login", timeout=10)
    assert r.status_code == 405
    assert r.json()["error"]["http_status"] == 405
