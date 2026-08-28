"""
Tests for verification endpoints — upload, run, report, history, heatmap.
"""
import os
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


def _ensure_user():
    creds = {"username": "verify_test", "email": "verify_test@example.com", "password": "TestPass123!"}
    client.post("/auth/register", json=creds)
    r = client.post("/auth/login", json=creds)
    return r.json().get("access_token") if r.status_code == 200 else None


def _sample_path(name):
    """Check if sample test image exists."""
    base = os.path.join("app", "tests", "data")
    return os.path.join(base, name)


def test_upload_no_auth():
    r = client.post("/verify/upload")
    assert r.status_code == 401


def test_upload_no_files():
    token = _ensure_user()
    r = client.post("/verify/upload", headers={"Authorization": f"Bearer {token}"})
    # 422 = validation error for missing files
    assert r.status_code == 422


def test_upload_and_run_with_samples():
    token = _ensure_user()
    if not token:
        return
    headers = {"Authorization": f"Bearer {token}"}

    idf = _sample_path("id_sample.jpg")
    sf = _sample_path("selfie_sample.jpg")

    if not (os.path.exists(idf) and os.path.exists(sf)):
        # Without sample files, just test that endpoints are wired
        r = client.post("/verify/upload", headers=headers)
        assert r.status_code == 422
        return

    with open(idf, "rb") as id_img, open(sf, "rb") as sf_img:
        r = client.post("/verify/upload", headers=headers, files={
            "id_image": ("id_sample.jpg", id_img, "image/jpeg"),
            "selfie": ("selfie_sample.jpg", sf_img, "image/jpeg"),
        })
    assert r.status_code == 200
    req_id = r.json().get("request_id")
    assert req_id is not None

    # Run verification
    r2 = client.post("/verify/run", headers=headers, json={"request_id": req_id})
    assert r2.status_code == 200
    data = r2.json()
    assert "report" in data
    assert data["report"]["status"] in ("verified", "rejected")


def test_run_without_request_id():
    token = _ensure_user()
    headers = {"Authorization": f"Bearer {token}"}
    r = client.post("/verify/run", headers=headers)
    assert r.status_code == 400


def test_report_not_found():
    token = _ensure_user()
    headers = {"Authorization": f"Bearer {token}"}
    r = client.get("/verify/report/nonexistent-id", headers=headers)
    assert r.status_code == 404


def test_history():
    token = _ensure_user()
    headers = {"Authorization": f"Bearer {token}"}
    r = client.get("/verify/history", headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert "items" in data
    assert "total" in data


def test_heatmap_not_found():
    token = _ensure_user()
    headers = {"Authorization": f"Bearer {token}"}
    r = client.get("/verify/heatmap/nonexistent-id", headers=headers)
    assert r.status_code == 404
