import pytest

from photobooth.frames import Frame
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
    capture_count = 1

    def instructions(self):
        return {"tagline": "hi"}

    def on_capture(self, photo_path):
        return {}

    def result_view(self, result):
        return result


class MultiDummyMode(DummyMode):
    id = "multi"
    capture_count = 3


class FrameDummyMode(DummyMode):
    id = "frames"
    default_frame_id = "2027"
    frames = {
        "2027": Frame("2027", "2027"),
        "fireworks": Frame("fireworks", "Fireworks"),
    }


def make_machine(clock, handler=None, mode=None, **kwargs):
    params = dict(
        countdown_seconds=3, idle_timeout_seconds=30, result_timeout_seconds=20
    )
    params.update(kwargs)
    mode = mode or DummyMode()
    return BoothStateMachine(
        {mode.id: mode},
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


def test_three_capture_mode_repeats_full_countdown():
    clock = FakeClock()
    calls = []

    def handler(mode):
        calls.append(mode.id)
        shot = len(calls)
        return {"shot": shot, "photo_url": f"/photos/{shot}.jpg"}

    sm = make_machine(clock, handler=handler, mode=MultiDummyMode())
    sm.start()
    sm.select_mode("multi")
    sm.begin_countdown()
    assert sm.snapshot()["capture_count"] == 3

    for completed in (1, 2):
        clock.advance(3.1)
        snap = sm.poll()
        assert snap["state"] == "countdown"
        assert snap["completed_captures"] == completed
        assert snap["countdown_remaining"] == 3.0

    clock.advance(3.1)
    snap = sm.poll()
    assert snap["state"] == "result"
    assert snap["completed_captures"] == 3
    assert [capture["shot"] for capture in snap["result"]["captures"]] == [1, 2, 3]
    assert snap["result"]["photo_urls"] == [
        "/photos/1.jpg",
        "/photos/2.jpg",
        "/photos/3.jpg",
    ]
    assert calls == ["multi", "multi", "multi"]

    sm.poll()
    assert len(calls) == 3


def test_next_countdown_starts_after_capture_finishes():
    clock = FakeClock()

    def handler(mode):
        clock.advance(0.75)
        return {"ok": True}

    sm = make_machine(clock, handler=handler, mode=MultiDummyMode())
    sm.start()
    sm.select_mode("multi")
    sm.begin_countdown()
    clock.advance(3)
    snap = sm.poll()

    assert snap["completed_captures"] == 1
    assert sm.snapshot()["countdown_remaining"] == 3.0


def test_reset_clears_partial_capture_session():
    clock = FakeClock()
    calls = []

    def handler(mode):
        calls.append(mode.id)
        return {"shot": len(calls)}

    sm = make_machine(clock, handler=handler, mode=MultiDummyMode())
    sm.start()
    sm.select_mode("multi")
    sm.begin_countdown()
    clock.advance(3.1)
    assert sm.poll()["completed_captures"] == 1

    sm.reset()
    calls.clear()
    sm.start()
    sm.select_mode("multi")
    sm.begin_countdown()
    for _ in range(3):
        clock.advance(3.1)
        snap = sm.poll()

    assert snap["state"] == "result"
    assert [capture["shot"] for capture in snap["result"]["captures"]] == [1, 2, 3]
    assert len(calls) == 3


def test_result_handler_adds_collage_exactly_once():
    clock = FakeClock()
    calls = []
    finalized = []

    def handler(mode):
        calls.append(mode.id)
        return {"shot": len(calls), "photo_url": f"/photos/{len(calls)}.jpg"}

    def finalize(mode, captures):
        finalized.append([capture["shot"] for capture in captures])
        return {"collage_url": "/collage.jpg"}

    sm = make_machine(
        clock, handler=handler, mode=MultiDummyMode(), result_handler=finalize
    )
    sm.start()
    sm.select_mode("multi")
    sm.begin_countdown()
    for _ in range(3):
        clock.advance(3.1)
        snap = sm.poll()

    assert snap["state"] == "result"
    assert snap["result"]["collage_url"] == "/collage.jpg"
    assert finalized == [[1, 2, 3]]

    sm.poll()
    assert finalized == [[1, 2, 3]]
    assert len(calls) == 3


def test_result_handler_failure_does_not_trigger_another_capture():
    clock = FakeClock()
    calls = []

    def handler(mode):
        calls.append(mode.id)
        return {"shot": len(calls)}

    def fail_finalization(mode, captures):
        raise RuntimeError("collage failed")

    sm = make_machine(
        clock,
        handler=handler,
        mode=MultiDummyMode(),
        result_handler=fail_finalization,
    )
    sm.start()
    sm.select_mode("multi")
    sm.begin_countdown()
    for _ in range(2):
        clock.advance(3.1)
        sm.poll()
    clock.advance(3.1)

    with pytest.raises(RuntimeError, match="collage failed"):
        sm.poll()

    assert sm.snapshot()["state"] == "result"
    assert sm.poll()["state"] == "result"
    assert len(calls) == 3


def test_frame_selection_is_passed_to_capture():
    clock = FakeClock()
    contexts = []

    def handler(mode, context):
        contexts.append(context)
        return {
            "frame_id": context["frame_id"],
            "frame_name": "Fireworks",
            "photo_url": "/photos/framed.jpg",
        }

    sm = make_machine(clock, handler=handler, mode=FrameDummyMode())
    sm.start()
    sm.select_mode("frames")
    snap = sm.snapshot()
    assert snap["selected_frame_id"] == "2027"
    assert snap["frames"] == [
        {"id": "2027", "name": "2027"},
        {"id": "fireworks", "name": "Fireworks"},
    ]

    assert sm.select_frame("fireworks")
    assert sm.snapshot()["selected_frame_id"] == "fireworks"
    sm.begin_countdown()
    clock.advance(3.1)
    snap = sm.poll()

    assert contexts == [{"frame_id": "fireworks"}]
    assert snap["result"]["frame_id"] == "fireworks"
    assert snap["result"]["photo_url"] == "/photos/framed.jpg"


def test_frame_selection_rejects_invalid_transitions_and_resets():
    clock = FakeClock()
    sm = make_machine(
        clock, handler=lambda mode, context: {}, mode=FrameDummyMode()
    )
    assert not sm.select_frame("2027")
    sm.start()
    sm.select_mode("frames")
    with pytest.raises(KeyError):
        sm.select_frame("missing")
    sm.begin_countdown()
    assert not sm.select_frame("fireworks")

    sm.reset()
    snap = sm.snapshot()
    assert snap["selected_frame_id"] is None
    assert snap["frames"] == []

    sm = make_machine(clock)
    sm.start()
    sm.select_mode("dummy")
    assert not sm.select_frame("2027")
