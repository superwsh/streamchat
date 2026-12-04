import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Annotated, TypedDict

from pydantic import AfterValidator, BaseModel, ConfigDict, model_validator

from app.core.enums import ApprovalDecision, RunStatus

_INVALID_XML = re.compile(r"[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


def validate_text(value: str) -> str:
    if not value.strip():
        raise ValueError("文本不能为空")
    if _INVALID_XML.search(value):
        raise ValueError("文本含有 SVG 无法保存的字符")
    return value


NonBlankText = Annotated[str, AfterValidator(validate_text)]


class RunInput(BaseModel):
    run_id: NonBlankText
    user_input: NonBlankText


class ApprovalInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: ApprovalDecision
    edited_prompt: NonBlankText | None = None
    simulate_image_failure: bool = False

    @model_validator(mode="after")
    def require_edited_prompt(self) -> "ApprovalInput":
        if self.decision == "edit_approve" and self.edited_prompt is None:
            raise ValueError("edit_approve 必须提供 edited_prompt")
        return self


class SearchResult(TypedDict):
    title: str
    description: str
    url: str


class GeneratedImage(TypedDict):
    image_id: str
    image_url: str
    prompt: str
    mime_type: str
    width: int
    height: int


@dataclass(frozen=True)
class RunRecord:
    run_id: str
    thread_id: str
    user_input: str
    created_at: datetime
    updated_at: datetime
    status: RunStatus = "RUNNING"
    current_step: str = "search"
    search_results: list[SearchResult] = field(default_factory=list)
    prompt: str | None = None
    prompt_explanation: str | None = None
    approval_id: str | None = None
    interrupt_id: str | None = None
    approval_decision: ApprovalDecision | None = None
    generated_image: GeneratedImage | None = None
    final_response: str | None = None
    error: str | None = None
    conversation_id: str | None = None
    partial_response: str | None = None

    @classmethod
    def create(
        cls, run_id: str, thread_id: str, user_input: str, *, conversation_id: str | None = None
    ) -> "RunRecord":
        now = datetime.now(UTC)
        return cls(run_id, thread_id, user_input, now, now, conversation_id=conversation_id)
