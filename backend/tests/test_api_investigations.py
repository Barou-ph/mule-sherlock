import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
BASE = "/api/v1/investigations"


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setenv("MULE_DB_PATH", str(tmp_path / "cases.db"))


@pytest.fixture()
def accounts():
    return [a["account_id"] for a in client.get("/api/v1/accounts?page_size=3").json()["items"]]


@pytest.fixture()
def txs():
    return [t["transaction_id"] for t in client.get("/api/v1/transactions?page_size=5").json()["items"]]


def create(accounts, title="Case"):
    res = client.post(BASE, json={"title": title, "account_ids": accounts[:2], "description": "d"})
    assert res.status_code == 201, res.text
    return res.json()


def test_create_get_list(accounts):
    case = create(accounts, "First")
    assert case["id"] == "INV-0001" and case["status"] == "open" and case["account_ids"] == accounts[:2]
    assert create(accounts, "Second")["id"] == "INV-0002"
    assert client.get(f"{BASE}/INV-0001").json()["title"] == "First"
    listing = client.get(BASE).json()
    assert listing["total"] == 2 and [c["id"] for c in listing["items"]] == ["INV-0002", "INV-0001"]
    assert client.get(f"{BASE}?page_size=1&page=2").json()["items"][0]["id"] == "INV-0001"


def test_persists_across_requests_and_validates_input(accounts):
    assert client.post(BASE, json={"title": "  ", "account_ids": []}).status_code == 422
    assert client.post(BASE, json={"account_ids": []}).status_code == 422
    assert client.post(BASE, json={"title": "x", "account_ids": ["GHOST"]}).status_code == 404
    assert client.post(BASE, json={"title": "x", "account_ids": ["A" * 80]}).status_code == 422
    dup = client.post(BASE, json={"title": "x", "account_ids": [accounts[0], accounts[0], f" {accounts[0]} "]}).json()
    assert dup["account_ids"] == [accounts[0]]


def test_missing_resources_are_404(accounts, txs):
    for method, url, body in [
        ("get", f"{BASE}/INV-9999", None), ("patch", f"{BASE}/INV-9999", {"title": "x"}),
        ("delete", f"{BASE}/INV-9999", None), ("post", f"{BASE}/INV-9999/notes", {"body": "x"}),
        ("post", f"{BASE}/INV-9999/accounts", {"account_id": accounts[0]}),
        ("post", f"{BASE}/INV-9999/evidence", {"kind": "transaction", "transaction_ids": [txs[0]]}),
        ("get", f"{BASE}/INV-9999/brief", None), ("get", f"{BASE}/INV-9999/evidence", None),
    ]:
        assert getattr(client, method)(url, **({"json": body} if body else {})).status_code == 404, url


def test_update_status_and_delete(accounts):
    case = create(accounts)
    patched = client.patch(f"{BASE}/{case['id']}", json={"status": "in_review", "title": "Renamed"}).json()
    assert patched["status"] == "in_review" and patched["title"] == "Renamed" and patched["description"] == "d"
    assert client.patch(f"{BASE}/{case['id']}", json={"status": "guilty"}).status_code == 422
    assert client.get(f"{BASE}?status=in_review").json()["total"] == 1
    assert client.get(f"{BASE}?status=closed").json()["total"] == 0
    assert client.get(f"{BASE}?status=bogus").status_code == 422
    assert client.delete(f"{BASE}/{case['id']}").status_code == 204
    assert client.get(f"{BASE}/{case['id']}").status_code == 404


def test_accounts_and_notes(accounts):
    case = create(accounts)
    added = client.post(f"{BASE}/{case['id']}/accounts", json={"account_id": accounts[2]}).json()
    assert added["account_ids"][-1] == accounts[2]
    assert client.post(f"{BASE}/{case['id']}/accounts", json={"account_id": "GHOST"}).status_code == 404
    removed = client.delete(f"{BASE}/{case['id']}/accounts/{accounts[2]}").json()
    assert accounts[2] not in removed["account_ids"]
    noted = client.post(f"{BASE}/{case['id']}/notes", json={"body": "  Looks like a pass-through. "}).json()
    assert noted["notes"][0]["body"] == "Looks like a pass-through." and noted["notes"][0]["created_at"].endswith("Z")
    assert client.post(f"{BASE}/{case['id']}/notes", json={"body": "   "}).status_code == 422


def test_evidence_ids_are_stable_and_validated(accounts, txs):
    case = create(accounts)
    cid = case["id"]
    first = client.post(f"{BASE}/{cid}/evidence", json={"kind": "transaction", "transaction_ids": [txs[0]], "note": "big"}).json()
    assert first["evidence"][0]["evidence_id"] == f"{cid}-EV001"
    client.post(f"{BASE}/{cid}/evidence", json={"kind": "path", "transaction_ids": txs[1:3]})
    after_delete = client.delete(f"{BASE}/{cid}/evidence/{cid}-EV001").json()
    assert [e["evidence_id"] for e in after_delete["evidence"]] == [f"{cid}-EV002"]
    third = client.post(f"{BASE}/{cid}/evidence", json={"kind": "transaction", "transaction_ids": [txs[3]]}).json()
    assert third["evidence"][-1]["evidence_id"] == f"{cid}-EV003"  # ids are never reused

    assert client.post(f"{BASE}/{cid}/evidence", json={"kind": "transaction", "transaction_ids": ["TX_NOPE"]}).status_code == 404
    assert client.post(f"{BASE}/{cid}/evidence", json={"kind": "transaction", "transaction_ids": txs[:2]}).status_code == 422
    assert client.post(f"{BASE}/{cid}/evidence", json={"kind": "mystery", "transaction_ids": [txs[0]]}).status_code == 422
    assert client.post(f"{BASE}/{cid}/evidence", json={"kind": "path", "transaction_ids": []}).status_code == 422


def test_evidence_resolves_real_records(accounts, txs):
    case = create(accounts)
    client.post(f"{BASE}/{case['id']}/evidence", json={"kind": "path", "transaction_ids": txs[:2]})
    items = client.get(f"{BASE}/{case['id']}/evidence").json()["items"]
    assert [t["transaction_id"] for t in items[0]["transactions"]] == sorted(txs[:2]) or \
        {t["transaction_id"] for t in items[0]["transactions"]} == set(txs[:2])
    assert items[0]["missing_transaction_ids"] == []


def test_brief_is_grounded_and_flags_human_review(accounts, txs):
    case = create(accounts, "Brief me")
    client.post(f"{BASE}/{case['id']}/notes", json={"body": "note one"})
    client.post(f"{BASE}/{case['id']}/evidence", json={"kind": "transaction", "transaction_ids": [txs[0]]})
    brief = client.get(f"{BASE}/{case['id']}/brief").json()
    assert brief["human_review_required"] is True and brief["dataset_matches_case"] is True
    assert [a["account_id"] for a in brief["accounts"]] == accounts[:2]
    assert all(a["report"]["limitations"] for a in brief["accounts"])
    assert brief["evidence"][0]["transactions"][0]["transaction_id"] == txs[0]
    assert brief["notes"][0]["body"] == "note one"
    text = " ".join(brief["limitations"]).lower()
    assert "not proof" in text and "same funds" in text
    assert not {"is_mule", "scenario_type", "mule_scenario"} & set(str(brief).replace("'", " ").split())
