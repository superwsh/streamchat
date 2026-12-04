from app.core.enums import RunStatus


class RunNotFound(Exception):
    pass


class RunNotAwaitingApproval(Exception):
    def __init__(self, status: RunStatus) -> None:
        self.status = status
        super().__init__(status)
