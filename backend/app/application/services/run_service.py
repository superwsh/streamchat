import asyncio
import logging
import re
from pathlib import Path
from typing import Any
from uuid import uuid4

from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command

from app.core.exceptions import RunNotFound
from app.infrastructure import event_adapter
from app.infrastructure.event_store import RunEventStream
from app.infrastructure.run_repository import RunRepository
from app.models.event import BusinessEvent
from app.models.run import ApprovalInput, RunRecord
from app.workflow.state import AgentState, RunFields

logger = logging.getLogger(__name__)

_MESSAGE_DELTA_INTERVAL = 0.06


class RunService:
    def __init__(self, graph: CompiledStateGraph, output_dir: Path) -> None:
        self._graph = graph
        self._output_dir = output_dir.resolve()
        self._repository = RunRepository()
        self._streams: dict[str, RunEventStream] = {}
        self._tasks: set[asyncio.Task[None]] = set()

    def start(self, message: str) -> RunEventStream:
        run = RunRecord.create(uuid4().hex, uuid4().hex, message)
        self._repository.add(run)
        events = RunEventStream()
        self._streams[run.run_id] = events
        events.publish(BusinessEvent.create("run.started", run.run_id, status=run.status))
        self._launch(run, {"run_id": run.run_id, "user_input": run.user_input}, events)
        return events

    def resume(self, run_id: str, approval: ApprovalInput) -> RunEventStream:
        run = self._repository.claim_resume(run_id)
        events = self.events(run_id).next_phase()
        self._streams[run_id] = events
        self._launch(run, Command(resume={run.interrupt_id: approval.model_dump()}), events)
        return events

    def events(self, run_id: str) -> RunEventStream:
        stream = self._streams.get(run_id)
        if stream is None:
            raise RunNotFound(run_id)
        return stream

    def get(self, run_id: str) -> RunRecord:
        return self._repository.get(run_id)

    def image_path(self, image_id: str) -> Path | None:
        if not re.fullmatch(r"[a-f0-9]{32}", image_id):
            return None
        path = self._output_dir / f"{image_id}.svg"
        return path if not path.is_symlink() and path.is_file() else None

    async def close(self) -> None:
        await asyncio.gather(*self._tasks, return_exceptions=True)

    def _launch(self, run: RunRecord, graph_input: RunFields | Command, events: RunEventStream) -> None:
        # 客户端断开只结束 SSE 订阅，已接受的工作由应用继续完成。
        task = asyncio.create_task(self._execute(run, graph_input, events))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _execute(
        self, run: RunRecord, graph_input: RunFields | Command, events: RunEventStream
    ) -> None:
        run_id = run.run_id
        config = {"configurable": {"thread_id": run.thread_id}}
        try:
            async for chunk in self._graph.astream(
                graph_input,
                config=config,
                stream_mode=["tasks", "updates"],
                version="v2",
                durability="sync",
            ):
                if chunk["type"] == "tasks" and "input" in chunk["data"]:
                    node = chunk["data"]["name"]
                    self._repository.update(run_id, current_step=node)
                    if event := event_adapter.node_started(run_id, node):
                        events.publish(event)
                elif chunk["type"] == "updates":
                    for node, update in chunk["data"].items():
                        if node.startswith("__"):
                            continue
                        fields = self._progress_fields(update)
                        # 查询快照在回复流结束时才公开完整文本。
                        fields.pop("final_response", None)
                        if fields:
                            self._repository.update(run_id, **fields)
                        if event := event_adapter.node_updated(run_id, node, update):
                            events.publish(event)

            snapshot = await self._graph.aget_state(config)
            state = snapshot.values
            fields = self._progress_fields(state)
            if snapshot.interrupts:
                if (
                    len(snapshot.interrupts) != 1
                    or snapshot.next != ("approval",)
                    or state.get("status") != "WAITING_APPROVAL"
                ):
                    raise RuntimeError("审批 checkpoint 状态不一致")
                pending = snapshot.interrupts[0]
                payload = pending.value
                self._repository.update(
                    run_id,
                    status="WAITING_APPROVAL",
                    approval_id=payload["approval_id"],
                    interrupt_id=pending.id,
                    **fields,
                )
                events.publish(BusinessEvent.create("approval.required", run_id, **payload))
            elif state["status"] == "FAILED":
                self._fail(run_id, events, "SVG_GENERATION_FAILED", state["error"], **fields)
            elif state["status"] in ("COMPLETED", "REJECTED"):
                status = state["status"]
                if status == "COMPLETED":
                    for delta in event_adapter.message_deltas(run_id, state["final_response"]):
                        events.publish(delta)
                        await asyncio.sleep(_MESSAGE_DELTA_INTERVAL)
                self._repository.update(run_id, status=status, **fields)
                if status == "COMPLETED":
                    events.publish(BusinessEvent.create(
                        "message.completed", run_id, text=state["final_response"]
                    ))
                events.publish(BusinessEvent.create("run.completed", run_id, status=status))
            else:
                raise RuntimeError("工作流结束时未返回审批中断或终态")
        except asyncio.CancelledError:
            self._fail(run_id, events, "WORKFLOW_CANCELLED", "工作流执行已取消")
            raise
        except Exception:
            logger.exception("工作流执行失败 run_id=%s", run_id)
            self._fail(run_id, events, "WORKFLOW_FAILED", "工作流执行失败")
        finally:
            events.close()

    @staticmethod
    def _progress_fields(state: AgentState) -> dict[str, Any]:
        keys = ("search_results", "prompt", "prompt_explanation", "approval_decision", "final_response")
        fields = {key: value for key, value in state.items() if key in keys}
        if "generated_image" in state:
            fields["generated_image"] = event_adapter.public_image(state["generated_image"])
        return fields

    def _fail(
        self, run_id: str, events: RunEventStream, code: str, message: str, **fields: Any
    ) -> None:
        self._repository.update(run_id, status="FAILED", error=message, **fields)
        events.publish(BusinessEvent.create("error", run_id, code=code, message=message))
        events.publish(BusinessEvent.create("run.failed", run_id, status="FAILED", error=message))
