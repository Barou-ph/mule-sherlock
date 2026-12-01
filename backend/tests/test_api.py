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


def test_api_never_exposes_ground_truth_labels():
    forbidden = {"is_mule", "scenario_id", "scenario_type", "role", "is_suspicious", "business", "mule_scenario"}
    page = client.get("/api/v1/accounts?page_size=100").json()
    for item in page["items"]:
        assert not forbidden & set(item)
        assert "mule_scenario" not in str(item.values())
    account_id = page["items"][0]["account_id"]
    for url in (f"/api/v1/accounts/{account_id}", f"/api/v1/accounts/{account_id}/transactions"):
        body = client.get(url).json()
        assert not forbidden & set(str(body).replace("'", " ").replace(",", " ").split())


def test_account_payload_uses_canonical_schema():
    item = client.get("/api/v1/accounts?page_size=1").json()["items"][0]
    for key in ["account_type", "account_status", "account_category", "country_code", "account_opened_at"]:
        assert key in item


def test_transactions_and_network_use_canonical_columns():
    account_id = client.get("/api/v1/accounts?page_size=1").json()["items"][0]["account_id"]
    tx = client.get(f"/api/v1/accounts/{account_id}/transactions?limit=5")
    assert tx.status_code == 200
    items = tx.json()["items"]
    if items:
        assert {"source_account_id", "destination_account_id", "timestamp", "currency"} <= set(items[0])
        assert items[0]["timestamp"].endswith("Z")
    net = client.get(f"/api/v1/accounts/{account_id}/network")
    assert net.status_code == 200 and net.json()["directed"] is True


def test_unknown_account_is_404():
    assert client.get("/api/v1/accounts/DOES_NOT_EXIST").status_code == 404
    assert client.get("/api/v1/accounts/DOES_NOT_EXIST/network").status_code == 404
