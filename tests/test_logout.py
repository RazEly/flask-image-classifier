import requests
from tests.conftest import BASE_URL


def test_logout_success(auth_token):
    r = requests.post(
        f"{BASE_URL}/logout",
        headers={"Authorization": f"Bearer {auth_token}"},
        timeout=10,
    )
    assert r.status_code == 200
    assert r.json() == {"message": "Logged out successfully"}
    assert r.headers["Content-Type"].startswith("application/json")


def test_logout_token_invalidated(auth_token):
    requests.post(f"{BASE_URL}/logout", headers={"Authorization": f"Bearer {auth_token}"}, timeout=10)
    # second call with same token should 401
    r = requests.post(f"{BASE_URL}/logout", headers={"Authorization": f"Bearer {auth_token}"}, timeout=10)
    assert r.status_code == 401
    assert r.json()["error"]["http_status"] == 401


def test_logout_no_token():
    r = requests.post(f"{BASE_URL}/logout", timeout=10)
    assert r.status_code == 401
    assert r.json()["error"]["http_status"] == 401


def test_logout_bad_token():
    r = requests.post(f"{BASE_URL}/logout", headers={"Authorization": "Bearer bogus"}, timeout=10)
    assert r.status_code == 401


def test_logout_wrong_method(auth_token):
    r = requests.get(f"{BASE_URL}/logout", headers={"Authorization": f"Bearer {auth_token}"}, timeout=10)
    assert r.status_code == 405
    assert r.json()["error"]["http_status"] == 405
