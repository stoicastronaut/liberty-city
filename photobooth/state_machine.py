import threading
import time
from typing import Callable


class BoothStateMachine:
    ATTRACT = "attract"
    MODE_SELECT = "mode_select"
    INTRO = "intro"
    COUNTDOWN = "countdown"
    RECORDING = "recording"
    ENCODING = "encoding"
    RESULT = "result"

    def __init__(
        self,
        modes: dict,
        capture_handler: Callable,
        countdown_seconds: float = 3,
        idle_timeout_seconds: float = 30,
        result_timeout_seconds: float = 20,
        clock: Callable = time.monotonic,
        result_handler: Callable | None = None,
        recording_handler: Callable | None = None,
    ):
        self.modes = modes
        self.capture_handler = capture_handler
        self.result_handler = result_handler
        self.recording_handler = recording_handler
        self._recording = None
        self._recording_options = None
        self._instructions = None
        self.countdown_seconds = countdown_seconds
        self.idle_timeout_seconds = idle_timeout_seconds
        self.result_timeout_seconds = result_timeout_seconds
        self.clock = clock
        self.state = self.ATTRACT
        self.mode = None
        self.result = None
        self.selected_frame_id = None
        self.virtual_background = False
        self.completed_captures = 0
        self._capture_results = []
        self._countdown_end = None
        self._result_at = None
        self._last_activity = clock()
        self._lock = threading.Lock()

    def _touch(self):
        self._last_activity = self.clock()

    def _capture_count(self) -> int:
        return max(1, int(getattr(self.mode, "capture_count", 1)))

    def _reset_locked(self):
        if self._recording is not None:
            self._recording.cancel()
        if self.mode is not None:
            end_session = getattr(self.mode, "end_session", None)
            if end_session is not None:
                end_session()
        self._recording = None
        self._recording_options = None
        self._instructions = None
        self.state = self.ATTRACT
        self.mode = None
        self.result = None
        self.selected_frame_id = None
        self.virtual_background = False
        self.completed_captures = 0
        self._capture_results = []
        self._countdown_end = None
        self._result_at = None
        self._touch()

    def reset(self):
        with self._lock:
            self._reset_locked()

    def start(self) -> bool:
        with self._lock:
            if self.state != self.ATTRACT:
                return False
            self.state = self.MODE_SELECT
            self._touch()
            return True

    def select_mode(self, mode_id: str) -> bool:
        with self._lock:
            if self.state != self.MODE_SELECT:
                return False
            self.mode = self.modes[mode_id]
            self.selected_frame_id = getattr(self.mode, "default_frame_id", None)
            if getattr(self.mode, "recording_styles", None):
                self._recording_options = {"style": self.mode.default_style, "stamp": False}
            self._intro_locked()
            return True

    def _intro_locked(self):
        self.result = None
        self.completed_captures = 0
        self._capture_results = []
        start_session = getattr(self.mode, "start_session", None)
        if start_session is not None:
            start_session()
        self._instructions = self.mode.instructions()
        self.state = self.INTRO
        self._touch()

    def record_again(self) -> bool:
        with self._lock:
            if self.state != self.RESULT or not self._recording_options:
                return False
            self._intro_locked()
            return True

    def _background_available(self):
        return getattr(getattr(self.mode, "background", None), "available", False)

    def set_background(self, enabled: bool) -> bool:
        with self._lock:
            if self.state != self.INTRO or not self._background_available():
                return False
            self.virtual_background = enabled
            self._touch()
            return True

    def preview_background(self):
        with self._lock:
            if self.state == self.COUNTDOWN and self.virtual_background:
                return self.selected_frame_id
            return None

    def select_frame(self, frame_id: str) -> bool:
        with self._lock:
            frames = getattr(self.mode, "frames", None)
            if self.state != self.INTRO or not frames:
                return False
            if frame_id not in frames:
                raise KeyError(frame_id)
            self.selected_frame_id = frame_id
            self._touch()
            return True

    def begin_countdown(self, mode_id=None, style=None, stamp=False) -> bool:
        with self._lock:
            if self.state != self.INTRO:
                return False
            if mode_id is not None and self.mode.id != mode_id:
                return False
            if self._recording_options:
                if style is None:
                    style = self._recording_options["style"]
                if style not in self.mode.recording_styles:
                    raise ValueError("Unknown animation style")
                self._recording_options = {"style": style, "stamp": stamp}
            self.result = None
            self.completed_captures = 0
            self._capture_results = []
            self.state = self.COUNTDOWN
            self._countdown_end = self.clock() + self.countdown_seconds
            self._touch()
            return True

    def _result_view_locked(self, capture_count: int) -> dict:
        if capture_count == 1:
            capture = self._capture_results[0]
            view = self.mode.result_view(capture)
            if capture.get("photo_url"):
                view.setdefault("photo_url", capture["photo_url"])
            return view

        captures = list(self._capture_results)
        view = self.mode.result_view({"captures": captures})
        view.setdefault(
            "photo_urls",
            [capture["photo_url"] for capture in captures if capture.get("photo_url")],
        )
        return view

    def poll(self) -> dict:
        with self._lock:
            now = self.clock()
            if self._recording is not None:
                if self._recording.done.is_set():
                    self.result = self._recording.result
                    self._recording = None
                    self.completed_captures = int("error" not in self.result)
                    self.state = self.RESULT
                    self._result_at = now
                elif self._recording.encoding.is_set():
                    self.state = self.ENCODING
            elif self.state == self.COUNTDOWN and now >= self._countdown_end:
                if self._recording_options:
                    self._recording = self.recording_handler(**self._recording_options)
                    self.state = self.RECORDING
                    return self._snapshot_locked(now)
                if getattr(self.mode, "frames", None):
                    context = {"frame_id": self.selected_frame_id}
                    if self.virtual_background:
                        context["virtual_background"] = True
                    capture = self.capture_handler(self.mode, context)
                else:
                    capture = self.capture_handler(self.mode)
                now = self.clock()
                self._capture_results.append(capture)
                self.completed_captures += 1
                capture_count = self._capture_count()
                if self.completed_captures < capture_count:
                    self._countdown_end = now + self.countdown_seconds
                else:
                    self.result = self._result_view_locked(capture_count)
                    self.state = self.RESULT
                    self._result_at = now
                    if self.result_handler is not None:
                        additions = self.result_handler(
                            self.mode, list(self._capture_results)
                        )
                        if additions:
                            self.result.update(additions)
                        now = self.clock()
                        self._result_at = now
                self._touch()
            elif (
                self.state == self.RESULT
                and now - self._result_at >= self.result_timeout_seconds
            ):
                self._reset_locked()
            elif (
                self.state in (self.MODE_SELECT, self.INTRO)
                and now - self._last_activity >= self.idle_timeout_seconds
            ):
                self._reset_locked()
            return self._snapshot_locked(now)

    def snapshot(self) -> dict:
        with self._lock:
            return self._snapshot_locked(self.clock())

    def _snapshot_locked(self, now) -> dict:
        remaining = None
        if self.state == self.COUNTDOWN:
            remaining = max(0.0, round(self._countdown_end - now, 1))
        return {
            "state": self.state,
            "modes": [{"id": m.id, "name": m.name} for m in self.modes.values()],
            "mode": {"id": self.mode.id, "name": self.mode.name} if self.mode else None,
            "frames": [
                {"id": frame.id, "name": frame.name}
                for frame in getattr(self.mode, "frames", {}).values()
            ] if self.mode else [],
            "selected_frame_id": self.selected_frame_id,
            "virtual_background": self.virtual_background,
            "background_available": self._background_available(),
            "instructions": (
                self._instructions
                if self.mode
                and (
                    self.state == self.INTRO
                    or (
                        self.state == self.COUNTDOWN
                        and getattr(
                            self.mode, "show_instructions_during_countdown", False
                        )
                    )
                )
                else None
            ),
            "recording": self._recording.progress() if self._recording else None,
            "recording_options": self._recording_options,
            "challenge": self._instructions.get("challenge") if self._recording_options else None,
            "countdown_remaining": remaining,
            "completed_captures": self.completed_captures,
            "capture_count": self._capture_count() if self.mode else None,
            "result": self.result if self.state == self.RESULT else None,
        }
