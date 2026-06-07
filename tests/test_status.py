import requests
from tests.conftest import BASE_URL


def test_status_success(auth_token):
    r = requests.get(f"{BASE_URL}/status", headers={"Authorization": f"Bearer {auth_token}"}, timeout=10)
    assert r.status_code == 200
    assert r.headers["Content-Type"].startswith("application/json")
    body = r.json()
    s = body["status"]
    assert isinstance(s["uptime"], (int, float)) and s["uptime"] >= 0
    assert isinstance(s["processed"]["success"], int)
    assert isinstance(s["processed"]["fail"], int)
    assert s["health"] in ("ok", "error")
    assert s["api_version"] == 1


def test_status_no_token():
    r = requests.get(f"{BASE_URL}/status", timeout=10)
    assert r.status_code == 401
    assert r.json()["error"]["http_status"] == 401


def test_status_bad_token():
    r = requests.get(f"{BASE_URL}/status", headers={"Authorization": "Bearer bogus"}, timeout=10)
    assert r.status_code == 401


def test_status_wrong_method(auth_token):
    r = requests.post(f"{BASE_URL}/status", headers={"Authorization": f"Bearer {auth_token}"}, timeout=10)
    assert r.status_code == 405
    assert r.json()["error"]["http_status"] == 405


def test_status_counters_increment(registered_user):
    username, password = registered_user
    # get a fresh token to check status
    login_r = requests.post(f"{BASE_URL}/login", json={"username": username, "password": password}, timeout=10)
    token = login_r.json()["token"]

    r1 = requests.get(f"{BASE_URL}/status", headers={"Authorization": f"Bearer {token}"}, timeout=10)
    before = r1.json()["status"]["processed"]

    # trigger a success (login) and a fail (bad login)
    requests.post(f"{BASE_URL}/login", json={"username": username, "password": password}, timeout=10)
    requests.post(f"{BASE_URL}/login", json={"username": username, "password": "wrong"}, timeout=10)

    r2 = requests.get(f"{BASE_URL}/status", headers={"Authorization": f"Bearer {token}"}, timeout=10)
    after = r2.json()["status"]["processed"]

    assert after["success"] > before["success"]
    assert after["fail"] > before["fail"]
