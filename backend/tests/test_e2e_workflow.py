"""The 14-step workflow of Prompt 7, run against the real application through its API, on a freshly generated synthetic dataset."""
import pytest
from fastapi.testclient import TestClient

from app.core import config
from app.graph.builder import build_transaction_graph
from app.graph.features import compute_account_features
from app.main import app
from app.ml import inference
from app.reports.builder import validate_report
from app.services.data_loader import load_dataset
from app.synthetic.generator import GeneratorConfig, generate, write_dataset
from tests.test_ml import small_cfg

API = "/api/v1"


@pytest.fixture()
def workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setenv("MULE_DB_PATH", str(tmp_path / "cases.db"))
    from app.ml.training import train_and_evaluate
    bundle, _ = train_and_evaluate(small_cfg())
    bundle.save(tmp_path / "model")
    monkeypatch.setenv("MULE_MODEL_DIR", str(tmp_path / "model"))
    inference.reset_cache()
    yield tmp_path
    inference.reset_cache()


def test_full_investigation_workflow(workspace):
    client = TestClient(app)

    # 1. Start the application
    assert client.get(f"{API}/health").json()["status"] == "ok"

    # 2. Load a synthetic dataset (generated here, uploaded through the API)
    paths = write_dataset(generate(GeneratorConfig(n_accounts=250, n_transactions=2500, suspicious_account_ratio=0.1, seed=21)), workspace / "gen")
    files = {"accounts": ("accounts.csv", paths["accounts"].read_bytes(), "text/csv"),
             "transactions": ("transactions.csv", paths["transactions"].read_bytes(), "text/csv")}

    # 3. Validate the dataset (nothing is stored yet)
    check = client.post(f"{API}/datasets/validate", files=files).json()
    assert check["usable"] and check["summary"]["transactions_rejected"] == 0
    assert not (config.UPLOAD_DIR).exists()

    # 4. Preprocess transactions (storing runs the same pipeline) and activate
    created = client.post(f"{API}/datasets", files=files, data={"name": "e2e"})
    assert created.status_code == 201
    dataset_id = created.json()["dataset"]["id"]
    assert client.post(f"{API}/datasets/{dataset_id}/activate").json()["accounts"] == 250
    stats = client.get(f"{API}/datasets/{dataset_id}/statistics").json()
    assert stats["accounts"] == 250 and stats["transactions"] > 0

    # 5. Construct the transaction graph, 6. calculate graph features
    accounts, tx, source, directed = load_dataset()
    graph = build_transaction_graph(tx, accounts)
    assert graph.number_of_nodes() == 250 and graph.number_of_edges() == stats["transactions"]
    features = compute_account_features(accounts, tx, directed)
    assert len(features) == 250 and features["transaction_count"].sum() == 2 * stats["transactions"]

    # 7. Rule-based detection, 8. ML inference (both inside the stored analysis run)
    run = client.post(f"{API}/analysis", json={}).json()
    assert run["summary"]["rule_counts"] and run["summary"]["ml_available"] is True

    # 9. Suspicious account ranking
    ranked = client.get(f"{API}/accounts?sort=risk_score&order=desc&page_size=10").json()["items"]
    scores = [a["risk_score"] for a in ranked]
    assert scores == sorted(scores, reverse=True) and ranked[0]["risk_score"] > 0 and ranked[0]["ml_score"] is not None
    top = [a["account_id"] for a in ranked[:4]]

    # 10. Open an investigation
    case = client.post(f"{API}/investigations", json={"title": "E2E", "account_ids": top}).json()
    iid = case["id"]

    # 11. Explore connected accounts
    net = client.get(f"{API}/accounts/{top[0]}/network").json()
    assert net["nodes"] and net["edges"]
    risk = client.get(f"{API}/accounts/{top[0]}/risk").json()
    assert risk["network_connections"] and risk["rules"]

    # 12. Investigate candidate transaction paths
    case_paths = client.get(f"{API}/investigations/{iid}/paths").json()
    path_tx: list[str] = []
    for pair in case_paths["pairs_with_paths"]:
        path_tx = [h["transaction_id"] for h in pair["paths"][0]["hops"]]
        break
    if not path_tx:   # fall back to any directly connected pair outside the case
        link = tx.iloc[0]
        found = client.get(f"{API}/paths", params={"source": link.source_account_id, "target": link.destination_account_id}).json()
        path_tx = [h["transaction_id"] for h in found["paths"][0]["hops"]]
    assert path_tx

    # 13. Retrieve evidence
    client.post(f"{API}/investigations/{iid}/evidence", json={"kind": "path" if len(path_tx) > 1 else "transaction", "transaction_ids": path_tx, "note": "candidate path"})
    ev = client.get(f"{API}/investigations/{iid}/evidence").json()["items"]
    assert ev and ev[0]["transactions"] and not ev[0]["missing_transaction_ids"]

    # 14. Generate an investigation report, exported as JSON and HTML
    rep = client.post(f"{API}/reports", json={"account_id": top[0], "investigation_id": iid})
    assert rep.status_code == 201
    body = rep.json()
    assert validate_report(body) == [] and body["investigation_id"] == iid and len(body["sections"]) == 13
    assert client.get(f"{API}/reports/{body['report_id']}").json() == body
    html = client.get(f"{API}/reports/{body['report_id']}?format=html").text
    assert "Human review required" in html and top[0] in html

    # The brief for the case is built from the same stored data.
    brief = client.get(f"{API}/investigations/{iid}/brief").json()
    assert brief["human_review_required"] and brief["dataset_matches_case"]
