from dataclasses import replace
from datetime import UTC, datetime
from threading import Lock
from typing import Any

from app.core.exceptions import RunNotAwaitingApproval, RunNotFound
from app.models.run import RunRecord


class RunRepository:
    def __init__(self) -> None:
        self._runs: dict[str, RunRecord] = {}
        self._lock = Lock()

    def add(self, run: RunRecord) -> None:
        with self._lock:
            self._runs[run.run_id] = run

    def get(self, run_id: str) -> RunRecord:
        with self._lock:
            return self._find(run_id)

    def list_conversation(self, conversation_id: str) -> list[RunRecord]:
        with self._lock:
            return [run for run in self._runs.values() if run.conversation_id == conversation_id]

    def claim_resume(self, run_id: str) -> RunRecord:
        with self._lock:
            run = self._find(run_id)
            if run.status != "WAITING_APPROVAL" or run.interrupt_id is None:
                raise RunNotAwaitingApproval(run.status)
            return self._save(run, status="RUNNING")

    def update(self, run_id: str, **fields: Any) -> RunRecord:
        with self._lock:
            return self._save(self._find(run_id), **fields)

    def _find(self, run_id: str) -> RunRecord:
        run = self._runs.get(run_id)
        if run is None:
            raise RunNotFound(run_id)
        return run

    def _save(self, run: RunRecord, **fields: Any) -> RunRecord:
        updated = replace(run, updated_at=datetime.now(UTC), **fields)
        self._runs[run.run_id] = updated
        return updated
