"""Temporal workflow: the agent's human approval gate as a durable workflow.

draft (activity, retried) -> wait for an approve/reject signal or a timeout -> publish (activity, retried).
The wait survives worker restarts because Temporal persists workflow state.

  python -m lab.approval worker            # needs Temporal at localhost:7233
"""
from __future__ import annotations

import asyncio
import sys
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from temporalio import activity, workflow
from temporalio.common import RetryPolicy

TASK_QUEUE = "approval"


@dataclass
class Request:
    question: str
    approval_timeout_s: int = 3600


@dataclass
class Outcome:
    status: str  # published | rejected | expired | refused
    answer: str
    approver: str = ""


@activity.defn
async def draft_answer(question: str) -> dict:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "llm-agent-guarded"))
    from core import Docs, model_from_env, run_agent

    docs_dir = Path(__file__).resolve().parents[2] / "llm-agent-guarded" / "evals" / "docs"
    r = run_agent(question, Docs(docs_dir), model_from_env())
    return {"outcome": r.outcome, "answer": r.answer}


@activity.defn
async def publish_answer(answer: str) -> str:
    # Stand-in for posting to Slack / email / a webhook. Idempotent by design in a real sink.
    activity.logger.info("published: %s", answer[:80])
    return "ok"


@workflow.defn
class ApprovalWorkflow:
    def __init__(self) -> None:
        self.decision: tuple[str, str] | None = None

    @workflow.signal
    def approve(self, approver: str) -> None:
        self.decision = ("approve", approver)

    @workflow.signal
    def reject(self, approver: str) -> None:
        self.decision = ("reject", approver)

    @workflow.query
    def pending(self) -> bool:
        return self.decision is None

    @workflow.run
    async def run(self, req: Request) -> Outcome:
        retry = RetryPolicy(initial_interval=timedelta(seconds=1), backoff_coefficient=2.0, maximum_attempts=5)
        draft = await workflow.execute_activity(draft_answer, req.question,
                                                start_to_close_timeout=timedelta(seconds=60), retry_policy=retry)
        if draft["outcome"] != "answered":
            return Outcome("refused", draft["answer"])
        try:
            await workflow.wait_condition(lambda: self.decision is not None,
                                          timeout=timedelta(seconds=req.approval_timeout_s))
        except asyncio.TimeoutError:
            return Outcome("expired", draft["answer"])
        kind, who = self.decision
        if kind == "reject":
            return Outcome("rejected", draft["answer"], who)
        await workflow.execute_activity(publish_answer, draft["answer"],
                                        start_to_close_timeout=timedelta(seconds=30), retry_policy=retry)
        return Outcome("published", draft["answer"], who)


async def _worker():
    from temporalio.client import Client
    from temporalio.worker import Worker

    client = await Client.connect("localhost:7233")
    await Worker(client, task_queue=TASK_QUEUE, workflows=[ApprovalWorkflow],
                 activities=[draft_answer, publish_answer]).run()


if __name__ == "__main__" and sys.argv[1:] == ["worker"]:
    asyncio.run(_worker())
