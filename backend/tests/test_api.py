from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_and_summary_use_amlsim_10k():
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    body = health.json()
    assert body["data_source"] == "ibm_amlsim_10k"
    assert body["accounts"] == 12043
    assert body["transactions"] == 197905
    assert body["transaction_direction_known"] is True

    summary = client.get("/api/v1/dashboard/summary")
    assert summary.status_code == 200
    stats = summary.json()
    assert stats["total_accounts"] == 12043
    assert stats["total_transactions"] == 197905
    assert stats["accounts_with_source_alerts"] == 742
    assert stats["accounts_with_sar_flagged_alerts"] == 742
    assert stats["source_sar_accounts"] == 737
    assert stats["alert_transactions"] == 671


def test_account_flow_and_metadata():
    response = client.get("/api/v1/accounts?page=1&page_size=5")
    assert response.status_code == 200
    assert response.json()["items"]

    account = response.json()["items"][0]["account_id"]
    detail = client.get(f"/api/v1/accounts/{account}")
    assert detail.status_code == 200
    assert "source_alert_count" in detail.json()
    assert "source_sar_flag" in detail.json()
    assert "source_alert_is_sar" in detail.json()

    transactions = client.get(f"/api/v1/accounts/{account}/transactions?limit=20")
    assert transactions.status_code == 200
    for row in transactions.json()["items"]:
        assert "transaction_id" in row
        assert "timestamp" in row

    network = client.get(f"/api/v1/accounts/{account}/network")
    assert network.status_code == 200
    assert network.json()["directed"] is True
    assert "nodes" in network.json() and "edges" in network.json()

    report = client.post(f"/api/v1/investigations/{account}/report")
    assert report.status_code == 200
    assert report.json()["account_id"] == account


def test_unknown_account():
    assert client.get("/api/v1/accounts/DOES_NOT_EXIST").status_code == 404


def test_ai_endpoint_requires_key_or_returns_grounded_result():
    items = client.get("/api/v1/accounts?page=1&page_size=1").json()["items"]
    account_id = items[0]["account_id"]
    response = client.post(
        f"/api/v1/investigations/{account_id}/ask",
        json={"question": "Why is this account prioritized for investigation?"},
    )
    assert response.status_code in (200, 503)
    if response.status_code == 503:
        assert "OPENAI_API_KEY" in response.json()["detail"]
    else:
        assert response.json()["ai_generated"] is True
        allowed = set(response.json()["evidence_transaction_ids"])
        for finding in response.json()["key_findings"]:
            assert set(finding["evidence_transaction_ids"]).issubset(allowed)


def test_ai_evidence_excludes_source_alert_and_sar_metadata(monkeypatch):
    from app.api import routes

    def fake_investigate(question, evidence):
        assert "source_sar_flag" not in evidence["account"]
        assert "source_alert_count" not in evidence["account"]
        assert evidence["transactions"]
        assert all("source_is_sar" not in row and "source_alert_id" not in row for row in evidence["transactions"])
        assert set(evidence["transaction_ids"]) == {row["transaction_id"] for row in evidence["transactions"]}
        return {
            "answer": "Evidence supplied for analyst review.",
            "key_findings": [],
            "recommended_actions": [],
            "limitations": ["Synthetic data requires human review."],
            "model": "test-model",
            "ai_generated": True,
        }

    monkeypatch.setattr(routes, "investigate", fake_investigate)
    account_id = client.get("/api/v1/accounts?page_size=1").json()["items"][0]["account_id"]
    response = client.post(
        f"/api/v1/investigations/{account_id}/ask",
        json={"question": "Summarize the supplied transaction evidence."},
    )
    assert response.status_code == 200
    assert response.json()["ai_generated"] is True


def test_ai_report_returns_rule_report_and_ai_analysis(monkeypatch):
    from app.api import routes

    monkeypatch.setattr(routes, "investigate", lambda question, evidence: {
        "answer": "Review the cited records.", "key_findings": [], "recommended_actions": [],
        "limitations": ["Human review is required."], "model": "test-model", "ai_generated": True,
    })
    account_id = client.get("/api/v1/accounts?page_size=1").json()["items"][0]["account_id"]
    response = client.post(f"/api/v1/investigations/{account_id}/report/ai")
    assert response.status_code == 200
    body = response.json()
    assert body["rule_based_report"]["account_id"] == account_id
    assert body["ai_analysis"]["risk_score"] == body["rule_based_report"]["risk_score"]
    assert body["ai_analysis"]["ai_generated"] is True
