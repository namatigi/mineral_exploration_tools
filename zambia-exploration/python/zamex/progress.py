"""Progress and cancelling for long steps.

The command line ignores all of this: with no reporter installed, every call here does nothing. zamex Desktop
installs a ``Progress`` for each task it runs; long steps then say where they are, and Cancel asks the running
step to stop at its next checkpoint by raising ``Cancelled`` there.

Steps nest. ``stage`` gives part of the bar to a step (the 2nd of 4 stages owns 25–50 %); ``advance`` moves
within the innermost stage::

    with progress.stage("Train the model", 3, 4):
        for b in range(n_bags):
            ...
            progress.advance(b + 1, n_bags, "bagging rounds")

``Cancelled`` derives from BaseException, like KeyboardInterrupt, so ``except Exception`` handlers that keep a
step going after an ordinary error do not swallow it.
"""

from __future__ import annotations

import contextlib
import threading
from collections.abc import Callable

_local = threading.local()


class Cancelled(BaseException):
    """The user cancelled the task; raised at the next checkpoint."""


class Progress:
    """One task's progress. ``emit(fraction, label)`` is called from the task's thread."""

    def __init__(self, emit: Callable[[float, str], None]):
        self.emit = emit
        self.cancelled = threading.Event()
        self._stack: list[tuple[float, float, str]] = [(0.0, 1.0, "")]
        self.fraction = 0.0

    def cancel(self) -> None:
        self.cancelled.set()

    def check(self) -> None:
        if self.cancelled.is_set():
            raise Cancelled()

    def _send(self, fraction: float, detail: str = "") -> None:
        self.fraction = max(self.fraction, min(1.0, fraction))  # never moves back
        labels = [s[2] for s in self._stack if s[2]]
        self.emit(self.fraction, " · ".join(labels + ([detail] if detail else [])))


def current() -> Progress | None:
    return getattr(_local, "progress", None)


@contextlib.contextmanager
def running(p: Progress | None):
    """Install ``p`` for the code run inside, in this thread."""
    old = current()
    _local.progress = p
    try:
        yield p
    finally:
        _local.progress = old


@contextlib.contextmanager
def stage(label: str, i: int | None = None, n: int | None = None, share: tuple[float, float] | None = None):
    """A step that owns the ``i``-th of ``n`` equal parts of the enclosing step, or the ``share`` (from, to) of
    it, e.g. (0.2, 1.0) for its last four fifths; all of it when neither is given."""
    p = current()
    if p is None:
        yield
        return
    p.check()
    lo, hi, _ = p._stack[-1]
    if share is None and i is not None and n:
        share = ((i - 1) / n, i / n)
    if share is not None:
        lo, hi = lo + (hi - lo) * share[0], lo + (hi - lo) * share[1]
    p._stack.append((lo, hi, label))
    p._send(lo)
    try:
        yield
    finally:
        p._stack.pop()
    p._send(hi)
    p.check()


def advance(done: int, total: int, what: str = "") -> None:
    """``done`` of ``total`` units of the innermost step are finished; also a checkpoint."""
    p = current()
    if p is None:
        return
    lo, hi, _ = p._stack[-1]
    p._send(lo + (hi - lo) * done / max(total, 1), f"{done} of {total} {what}".strip() if what else "")
    p.check()


def checkpoint() -> None:
    """Stop here if the user has cancelled."""
    p = current()
    if p is not None:
        p.check()
