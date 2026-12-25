import threading
import time
from typing import Callable


class BoothStateMachine:
    ATTRACT = "attract"
    MODE_SELECT = "mode_select"
    INTRO = "intro"
    COUNTDOWN = "countdown"
    RESULT = "result"

    def __init__(
        self,
        modes: dict,
        capture_handler: Callable,
        countdown_seconds: float = 3,
        idle_timeout_seconds: float = 30,
        result_timeout_seconds: float = 20,
        clock: Callable = time.monotonic,
    ):
        self.modes = modes
        self.capture_handler = capture_handler
        self.countdown_seconds = countdown_seconds
        self.idle_timeout_seconds = idle_timeout_seconds
        self.result_timeout_seconds = result_timeout_seconds
        self.clock = clock
        self.state = self.ATTRACT
        self.mode = None
        self.result = None
        self._countdown_end = None
        self._result_at = None
        self._last_activity = clock()
        self._lock = threading.Lock()

    def _touch(self):
        self._last_activity = self.clock()

    def _reset_locked(self):
        self.state = self.ATTRACT
        self.mode = None
        self.result = None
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
            self.state = self.INTRO
            self._touch()
            return True

    def begin_countdown(self) -> bool:
        with self._lock:
            if self.state != self.INTRO:
                return False
            self.state = self.COUNTDOWN
            self._countdown_end = self.clock() + self.countdown_seconds
            self._touch()
            return True

    def poll(self) -> dict:
        with self._lock:
            now = self.clock()
            if self.state == self.COUNTDOWN and now >= self._countdown_end:
                self.result = self.capture_handler(self.mode)
                self.state = self.RESULT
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
            "instructions": (
                self.mode.instructions()
                if self.state == self.INTRO and self.mode
                else None
            ),
            "countdown_remaining": remaining,
            "result": self.result if self.state == self.RESULT else None,
        }
