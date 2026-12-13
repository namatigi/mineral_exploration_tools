"""Progress and cancelling (zamex.progress): how stages share the bar, and how Cancel stops a step."""

import threading

import pytest

from zamex import progress


def _recorder():
    seen = []
    return progress.Progress(lambda fraction, where: seen.append((round(fraction, 3), where))), seen


def test_stages_and_steps_fill_the_bar_in_order():
    p, seen = _recorder()
    with progress.running(p):
        with progress.stage("Load", 1, 2):
            for i in range(4):
                progress.advance(i + 1, 4, "grids")
        with progress.stage("Train", 2, 2):
            with progress.stage("fold 1", 1, 2):
                progress.advance(1, 1, "rounds")
            with progress.stage("final", 2, 2):
                progress.advance(2, 2, "rounds")
    fractions = [f for f, _ in seen]
    assert fractions == sorted(fractions) and fractions[-1] == 1.0
    assert (0.25, "Load · 2 of 4 grids") in seen
    assert (1.0, "Train · final · 2 of 2 rounds") in seen


def test_a_stage_can_take_a_share_of_the_bar():
    p, seen = _recorder()
    with progress.running(p), progress.stage("pipeline", share=(0.2, 1.0)):
        progress.advance(1, 2)
    assert (0.6, "pipeline") in seen


def test_nothing_happens_without_a_reporter():
    """The command line installs none: every call is a no-op."""
    progress.advance(1, 2, "steps")
    progress.checkpoint()
    with progress.stage("anything", 1, 2):
        progress.advance(2, 2)


def test_cancel_stops_at_the_next_checkpoint_and_is_not_an_ordinary_error():
    p, _ = _recorder()
    p.cancel()
    with progress.running(p), pytest.raises(progress.Cancelled):
        try:
            progress.advance(1, 3, "steps")
        except Exception:  # noqa: BLE001  (code that carries on after ordinary errors must not swallow it)
            pytest.fail("Cancel was caught as an ordinary error")

    other = []  # the reporter belongs to its thread: another thread carries on
    with progress.running(p):
        t = threading.Thread(target=lambda: (progress.advance(1, 1), other.append("ran")))
        t.start()
        t.join()
    assert other == ["ran"]
