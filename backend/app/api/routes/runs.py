import asyncio
from collections.abc import AsyncIterator

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.api.dependencies import RunServiceDep
from app.api.schemas.events import encode_sse
from app.api.schemas.run import CreateRunRequest, ResumeRunRequest, RunResponse
from app.application.services.run_service import EventQueue
from app.core.exceptions import RunNotAwaitingApproval, RunNotFound
from app.models.run import RunRecord

router = APIRouter(prefix="/api/runs", tags=["runs"])
_HEARTBEAT_SECONDS = 15
_SSE_RESPONSE = {200: {"content": {"text/event-stream": {}}}}


async def _frames(events: EventQueue) -> AsyncIterator[str]:
    while True:
        try:
            async with asyncio.timeout(_HEARTBEAT_SECONDS):
                event = await events.get()
        except TimeoutError:
            yield ": heartbeat\n\n"
            continue

        if event is None:
            return
        yield encode_sse(event)


def _stream(events: EventQueue) -> StreamingResponse:
    return StreamingResponse(
        _frames(events),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("", response_class=StreamingResponse, responses=_SSE_RESPONSE)
async def create_run(body: CreateRunRequest, service: RunServiceDep) -> StreamingResponse:
    return _stream(service.start(body.message))


@router.post("/{run_id}/resume", response_class=StreamingResponse, responses=_SSE_RESPONSE)
async def resume_run(run_id: str, body: ResumeRunRequest, service: RunServiceDep) -> StreamingResponse:
    try:
        return _stream(service.resume(run_id, body))
    except RunNotFound as error:
        raise HTTPException(404, detail="任务不存在") from error
    except RunNotAwaitingApproval as error:
        raise HTTPException(
            409, detail={"message": "任务当前不可审批", "status": error.status}
        ) from error


@router.get("/{run_id}", response_model=RunResponse)
async def get_run(run_id: str, service: RunServiceDep) -> RunRecord:
    try:
        return service.get(run_id)
    except RunNotFound as error:
        raise HTTPException(404, detail="任务不存在") from error
