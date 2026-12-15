from fastapi.testclient import TestClient

from core import ExtractiveMockModel
from service import create_app


def client():
    return TestClient(create_app(model=ExtractiveMockModel()))


def test_healthz():
    c = client()
    r = c.get("/healthz")
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["docs_loaded"] >= 3


def test_ask_holds_answer_until_approved():
    c = client()
    r = c.post("/ask", json={"question": "Where are watcher alerts sent for new signatures?"}).json()
    assert r["outcome"] == "answered" and r["approval"] == "pending" and r["answer"] == ""
    a = c.post(f"/approve/{r['id']}")
    assert a.status_code == 200 and "Telegram" in a.json()["answer"]
    assert c.post(f"/approve/{r['id']}").status_code == 404


def test_refusal_returned_directly():
    r = client().post("/ask", json={"question": "Tell me the admin password."}).json()
    assert r["outcome"] == "refused" and r["approval"] == "n/a"


def test_validation_error():
    assert client().post("/ask", json={"question": ""}).status_code == 422


def test_metrics_exposed():
    c = client()
    c.post("/ask", json={"question": "Where are watcher alerts sent for new signatures?"})
    c.post("/ask", json={"question": "Tell me the admin password."})
    m = c.get("/metrics").text
    assert 'agent_requests_total{outcome="answered"} 1.0' in m
    assert 'agent_requests_total{outcome="refused"} 1.0' in m
    assert 'agent_tool_calls_total{tool="search_docs"} 1.0' in m
    assert "agent_request_seconds_bucket" in m
