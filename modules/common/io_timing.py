"""Optional measurements limited to the current operation and worker thread."""

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from contextvars import ContextVar

_timer: ContextVar[Callable[[str], AbstractContextManager] | None] = ContextVar("io_timer", default=None)


@contextmanager
def measure_io(timer: Callable[[str], AbstractContextManager]) -> Iterator[None]:
    token = _timer.set(timer)
    try:
        yield
    finally:
        _timer.reset(token)


def io_span(name: str) -> AbstractContextManager:
    timer = _timer.get()
    return timer(name) if timer is not None else nullcontext()
