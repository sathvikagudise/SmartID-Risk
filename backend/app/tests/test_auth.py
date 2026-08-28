"""
Tests for auth endpoints — register, login, me, RBAC.
"""
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

TEST_USER = {"username": "testuser_auth", "email": "testuser_auth@example.com", "password": "StrongPass123!"}


def setup_module():
    """Register a test user."""
    client.post("/auth/register", json=TEST_USER)


def test_register():
    r = client.post("/auth/register", json={
        "username": "newuser_" + __name__,
        "email": "newuser@example.com",
        "password": "Pass123!",
    })
    assert r.status_code in (200, 400)


def test_register_duplicate():
    r = client.post("/auth/register", json=TEST_USER)
    assert r.status_code == 400


def test_login_success():
    r = client.post("/auth/login", json=TEST_USER)
    assert r.status_code == 200
    data = r.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_failure():
    r = client.post("/auth/login", json={"username": "nonexistent", "email": "nonexistent@x.com", "password": "wrong"})
    assert r.status_code == 401


def test_me():
    r = client.post("/auth/login", json=TEST_USER)
    token = r.json()["access_token"]
    r2 = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r2.status_code == 200
    assert r2.json()["username"] == TEST_USER["username"]


def test_me_no_token():
    r = client.get("/auth/me")
    assert r.status_code == 401


def test_admin_users_list():
    # Register an admin
    client.post("/auth/register", json={
        "username": "admin_test", "email": "admin_test@example.com",
        "password": "AdminPass123!", "role": "admin",
    })
    # Login as admin
    r = client.post("/auth/login", json={"username": "admin_test", "email": "admin_test@example.com", "password": "AdminPass123!"})
    token = r.json()["access_token"]
    r2 = client.get("/auth/users", headers={"Authorization": f"Bearer {token}"})
    assert r2.status_code == 200
    assert isinstance(r2.json(), list)


def test_admin_users_list_forbidden():
    # Regular user should get 403
    r = client.post("/auth/login", json=TEST_USER)
    token = r.json()["access_token"]
    r2 = client.get("/auth/users", headers={"Authorization": f"Bearer {token}"})
    assert r2.status_code == 403
