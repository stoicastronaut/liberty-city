import pytest

from photobooth.state_machine import BoothStateMachine


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


class DummyMode:
    id = "dummy"
    name = "Dummy Mode"

    def instructions(self):
        return {"tagline": "hi"}

    def on_capture(self, photo_path):
        return {}

    def result_view(self, result):
        return {}


def make_machine(clock, handler=None, **kwargs):
    params = dict(
        countdown_seconds=3, idle_timeout_seconds=30, result_timeout_seconds=20
    )
    params.update(kwargs)
    return BoothStateMachine(
        {"dummy": DummyMode()},
        capture_handler=handler or (lambda mode: {"ok": True}),
        clock=clock,
        **params,
    )


def test_happy_path():
    clock = FakeClock()
    calls = []
    sm = make_machine(clock, handler=lambda mode: calls.append(mode.id) or {"ok": True})

    assert sm.snapshot()["state"] == "attract"
    assert sm.start()
    assert sm.select_mode("dummy")
    snap = sm.snapshot()
    assert snap["state"] == "intro"
    assert snap["instructions"] == {"tagline": "hi"}
    assert sm.begin_countdown()

    snap = sm.poll()
    assert snap["state"] == "countdown"
    assert snap["countdown_remaining"] == 3.0

    clock.advance(2)
    assert sm.poll()["countdown_remaining"] == 1.0

    clock.advance(1.1)
    snap = sm.poll()
    assert snap["state"] == "result"
    assert snap["result"] == {"ok": True}
    assert calls == ["dummy"]

    sm.poll()
    assert calls == ["dummy"]

    clock.advance(21)
    assert sm.poll()["state"] == "attract"


def test_idle_timeout_returns_to_attract():
    clock = FakeClock()
    sm = make_machine(clock)
    sm.start()
    clock.advance(31)
    assert sm.poll()["state"] == "attract"


def test_countdown_is_not_interrupted_by_idle_timeout():
    clock = FakeClock()
    sm = make_machine(clock, idle_timeout_seconds=2)
    sm.start()
    sm.select_mode("dummy")
    sm.begin_countdown()
    clock.advance(2.5)
    assert sm.poll()["state"] == "countdown"


def test_invalid_transitions_rejected():
    clock = FakeClock()
    sm = make_machine(clock)
    assert not sm.begin_countdown()
    assert not sm.select_mode("dummy")
    sm.start()
    assert not sm.start()
    with pytest.raises(KeyError):
        sm.select_mode("nope")


def test_reset_from_any_state():
    clock = FakeClock()
    sm = make_machine(clock)
    sm.start()
    sm.select_mode("dummy")
    sm.begin_countdown()
    sm.reset()
    snap = sm.snapshot()
    assert snap["state"] == "attract"
    assert snap["mode"] is None
    assert snap["result"] is None
