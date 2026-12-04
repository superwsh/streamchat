from typing import NotRequired, TypedDict

from app.core.enums import ApprovalDecision, RunStatus
from app.models.run import GeneratedImage, SearchResult


class RunFields(TypedDict):
    run_id: str
    user_input: str


class AgentState(RunFields):
    search_results: NotRequired[list[SearchResult]]
    prompt: NotRequired[str]
    prompt_explanation: NotRequired[str]
    approval_decision: NotRequired[ApprovalDecision]
    simulate_image_failure: NotRequired[bool]
    generated_image: NotRequired[GeneratedImage]
    final_response: NotRequired[str]
    status: NotRequired[RunStatus]
    error: NotRequired[str]
