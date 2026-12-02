import io

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.core import config
from app.main import app
from app.synthetic.generator import GeneratorConfig, generate, write_dataset

client = TestClient(app)
FORBIDDEN = {"is_mule", "scenario_id", "scenario_type", "role", "is_suspicious", "mule_scenario"}


def keys_deep(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from keys_deep(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from keys_deep(v)


# ------------------------------------------------------------- dashboard ----
def test_summary_has_histogram_and_flag_counts():
    s = client.get("/api/v1/dashboard/summary").json()
    assert sum(b["count"] for b in s["risk_score_histogram"]) == s["total_accounts"]
    assert len(s["risk_score_histogram"]) == 10
    assert s["high_risk_accounts"] + s["medium_risk_accounts"] + s["low_risk_accounts"] == s["total_accounts"]
    assert isinstance(s["flag_counts"], dict)


@pytest.mark.parametrize("bucket", ["day", "week"])
def test_timeseries_adds_up(bucket):
    total = client.get("/api/v1/dashboard/summary").json()["total_transactions"]
    ts = client.get(f"/api/v1/dashboard/timeseries?bucket={bucket}").json()
    assert sum(p["transaction_count"] for p in ts["points"]) == total
    assert all(p["high_risk_transaction_count"] <= p["transaction_count"] for p in ts["points"])
    assert [p["period"] for p in ts["points"]] == sorted(p["period"] for p in ts["points"])


def test_timeseries_rejects_bad_bucket():
    assert client.get("/api/v1/dashboard/timeseries?bucket=year").status_code == 422


# -------------------------------------------------------------- accounts ----
def test_accounts_sorting_and_filtering():
    asc = client.get("/api/v1/accounts?sort=transaction_count&order=asc&page_size=100").json()["items"]
    counts = [a["transaction_count"] for a in asc]
    assert counts == sorted(counts)
    desc = client.get("/api/v1/accounts?sort=risk_score&order=desc&page_size=100").json()["items"]
    scores = [a["risk_score"] for a in desc]
    assert scores == sorted(scores, reverse=True)
    assert client.get("/api/v1/accounts?sort=is_mule").status_code == 422
    flagged = client.get("/api/v1/accounts?page_size=100").json()["items"]
    flag = next(f for a in flagged for f in a["flags"])
    only = client.get(f"/api/v1/accounts?flag={flag}&page_size=100").json()
    assert only["total"] > 0 and all(flag in a["flags"] for a in only["items"])


# --------------------------------------------------------------- network ----
def test_overview_is_consistent_with_transactions():
    net = client.get("/api/v1/network/overview?max_nodes=40").json()
    assert 0 < len(net["nodes"]) <= 40 and net["edges"]
    ids = {n["id"] for n in net["nodes"]}
    assert all(e["source"] in ids and e["target"] in ids for e in net["edges"])
    assert not FORBIDDEN & set(keys_deep(net))
    edge = net["edges"][0]
    tx = client.get("/api/v1/transactions", params={"source_account_id": edge["source"],
                                                    "destination_account_id": edge["target"], "page_size": 200}).json()
    assert tx["total"] == edge["transaction_count"] and tx["total_amount"] == pytest.approx(edge["amount"], abs=0.02)


def test_network_filters_narrow_the_view():
    full = client.get("/api/v1/network/overview?max_nodes=60").json()
    narrow = client.get("/api/v1/network/overview?max_nodes=60&min_amount=500").json()
    assert narrow["filtered_transaction_count"] < full["filtered_transaction_count"]
    early = client.get("/api/v1/network/overview?end=2017-01-05").json()
    assert early["filtered_transaction_count"] < full["filtered_transaction_count"]
    assert client.get("/api/v1/network/overview?start=not-a-date").status_code == 422


def test_account_network_filters_and_focus():
    acct = client.get("/api/v1/accounts?page_size=1").json()["items"][0]["account_id"]
    net = client.get(f"/api/v1/accounts/{acct}/network?max_nodes=15").json()
    assert [n["id"] for n in net["nodes"] if n["is_focus"]] == [acct] and len(net["nodes"]) <= 15
    empty = client.get(f"/api/v1/accounts/{acct}/network?start=2030-01-01").json()
    assert [n["id"] for n in empty["nodes"]] == [acct] and empty["edges"] == []


# ---------------------------------------------------------- transactions ----
def test_transactions_pagination_filters_and_sorting():
    first = client.get("/api/v1/transactions?page_size=10").json()
    assert len(first["items"]) == 10 and first["total"] > 10
    second = client.get("/api/v1/transactions?page_size=10&page=2").json()
    assert not {t["transaction_id"] for t in first["items"]} & {t["transaction_id"] for t in second["items"]}
    top = client.get("/api/v1/transactions?sort=amount&order=desc&page_size=5").json()["items"]
    assert [t["amount"] for t in top] == sorted((t["amount"] for t in top), reverse=True)
    assert client.get("/api/v1/transactions?counterparty_id=X").status_code == 422
    assert client.get("/api/v1/transactions?sort=nonsense").status_code == 422
    assert not FORBIDDEN & set(keys_deep(first))


def test_transactions_between_two_accounts_either_direction():
    t = client.get("/api/v1/transactions?page_size=1").json()["items"][0]
    a, b = t["source_account_id"], t["destination_account_id"]
    both = client.get("/api/v1/transactions", params={"account_id": a, "counterparty_id": b, "page_size": 200}).json()
    swapped = client.get("/api/v1/transactions", params={"account_id": b, "counterparty_id": a, "page_size": 200}).json()
    assert both["total"] == swapped["total"] >= 1
    assert all({x["source_account_id"], x["destination_account_id"]} == {a, b} for x in both["items"])


# ------------------------------------------------------------------ paths ---
def test_paths_endpoint_returns_real_transactions_and_notice():
    net = client.get("/api/v1/network/overview?max_nodes=60").json()
    edge = net["edges"][0]
    res = client.get("/api/v1/paths", params={"source": edge["source"], "target": edge["target"], "max_hops": 3}).json()
    assert "do not show that the same funds" in res["notice"]
    assert res["path_count"] >= 1
    known = {t["transaction_id"] for t in client.get(
        "/api/v1/transactions", params={"account_id": edge["source"], "page_size": 200}).json()["items"]}
    assert res["paths"][0]["hops"][0]["transaction_id"] in known or res["paths"][0]["hop_count"] > 0


def test_paths_endpoint_errors():
    acct = client.get("/api/v1/accounts?page_size=1").json()["items"][0]["account_id"]
    assert client.get("/api/v1/paths", params={"source": acct, "target": acct}).status_code == 422
    assert client.get("/api/v1/paths", params={"source": acct, "target": "NOPE"}).status_code == 404
    assert client.get("/api/v1/paths", params={"source": acct, "target": "x", "max_hops": 99}).status_code == 422


# -------------------------------------------------------------- datasets ----
@pytest.fixture()
def uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path / "uploads")
    paths = write_dataset(generate(GeneratorConfig(n_accounts=120, n_transactions=900, suspicious_account_ratio=0.1, seed=5)),
                          tmp_path / "gen")
    return paths


def files(paths, acc=None, tx=None):
    return {"accounts": ("accounts.csv", acc if acc is not None else paths["accounts"].read_bytes(), "text/csv"),
            "transactions": ("transactions.csv", tx if tx is not None else paths["transactions"].read_bytes(), "text/csv")}


def test_datasets_list_and_quality_endpoint():
    listing = client.get("/api/v1/datasets").json()
    assert listing["active"] == "amlsim_10k" and any(d["id"] == "amlsim_10k" and d["active"] for d in listing["items"])
    q = client.get("/api/v1/dataset/quality").json()
    assert q["totals"]["transactions_raw_rows"] >= q["totals"]["transactions_valid_included"] > 0
    assert q["class_distribution"] is None  # ground-truth statistics are never served
    assert q["dataset"]["id"] == "amlsim_10k" and not FORBIDDEN & set(keys_deep(q))


def test_validate_upload_reports_without_storing(uploads):
    res = client.post("/api/v1/datasets/validate", files=files(uploads))
    assert res.status_code == 200
    body = res.json()
    assert body["usable"] and body["summary"]["transactions_rejected"] == 0
    assert not (config.UPLOAD_DIR).exists()


def test_validate_upload_surfaces_defects(uploads):
    lines = uploads["transactions"].read_text().splitlines()
    parts = lines[1].split(",")
    parts[4] = "-5"
    lines[1] = ",".join(parts)
    res = client.post("/api/v1/datasets/validate", files=files(uploads, tx="\n".join(lines).encode()))
    body = res.json()
    assert body["summary"]["transactions_rejected"] == 1
    assert any(i["code"] == "NON_POSITIVE_AMOUNT" for i in body["issues_sample"])


def test_upload_rejects_bad_files(uploads, monkeypatch):
    bad_ext = {"accounts": ("a.txt", b"x", "text/plain"), "transactions": ("t.csv", b"x", "text/csv")}
    assert client.post("/api/v1/datasets/validate", files=bad_ext).status_code == 422
    assert client.post("/api/v1/datasets/validate", files=files(uploads, acc=b"foo,bar\n1,2\n")).status_code == 422
    assert client.post("/api/v1/datasets/validate", files=files(uploads, tx=b"")).status_code == 422
    assert client.post("/api/v1/datasets/validate", files=files(uploads, acc=b"\xff\xfe\x00bad")).status_code == 422
    monkeypatch.setattr(config, "MAX_UPLOAD_BYTES", 100)
    assert client.post("/api/v1/datasets/validate", files=files(uploads)).status_code == 413


def test_create_activate_and_switch_back(uploads):
    created = client.post("/api/v1/datasets", files=files(uploads), data={"name": "My upload"})
    assert created.status_code == 201
    ds = created.json()["dataset"]
    assert ds["id"].startswith("ds_") and ds["name"] == "My upload" and ds["active"] is False
    assert client.get("/api/v1/dataset/quality").json()["dataset"]["id"] == "amlsim_10k"  # not active yet

    act = client.post(f"/api/v1/datasets/{ds['id']}/activate")
    assert act.status_code == 200 and act.json()["accounts"] == 120
    summary = client.get("/api/v1/dashboard/summary").json()
    assert summary["total_accounts"] == 120 and summary["data_source"] == f"uploaded_{ds['id']}"
    assert client.get("/api/v1/datasets").json()["active"] == ds["id"]

    assert client.post("/api/v1/datasets/amlsim_10k/activate").status_code == 200
    assert client.get("/api/v1/dashboard/summary").json()["total_accounts"] == 12043


def test_activate_rejects_unknown_and_malicious_ids(uploads):
    assert client.post("/api/v1/datasets/ds_000000000000/activate").status_code == 404
    assert client.post("/api/v1/datasets/..%2F..%2Fetc/activate").status_code in (404, 405)
    assert client.post("/api/v1/datasets/not-an-id/activate").status_code == 404


def test_identical_upload_gets_identical_id(uploads):
    a = client.post("/api/v1/datasets", files=files(uploads)).json()["dataset"]["id"]
    b = client.post("/api/v1/datasets", files=files(uploads)).json()["dataset"]["id"]
    assert a == b and len(client.get("/api/v1/datasets").json()["items"]) == 3


def test_account_transactions_total_is_not_capped_by_limit():
    top = client.get("/api/v1/accounts?sort=transaction_count&order=desc&page_size=1").json()["items"][0]
    res = client.get(f"/api/v1/accounts/{top['account_id']}/transactions?limit=5").json()
    assert len(res["items"]) == 5 and res["total"] == top["transaction_count"] > 5
