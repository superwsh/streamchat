from fastapi import APIRouter
from pydantic import UUID4

from app.api.dependencies import RunServiceDep
from app.api.schemas.run import RunResponse
from app.models.run import RunRecord

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


@router.get("/{conversation_id}/runs", response_model=list[RunResponse])
async def list_runs(conversation_id: UUID4, service: RunServiceDep) -> list[RunRecord]:
    return service.list_conversation(str(conversation_id))
