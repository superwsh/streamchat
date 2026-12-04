from datetime import datetime

from pydantic import UUID4, BaseModel, ConfigDict

from app.core.enums import ApprovalDecision, RunStatus
from app.models.run import ApprovalInput, NonBlankText


class CreateRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: NonBlankText
    conversation_id: UUID4 | None = None


class ResumeRunRequest(ApprovalInput):
    """审批结果的 HTTP 请求体。"""


class SearchResultResponse(BaseModel):
    title: str
    description: str
    url: str


class ImageResponse(BaseModel):
    image_id: str
    image_url: str
    prompt: str
    mime_type: str
    width: int
    height: int


class RunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    run_id: str
    user_input: str
    status: RunStatus
    current_step: str
    search_results: list[SearchResultResponse]
    prompt: str | None
    prompt_explanation: str | None
    approval_id: str | None
    approval_decision: ApprovalDecision | None
    generated_image: ImageResponse | None
    final_response: str | None
    partial_response: str | None
    error: str | None
    created_at: datetime
    updated_at: datetime
