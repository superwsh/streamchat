from typing import Literal

from app.core.enums import ApprovalDecision
from app.workflow.state import AgentState


def route_after_approval(state: AgentState) -> ApprovalDecision:
    return state["approval_decision"]


def route_after_image(state: AgentState) -> Literal["complete", "failed"]:
    return "failed" if state["status"] == "FAILED" else "complete"
