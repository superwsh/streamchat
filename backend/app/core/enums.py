from typing import Literal

ApprovalDecision = Literal["approve", "edit_approve", "reject"]
RunStatus = Literal["RUNNING", "WAITING_APPROVAL", "COMPLETED", "REJECTED", "FAILED", "CANCELLED"]
