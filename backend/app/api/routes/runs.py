import asyncio
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Query
from fastapi.responses import StreamingResponse

from app.api.dependencies import RunServiceDep
from app.api.schemas.events import encode_sse
from app.api.schemas.run import CreateRunRequest, ResumeRunRequest, RunResponse
from app.core.exceptions import RunNotAwaitingApproval, RunNotFound
from app.infrastructure.event_store import RunEventStream
from app.models.run import RunRecord

router = APIRouter(prefix="/api/runs", tags=["runs"])
_HEARTBEAT_SECONDS = 15
_SSE_RESPONSE = {200: {"content": {"text/event-stream": {}}}}


async def _frames(events: RunEventStream, after: int) -> AsyncIterator[str]:
    while True:
        try:
            async with asyncio.timeout(_HEARTBEAT_SECONDS):
                event = await events.next_event(after)
        except TimeoutError:
            yield ": heartbeat\n\n"
            continue

        if event is None:
            return
        after = event.seq
        yield encode_sse(event)


def _stream(events: RunEventStream, after: int) -> StreamingResponse:
    return StreamingResponse(
        _frames(events, after),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("", response_class=StreamingResponse, responses=_SSE_RESPONSE)
async def create_run(body: CreateRunRequest, service: RunServiceDep) -> StreamingResponse:
    conversation_id = str(body.conversation_id) if body.conversation_id else None
    return _stream(service.start(body.message, conversation_id=conversation_id), 0)


@router.post("/{run_id}/resume", response_class=StreamingResponse, responses=_SSE_RESPONSE)
async def resume_run(run_id: str, body: ResumeRunRequest, service: RunServiceDep) -> StreamingResponse:
    try:
        events = service.resume(run_id, body)
        return _stream(events, events.start_after)
    except RunNotFound as error:
        raise HTTPException(404, detail="任务不存在") from error
    except RunNotAwaitingApproval as error:
        raise HTTPException(
            409, detail={"message": "任务当前不可审批", "status": error.status}
        ) from error


@router.get("/{run_id}/events", response_class=StreamingResponse, responses=_SSE_RESPONSE)
async def replay_events(
    run_id: str,
    service: RunServiceDep,
    after: Annotated[int, Query(ge=0)] = 0,
    last_event_id: Annotated[int | None, Header(alias="Last-Event-ID", ge=0)] = None,
) -> StreamingResponse:
    try:
        events = service.events(run_id)
    except RunNotFound as error:
        raise HTTPException(404, detail="任务不存在") from error
    cursor = after if last_event_id is None else last_event_id
    if cursor > events.latest_seq:
        raise HTTPException(409, detail="事件序号超过任务当前最后一条事件")
    return _stream(events, cursor)


@router.get("/{run_id}", response_model=RunResponse)
async def get_run(run_id: str, service: RunServiceDep) -> RunRecord:
    try:
        return service.get(run_id)
    except RunNotFound as error:
        raise HTTPException(404, detail="任务不存在") from error


@router.post("/{run_id}/cancel", response_model=RunResponse)
async def cancel_run(run_id: str, service: RunServiceDep) -> RunRecord:
    try:
        return await service.cancel(run_id)
    except RunNotFound as error:
        raise HTTPException(404, detail="任务不存在") from error
