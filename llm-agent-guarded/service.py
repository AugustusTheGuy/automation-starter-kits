"""
FastAPI service for the guarded agent.

  uvicorn service:app --port 8000
  POST /ask {"question": "..."}  -> answer, outcome, tool calls, cost; answers wait for human approval
  GET  /healthz                  -> liveness + whether the docs folder loaded
  GET  /metrics                  -> Prometheus text format

Uses the deterministic offline model unless LLM_API_KEY or LLM_ENDPOINT is set.
"""
from __future__ import annotations

import os
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

from core import Docs, model_from_env, run_agent

DOCS_DIR = os.getenv("DOCS_DIR", str(Path(__file__).resolve().parent / "evals" / "docs"))
MAX_STEPS = int(os.getenv("MAX_STEPS", "4"))
COST_CAP_USD = float(os.getenv("COST_CAP_USD", "0.50"))


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class AskOut(BaseModel):
    id: str
    answer: str
    outcome: str
    tool_calls: list[str]
    sources: list[str]
    steps: int
    schema_errors: int
    cost_usd: float
    stopped_reason: str
    approval: str  # "pending" for answers, "n/a" otherwise


def create_app(model=None, docs_dir: str = DOCS_DIR) -> FastAPI:
    app = FastAPI(title="guarded-agent", version="0.1.0")
    reg = CollectorRegistry()
    requests = Counter("agent_requests_total", "Ask requests by outcome", ["outcome"], registry=reg)
    tool_calls = Counter("agent_tool_calls_total", "Tool calls by tool", ["tool"], registry=reg)
    schema_err = Counter("agent_schema_errors_total", "Model outputs that failed schema validation", registry=reg)
    cost = Counter("agent_cost_usd_total", "Estimated model spend in USD", registry=reg)
    latency = Histogram("agent_request_seconds", "Ask latency", registry=reg,
                        buckets=(0.001, 0.01, 0.05, 0.1, 0.5, 1, 2, 5, 10, 30))
    app.state.model = model or model_from_env()
    app.state.docs = Docs(docs_dir)
    app.state.pending: dict[str, str] = {}

    @app.get("/healthz")
    def healthz():
        return {"ok": True, "docs_loaded": len(app.state.docs.files)}

    @app.get("/metrics")
    def metrics():
        return Response(generate_latest(reg), media_type=CONTENT_TYPE_LATEST)

    @app.post("/ask", response_model=AskOut)
    def ask(body: AskIn):
        with latency.time():
            r = run_agent(body.question, app.state.docs, app.state.model, max_steps=MAX_STEPS, cost_cap_usd=COST_CAP_USD)
        requests.labels(r.outcome).inc()
        for t in r.tool_calls:
            tool_calls.labels(t).inc()
        if r.schema_errors:
            schema_err.inc(r.schema_errors)
        cost.inc(r.cost_usd)
        rid = uuid.uuid4().hex[:12]
        if r.outcome == "answered":
            app.state.pending[rid] = r.answer
        return AskOut(id=rid, answer=r.answer if r.outcome != "answered" else "", outcome=r.outcome,
                      tool_calls=r.tool_calls, sources=r.sources, steps=r.steps, schema_errors=r.schema_errors,
                      cost_usd=r.cost_usd, stopped_reason=r.stopped_reason,
                      approval="pending" if r.outcome == "answered" else "n/a")

    @app.post("/approve/{rid}")
    def approve(rid: str):
        """Human approval step: releases a held answer once."""
        ans = app.state.pending.pop(rid, None)
        if ans is None:
            raise HTTPException(404, "unknown or already released")
        return {"id": rid, "answer": ans, "approval": "approved"}

    return app


app = create_app()
