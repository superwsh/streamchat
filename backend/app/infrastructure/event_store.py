import asyncio
from dataclasses import replace

from app.models.event import BusinessEvent


class RunEventStream:
    """One execution phase with a shared, append-only history for the run."""

    def __init__(self, history: list[BusinessEvent] | None = None) -> None:
        self._history = history if history is not None else []
        self.start_after = len(self._history)
        self._end: int | None = None
        self._changed = asyncio.Event()

    @property
    def latest_seq(self) -> int:
        return self._end if self._end is not None else len(self._history)

    def next_phase(self) -> "RunEventStream":
        return RunEventStream(self._history)

    def publish(self, event: BusinessEvent) -> None:
        self._history.append(replace(event, seq=len(self._history) + 1))
        self._changed.set()
        self._changed = asyncio.Event()

    def close(self) -> None:
        self._end = len(self._history)
        self._changed.set()

    async def next_event(self, after: int) -> BusinessEvent | None:
        while after >= self.latest_seq:
            if self._end is not None:
                return None
            await self._changed.wait()
        return self._history[after]
