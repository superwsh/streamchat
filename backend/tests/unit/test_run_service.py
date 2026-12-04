import asyncio
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from app.application.services.run_service import RunService
from app.core.exceptions import RunNotAwaitingApproval
from app.infrastructure.run_repository import RunRepository
from app.models.run import ApprovalInput, RunRecord
from app.workflow.graph import build_graph


def test_repository_claims_one_resume_across_threads():
    repository = RunRepository()
    repository.add(RunRecord.create("run", "thread", "未来城市"))
    with pytest.raises(RunNotAwaitingApproval):
        repository.claim_resume("run")

    repository.update("run", status="WAITING_APPROVAL", interrupt_id="pending")
    start = Barrier(8)

    def claim(_):
        start.wait(timeout=5)
        try:
            return repository.claim_resume("run")
        except RunNotAwaitingApproval as error:
            return error.status

    with ThreadPoolExecutor(max_workers=8) as pool:
        attempts = list(pool.map(claim, range(8)))

    assert attempts.count("RUNNING") == 7
    winner = repository.get("run")
    assert winner.status == "RUNNING"
    assert winner.interrupt_id == "pending"
    assert attempts.count(winner) == 1


def test_service_snapshot_matches_checkpoint_at_approval_and_completion(tmp_path):
    async def scenario():
        graph = build_graph(tmp_path, search_delay=0, image_delay=0)
        service = RunService(graph, tmp_path)
        initial = service.start("未来城市")
        started = await initial.next_event(0)
        run_id = started.run_id
        cursor = started.seq

        while (event := await initial.next_event(cursor)) is not None:
            cursor = event.seq
            if event.event == "approval.required":
                break
        else:
            pytest.fail("缺少 approval.required")
        waiting = service.get(run_id)
        config = {"configurable": {"thread_id": waiting.thread_id}}
        checkpoint = await graph.aget_state(config)
        assert waiting.status == checkpoint.values["status"] == "WAITING_APPROVAL"
        assert waiting.current_step == checkpoint.next[0] == "approval"
        assert waiting.interrupt_id == checkpoint.interrupts[0].id
        assert waiting.prompt == checkpoint.values["prompt"] == event.data["prompt"]

        resumed = service.resume(run_id, ApprovalInput(decision="approve"))
        cursor = resumed.start_after
        while (event := await resumed.next_event(cursor)) is not None:
            cursor = event.seq
            if event.event == "run.completed":
                completed = service.get(run_id)
                checkpoint = await graph.aget_state(config)
                assert not checkpoint.interrupts and not checkpoint.next
                assert completed.status == checkpoint.values["status"] == "COMPLETED"
                assert completed.approval_decision == checkpoint.values["approval_decision"]
                assert (
                    completed.generated_image["image_id"]
                    == checkpoint.values["generated_image"]["image_id"]
                )
                assert completed.final_response == checkpoint.values["final_response"]
                break
        else:
            pytest.fail("缺少 run.completed")
        await service.close()

    asyncio.run(asyncio.wait_for(scenario(), timeout=8))


def test_cancelled_execution_closes_stream_and_marks_run_failed(tmp_path):
    class PausedGraph:
        async def astream(self, *args, **kwargs):
            yield {"type": "tasks", "data": {"name": "search", "input": {}}}
            await asyncio.Event().wait()

    async def scenario():
        service = RunService(PausedGraph(), tmp_path)
        events = service.start("未来城市")
        started = await events.next_event(0)
        search = await events.next_event(started.seq)
        assert search.event == "search.started"

        with pytest.raises(TimeoutError):
            await asyncio.wait_for(service.close(), timeout=0.02)

        error = await events.next_event(search.seq)
        failed = await events.next_event(error.seq)
        end = await events.next_event(failed.seq)
        assert error.event == "error"
        assert error.data["code"] == "WORKFLOW_CANCELLED"
        assert failed.event == "run.failed"
        assert end is None
        assert service.get(started.run_id).status == "FAILED"

    asyncio.run(asyncio.wait_for(scenario(), timeout=8))
