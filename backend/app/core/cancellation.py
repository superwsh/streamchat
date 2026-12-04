from contextvars import ContextVar
from threading import Event
from time import sleep as blocking_sleep


class RunCancelled(Exception):
    pass


stop_signal: ContextVar[Event | None] = ContextVar("stop_signal", default=None)


def check_cancelled() -> None:
    signal = stop_signal.get()
    if signal is not None and signal.is_set():
        raise RunCancelled


def interruptible_sleep(delay: float) -> None:
    signal = stop_signal.get()
    if signal is None:
        blocking_sleep(delay)
    elif signal.wait(delay):
        raise RunCancelled
