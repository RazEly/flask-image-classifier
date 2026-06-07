import os
import uuid
import pytest
import requests


BASE_URL = os.environ.get("SERVER_URL", "http://localhost:5000")


def fresh_user():
    return f"user_{uuid.uuid4().hex[:8]}", "Password123!"


@pytest.fixture
def user_creds():
    return fresh_user()


@pytest.fixture
def registered_user(user_creds):
    username, password = user_creds
    r = requests.post(f"{BASE_URL}/register", json={"username": username, "password": password}, timeout=10)
    assert r.status_code == 201
    return username, password


@pytest.fixture
def auth_token(registered_user):
    username, password = registered_user
    r = requests.post(f"{BASE_URL}/login", json={"username": username, "password": password}, timeout=10)
    assert r.status_code == 200
    return r.json()["token"]
