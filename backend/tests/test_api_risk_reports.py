import json
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.ml import inference
from app.reports import llm
from app.reports.builder import validate_report
from app.services.state import get_state
from tests.test_ml import small_cfg

client = TestClient(app)
API = "/api/v1"
FORBIDDEN = {"is_mule", "scenario_id", "scenario_type", "role", "label"}


def keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from keys(v)


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setenv("MULE_DB_PATH", str(tmp_path / "cases.db"))


@pytest.fixture(scope="module")
def model_dir(tmp_path_factory):
    from app.ml.training import train_and_evaluate
    d = tmp_path_factory.mktemp("model")
    bundle, _ = train_and_evaluate(small_cfg())
    bundle.save(d)
    return d


@pytest.fixture()
def with_model(model_dir, monkeypatch):
    monkeypatch.setenv("MULE_MODEL_DIR", str(model_dir))
    inference.reset_cache()
    yield
    inference.reset_cache()


@pytest.fixture()
def without_model(tmp_path, monkeypatch):
    monkeypatch.setenv("MULE_MODEL_DIR", str(tmp_path / "none"))
    inference.reset_cache()
    yield
    inference.reset_cache()


@pytest.fixture()
def top_account():
    return client.get(f"{API}/accounts?sort=risk_score&order=desc&page_size=1").json()["items"][0]["account_id"]


# ------------------------------------------------------------ risk
def test_account_risk_is_explainable_and_traceable(with_model, top_account):
    _, tx, _, _, _ = get_state()
    known = set(tx.transaction_id)
    res = client.get(f"{API}/accounts/{top_account}/risk")
    assert res.status_code == 200
    r = res.json()
    assert r["risk_level"] in {"HIGH", "MEDIUM", "LOW"} and r["rules"] and r["explanation"] and "not proof" in r["notice"]
    for rule in r["rules"]:
        assert rule["transaction_ids"] and set(rule["transaction_ids"]) <= known and rule["description"] and "points" in rule
    assert {t["transaction_id"] for t in r["supporting_transactions"]} <= known
    assert all(c["account_id"] != top_account for c in r["network_connections"])
    assert not FORBIDDEN & set(keys(r))


def test_account_risk_unknown_and_clean_account(with_model):
    assert client.get(f"{API}/accounts/NOPE/risk").status_code == 404
    clean = client.get(f"{API}/accounts?sort=risk_score&order=asc&page_size=1").json()["items"][0]["account_id"]
    r = client.get(f"{API}/accounts/{clean}/risk").json()
    assert r["rules"] == [] and "does not mean the account is safe" in r["explanation"]



def test_ml_scores_present_with_model(with_model, top_account):
    ml = client.get(f"{API}/accounts/{top_account}/risk").json()["ml"]
    assert ml["available"] and 0 <= ml["ml_score"] <= 1 and ml["top_factors"] and "not probabilities" in ml["notice"]
    assert 1 <= ml["rank"] <= ml["ranked_accounts"]
    item = client.get(f"{API}/accounts?sort=ml_score&order=desc&page_size=3").json()["items"]
    assert item[0]["ml_score"] >= item[1]["ml_score"] and item[0]["anomaly_percentile"] is not None
    status = client.get(f"{API}/models/current").json()
    assert status["available"] and status["model_version"] and status["metrics"]["test"]


def test_everything_works_without_a_model(without_model, top_account):
    ml = client.get(f"{API}/accounts/{top_account}/risk").json()["ml"]
    assert ml["available"] is False and "model" in ml["reason"].lower()
    assert client.get(f"{API}/accounts?page_size=1").json()["items"][0]["ml_score"] is None
    s = client.get(f"{API}/models/current").json()
    assert s["available"] is False and s["reason"]


# ------------------------------------------------------------ analysis runs
def test_analysis_is_stored_and_retrievable(without_model):
    res = client.post(f"{API}/analysis", json={})
    assert res.status_code == 201
    run = res.json()
    assert run["analysis_id"] == "AN-0001" and sum(run["summary"]["risk_levels"].values()) == run["summary"]["accounts"] == 500
    got = client.get(f"{API}/analysis/AN-0001?page_size=5").json()
    assert got["summary"] == run["summary"] and got["config"] == run["config"] and len(got["results"]) == 5
    scores = [r["risk_score"] for r in got["results"]]
    assert scores == sorted(scores, reverse=True) and got["total"] >= 5
    high = client.get(f"{API}/analysis/AN-0001?risk_level=HIGH").json()
    assert all(r["risk_level"] == "HIGH" for r in high["results"]) and high["total"] == run["summary"]["risk_levels"]["HIGH"]
    assert client.post(f"{API}/analysis", json={}).json()["analysis_id"] == "AN-0002"


def test_analysis_config_changes_the_result_and_is_validated(without_model):
    base = client.post(f"{API}/analysis", json={}).json()["summary"]["rule_counts"]
    loose = client.post(f"{API}/analysis", json={"config": {"fan": {"min_counterparties": 4}}}).json()
    assert loose["config"]["fan"]["min_counterparties"] == 4
    assert loose["summary"]["rule_counts"].get("FAN_IN", 0) > base.get("FAN_IN", 0)
    for bad in ({"config": {"fan": {"nope": 1}}}, {"config": {"fan": {"window_hours": -5}}}, {"unexpected": 1}, {"dataset_id": 5}):
        assert client.post(f"{API}/analysis", json=bad).status_code == 422
    # the dashboard still uses the default configuration
    assert client.get(f"{API}/dashboard/summary").json()["flag_counts"].get("FAN_IN", 0) == base.get("FAN_IN", 0)


def test_analysis_errors(without_model):
    assert client.post(f"{API}/analysis", json={"dataset_id": "ds_000000000000"}).status_code in {404, 409}
    assert client.post(f"{API}/analysis", json={"dataset_id": "../etc"}).status_code == 404
    assert client.get(f"{API}/analysis/AN-9999").status_code == 404
    assert client.get(f"{API}/analysis/bad id").status_code == 404
    assert client.get(f"{API}/analysis/AN-0001?page_size=1000").status_code == 422


def test_dataset_statistics():
    s = client.get(f"{API}/datasets/demo/statistics").json()
    assert s["accounts"] == 500 and s["transactions"] > 0 and s["amount"]["max"] >= s["amount"]["median"] > 0
    assert 0 <= s["parallel_transaction_share"] < 1 and not FORBIDDEN & set(keys(s))
    assert client.get(f"{API}/datasets/ds_ffffffffffff/statistics").status_code == 404
    assert client.get(f"{API}/datasets/bad..id/statistics").status_code == 404


# ------------------------------------------------------------ case paths
def make_case(accounts, title="Case"):
    return client.post(f"{API}/investigations", json={"title": title, "account_ids": accounts}).json()["id"]


def test_case_paths(top_account):
    top = [a["account_id"] for a in client.get(f"{API}/accounts?sort=risk_score&order=desc&page_size=4").json()["items"]]
    iid = make_case(top)
    res = client.get(f"{API}/investigations/{iid}/paths")
    assert res.status_code == 200
    body = res.json()
    assert set(body["accounts"]) == set(top) and "do not show" in body["notice"]
    for pair in body["pairs_with_paths"]:
        assert pair["source"] in top and pair["target"] in top and pair["paths"]
    assert client.get(f"{API}/investigations/INV-9999/paths").status_code == 404
    many = [a["account_id"] for a in client.get(f"{API}/accounts?page_size=9").json()["items"]]
    assert client.get(f"{API}/investigations/{make_case(many)}/paths").status_code == 422


# ------------------------------------------------------------ reports
def test_report_has_13_sections_and_is_fully_traceable(with_model, top_account):
    res = client.post(f"{API}/reports", json={"account_id": top_account})
    assert res.status_code == 201
    rep = res.json()
    assert rep["report_id"] == "RPT-0001" and [s["number"] for s in rep["sections"]] == list(range(1, 14))
    assert validate_report(rep) == [] and rep["human_review_required"] is True and rep["analyst_assessment"]["decision"] is None
    ids = {e["evidence_id"] for e in rep["evidence"]}
    assert {"EV-PROFILE", "EV-ML"} <= ids and any(i.startswith("EV-RULE-") for i in ids)
    _, tx, _, _, _ = get_state()
    for e in rep["evidence"]:
        assert set(e["transaction_ids"]) <= set(tx.transaction_id)
    kinds = {s["kind"] for sec in rep["sections"] for s in sec["statements"]}
    assert {"fact", "limitation"} <= kinds and "wrongdoing" not in json.dumps(rep["narrative"]).replace("establish that any wrongdoing", "")
    assert not FORBIDDEN & set(keys(rep))
    assert client.get(f"{API}/reports/RPT-0001").json() == rep


def test_evidence_ids_are_stable_between_reports(with_model, top_account):
    a = client.post(f"{API}/reports", json={"account_id": top_account}).json()
    b = client.post(f"{API}/reports", json={"account_id": top_account}).json()
    assert [e["evidence_id"] for e in a["evidence"]] == [e["evidence_id"] for e in b["evidence"]] and a["report_id"] != b["report_id"]


def test_report_without_model_states_it(without_model, top_account):
    rep = client.post(f"{API}/reports", json={"account_id": top_account}).json()
    ml = next(e for e in rep["evidence"] if e["evidence_id"] == "EV-ML")
    assert "No machine-learning score" in ml["statement"] and validate_report(rep) == []


def test_report_for_clean_account_and_errors(without_model):
    clean = client.get(f"{API}/accounts?sort=risk_score&order=asc&page_size=1").json()["items"][0]["account_id"]
    rep = client.post(f"{API}/reports", json={"account_id": clean}).json()
    assert validate_report(rep) == [] and any("No configured pattern rule" in s["text"] for s in rep["narrative"]["statements"])
    assert client.post(f"{API}/reports", json={"account_id": "NOPE"}).status_code == 404
    assert client.post(f"{API}/reports", json={"account_id": clean, "investigation_id": "INV-9999"}).status_code == 404
    assert client.post(f"{API}/reports", json={"account_id": clean, "extra": 1}).status_code == 422
    assert client.post(f"{API}/reports", json={}).status_code == 422
    assert client.get(f"{API}/reports/RPT-9999").status_code == 404
    assert client.get(f"{API}/reports/x?format=html").status_code == 404
    assert client.get(f"{API}/reports/RPT-0001?format=pdf").status_code == 422


def test_report_html_escapes_analyst_text(without_model, top_account):
    iid = make_case([top_account])
    client.post(f"{API}/investigations/{iid}/notes", json={"body": "<script>alert(1)</script> seen"})
    rep = client.post(f"{API}/reports", json={"account_id": top_account, "investigation_id": iid}).json()
    assert any(e["evidence_id"] == "EV-CASE-NOTE-1" for e in rep["evidence"]) and rep["investigation_id"] == iid
    html = client.get(f"{API}/reports/{rep['report_id']}?format=html")
    assert html.status_code == 200 and "<script>" not in html.text and "&lt;script&gt;" in html.text and "Human review required" in html.text
    assert "http://" not in html.text and "https://" not in html.text
    assert client.get(f"{API}/reports?account_id={top_account}").json()["items"][0]["id"] == rep["report_id"]


# ------------------------------------------------------------ language model layer
class GoodProvider:
    name = "stub"

    def __init__(self):
        self.prompts = []

    def complete(self, system, prompt):
        self.prompts.append(prompt)
        ev = re.findall(r"EV-[A-Z_\-0-9]+", prompt)[0]
        return f"The account shows the reported pattern [{ev}]. These findings may warrant a closer look [{ev}]. Human review is required."


class OverclaimProvider(GoodProvider):
    def complete(self, system, prompt):
        return "The account is proven to be a money mule [EV-PROFILE]."


def test_language_model_off_by_default(without_model, top_account, monkeypatch):
    monkeypatch.delenv("MULE_LLM_ENABLED", raising=False)
    assert llm.provider_from_env() is None
    rep = client.post(f"{API}/reports", json={"account_id": top_account, "use_language_model": True}).json()
    assert rep["narrative"]["source"] == "template" and rep["narrative"]["llm"]["used"] is False and "not enabled" in rep["narrative"]["llm"]["reason"]


def test_valid_language_model_narrative_is_used_and_prompt_is_redacted(without_model, top_account, monkeypatch):
    provider = GoodProvider()
    monkeypatch.setattr("app.reports.service.provider_from_env", lambda: provider)
    rep = client.post(f"{API}/reports", json={"account_id": top_account, "use_language_model": True}).json()
    assert rep["narrative"]["source"] == "llm" and rep["narrative"]["llm"]["used"] and validate_report(rep) == []
    prompt = provider.prompts[0]
    assert not re.search(r"ACC\d{3,}", prompt) and not re.search(r"\bT\d{3,}", prompt)
    assert top_account not in prompt and "ACCOUNT_1" in prompt


def test_overclaiming_language_model_output_is_rejected(without_model, top_account, monkeypatch):
    monkeypatch.setattr("app.reports.service.provider_from_env", lambda: OverclaimProvider())
    rep = client.post(f"{API}/reports", json={"account_id": top_account, "use_language_model": True}).json()
    assert rep["narrative"]["source"] == "template" and "Rejected" in rep["narrative"]["llm"]["reason"] and validate_report(rep) == []


@pytest.mark.parametrize("reply,reason", [
    ("", "empty"),
    ("Funds moved [EV-NOPE].", "unknown evidence id"),
    ("The account has 99999 transactions [EV-PROFILE].", "number"),
    ("The account looks busy.", "without evidence"),
    ("This is proof of laundering [EV-PROFILE].", "proof"),
    ("You should freeze the account [EV-PROFILE].", "proof|action"),
])
def test_validate_output_rejects_bad_replies(reply, reason):
    parsed, why = llm.validate_output(reply, {"EV-PROFILE"}, "Account has 12 transactions.")
    assert parsed is None and re.search(reason, why)


def test_validate_output_accepts_grounded_reply():
    parsed, _ = llm.validate_output("The account has 12 transactions [EV-PROFILE]. Human review is required.", {"EV-PROFILE"}, "Account has 12 transactions.")
    assert parsed[0]["evidence_ids"] == ["EV-PROFILE"] and parsed[1]["kind"] == "limitation"


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert self.path.endswith("/chat/completions") and body["messages"][0]["role"] == "system"
        out = json.dumps({"choices": [{"message": {"content": "ok [EV-PROFILE]."}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


def test_http_provider_against_local_stub_and_failure():
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        p = llm.OpenAICompatibleProvider(f"http://127.0.0.1:{server.server_port}/v1", "m", "k")
        assert p.complete("s", "u") == "ok [EV-PROFILE]."
    finally:
        server.shutdown()
    with pytest.raises(llm.LLMError):
        llm.OpenAICompatibleProvider("http://127.0.0.1:9", "m", timeout=1).complete("s", "u")


def test_provider_from_env(monkeypatch):
    monkeypatch.setenv("MULE_LLM_ENABLED", "true")
    monkeypatch.delenv("MULE_LLM_BASE_URL", raising=False)
    assert llm.provider_from_env() is None
    monkeypatch.setenv("MULE_LLM_BASE_URL", "http://x")
    monkeypatch.setenv("MULE_LLM_MODEL", "m")
    assert isinstance(llm.provider_from_env(), llm.OpenAICompatibleProvider)


def test_unhandled_errors_return_generic_body(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("secret internal detail /home/x")
    monkeypatch.setattr("app.api.routes_risk.account_risk", boom)
    quiet = TestClient(app, raise_server_exceptions=False)
    res = quiet.get(f"{API}/accounts/ACC000001/risk")
    assert res.status_code == 500 and res.json() == {"detail": "Internal server error"} and "secret" not in res.text
