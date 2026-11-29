from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_dashboard():
    response = client.get("/api/v1/dashboard/summary")
    assert response.status_code == 200
    assert response.json()["total_accounts"] > 0

def test_accounts_and_report():
    response = client.get("/api/v1/accounts?page_size=1")
    assert response.status_code == 200
    account_id = response.json()["items"][0]["account_id"]
    detail = client.get(f"/api/v1/accounts/{account_id}")
    assert detail.status_code == 200
    report = client.post(f"/api/v1/investigations/{account_id}/report")
    assert report.status_code == 200
