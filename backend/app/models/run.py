import re
from typing import Annotated, TypedDict

from pydantic import AfterValidator, BaseModel, ConfigDict, model_validator

from app.core.enums import ApprovalDecision

_INVALID_XML = re.compile(r"[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


def _validate_text(value: str) -> str:
    if not value.strip():
        raise ValueError("文本不能为空")
    if _INVALID_XML.search(value):
        raise ValueError("文本含有 SVG 无法保存的字符")
    return value


NonBlankText = Annotated[str, AfterValidator(_validate_text)]


class RunInput(BaseModel):
    run_id: NonBlankText
    user_input: NonBlankText


class ApprovalInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: ApprovalDecision
    edited_prompt: NonBlankText | None = None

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
