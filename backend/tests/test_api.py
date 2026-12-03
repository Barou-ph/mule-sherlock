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


def test_account_chat_answers_from_data_when_model_is_unavailable(monkeypatch):
    from app.api import routes

    def unavailable(*args):
        raise routes.AIUnavailable("Provider unavailable")

    monkeypatch.setattr(routes, "investigate", unavailable)
    account = client.get("/api/v1/accounts?page_size=1").json()["items"][0]
    account_id = account["account_id"]
    response = client.post(
        f"/api/v1/investigations/{account_id}/ask",
        json={"question": "How many transactions are linked to this account?", "language": "en"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ai_generated"] is False
    assert f"{account['transaction_count']:,} transactions" in body["answer"]
    assert body["evidence_transaction_ids"][0] in body["answer"]


def test_overview_chat_answers_in_vietnamese_without_api_key(monkeypatch):
    from app.services import ai_service

    monkeypatch.setattr(ai_service, "OPENAI_API_KEY", "")
    summary = client.get("/api/v1/dashboard/summary").json()
    response = client.post("/api/v1/ai/ask", json={"question": "Có bao nhiêu tài khoản rủi ro cao?"})
    assert response.status_code == 200
    body = response.json()
    assert body["ai_generated"] is False
    assert f"Mức rủi ro cao: {summary['high_risk_accounts']:,}" in body["answer"]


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


def test_chat_queries_and_saves_verified_evidence(monkeypatch, tmp_path):
    from app.services import ai_service

    monkeypatch.setattr(ai_service, "OPENAI_API_KEY", "")
    monkeypatch.setenv("MULE_DB_PATH", str(tmp_path / "chat.db"))
    rank = client.post("/api/v1/ai/ask", json={
        "question": "Trong 7 ngày cuối của bộ dữ liệu, tài khoản nào cần rà soát trước và vì sao?",
        "language": "vi",
    })
    assert rank.status_code == 200
    result = rank.json()["query_result"]
    assert result["data_source"] == "ibm_amlsim_10k"
    assert 1 <= len(result["account_ids"]) <= 5

    account_id = client.get("/api/v1/accounts?page_size=1").json()["items"][0]["account_id"]
    explanation = client.post(f"/api/v1/investigations/{account_id}/ask", json={
        "question": "Explain why this account has its risk score.", "language": "en",
    }).json()
    tx = explanation["query_result"]["transactions"][0]
    ids = [tx["source_account_id"], tx["destination_account_id"]]
    trace = client.post("/api/v1/ai/ask", json={"question": f"Trace from {ids[0]} to {ids[1]}", "language": "en"})
    assert trace.status_code == 200
    path_result = trace.json()["query_result"]
    assert path_result["account_ids"] == ids
    evidence_ids = {row["transaction_id"] for row in path_result["transactions"]}
    assert path_result["paths"] and set(path_result["paths"][0]) <= evidence_ids

    draft = {
        "title": "Trace review", "description": trace.json()["answer"], "account_ids": ids,
        "expected_data_source": path_result["data_source"],
        "evidence": [{"kind": "path", "transaction_ids": path_result["paths"][0]}],
    }
    stale = client.post("/api/v1/investigations", json={**draft, "expected_data_source": "other"})
    assert stale.status_code == 409
    invalid = client.post("/api/v1/investigations", json={**draft, "evidence": [
        {"kind": "transaction", "transaction_ids": ["missing-id"]},
    ]})
    assert invalid.status_code == 404
    saved = client.post("/api/v1/investigations", json=draft)
    assert saved.status_code == 201
    assert saved.json()["id"] == "INV-0001"
    assert saved.json()["evidence"][0]["transaction_ids"] == path_result["paths"][0]
