import uuid
import requests
from tests.conftest import BASE_URL


def test_register_success(user_creds):
    username, password = user_creds
    r = requests.post(f"{BASE_URL}/register", json={"username": username, "password": password}, timeout=10)
    assert r.status_code == 201
    assert r.json() == {"message": "User registered successfully"}
    assert r.headers["Content-Type"].startswith("application/json")


def test_register_duplicate(registered_user):
    username, password = registered_user
    r = requests.post(f"{BASE_URL}/register", json={"username": username, "password": password}, timeout=10)
    assert r.status_code == 409
    body = r.json()
    assert body["error"]["http_status"] == 409


def test_register_missing_password(user_creds):
    username, _ = user_creds
    r = requests.post(f"{BASE_URL}/register", json={"username": username}, timeout=10)
    assert r.status_code == 400
    assert r.json()["error"]["http_status"] == 400


def test_register_missing_username():
    r = requests.post(f"{BASE_URL}/register", json={"password": "secret"}, timeout=10)
    assert r.status_code == 400
    assert r.json()["error"]["http_status"] == 400


def test_register_non_string_credentials():
    """spec line 72: username and password SHALL be strings. Non-string -> 400."""
    r = requests.post(f"{BASE_URL}/register", json={"username": 123, "password": "secret"}, timeout=10)
    assert r.status_code == 400
    assert r.json()["error"]["http_status"] == 400

    r = requests.post(f"{BASE_URL}/register", json={"username": "user_x", "password": None}, timeout=10)
    assert r.status_code == 400
    assert r.json()["error"]["http_status"] == 400


def test_register_wrong_method():
    r = requests.get(f"{BASE_URL}/register", timeout=10)
    assert r.status_code == 405
    assert r.json()["error"]["http_status"] == 405
