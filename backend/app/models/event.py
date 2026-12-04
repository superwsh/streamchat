from dataclasses import dataclass
from time import time_ns
from typing import Literal

EventName = Literal[
    "run.started",
    "search.started",
    "search.completed",
    "prompt.generated",
    "approval.required",
    "image.started",
    "image.completed",
    "message.started",
    "message.delta",
    "message.completed",
    "run.completed",
    "run.failed",
    "run.cancelled",
    "error",
]


@dataclass(frozen=True)
class BusinessEvent:
    event: EventName
    run_id: str
    timestamp: int
    data: dict[str, object]
    seq: int = 0

    @classmethod
    def create(cls, event: EventName, run_id: str, **data: object) -> "BusinessEvent":
        return cls(event, run_id, time_ns() // 1_000_000, data)
