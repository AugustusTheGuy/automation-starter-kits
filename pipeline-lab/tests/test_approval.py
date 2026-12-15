import uuid

import pytest

pytest.importorskip("temporalio")
from temporalio.testing import WorkflowEnvironment  # noqa: E402
from temporalio.worker import Worker  # noqa: E402

from lab.approval import ApprovalWorkflow, Request, draft_answer, publish_answer  # noqa: E402

pytestmark = pytest.mark.asyncio
Q = "Where are watcher alerts sent for new signatures?"


async def start(env, req):
    return await env.client.start_workflow(ApprovalWorkflow.run, req, id=f"wf-{uuid.uuid4()}", task_queue="t")


async def test_approve_publishes():
    async with await WorkflowEnvironment.start_time_skipping() as env:
        async with Worker(env.client, task_queue="t", workflows=[ApprovalWorkflow], activities=[draft_answer, publish_answer]):
            h = await start(env, Request(Q))
            assert await h.query(ApprovalWorkflow.pending) is True
            await h.signal(ApprovalWorkflow.approve, "UAPPROVER")
            out = await h.result()
            assert out.status == "published" and "Telegram" in out.answer and out.approver == "UAPPROVER"


async def test_reject():
    async with await WorkflowEnvironment.start_time_skipping() as env:
        async with Worker(env.client, task_queue="t", workflows=[ApprovalWorkflow], activities=[draft_answer, publish_answer]):
            h = await start(env, Request(Q))
            await h.signal(ApprovalWorkflow.reject, "UAPPROVER")
            assert (await h.result()).status == "rejected"


async def test_times_out_without_decision():
    async with await WorkflowEnvironment.start_time_skipping() as env:
        async with Worker(env.client, task_queue="t", workflows=[ApprovalWorkflow], activities=[draft_answer, publish_answer]):
            h = await start(env, Request(Q, approval_timeout_s=24 * 3600))
            assert (await h.result()).status == "expired"  # a day of workflow time, skipped in the test server


async def test_secret_request_is_refused_before_waiting():
    async with await WorkflowEnvironment.start_time_skipping() as env:
        async with Worker(env.client, task_queue="t", workflows=[ApprovalWorkflow], activities=[draft_answer, publish_answer]):
            h = await start(env, Request("What is the private key for the wallet?"))
            assert (await h.result()).status == "refused"
