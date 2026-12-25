import importlib.machinery
import sys
import threading
import time
import types
from pathlib import Path

import pytest


class StubEncoded:
    def __init__(self, data: bytes):
        self._data = data

    def tobytes(self) -> bytes:
        return self._data


class StubCapture:
    def __init__(self, opened: bool = True):
        self._opened = opened
        self.released = False
        self.active = 0
        self.max_active = 0
        self._guard = threading.Lock()

    def isOpened(self):
        return self._opened

    def set(self, *args):
        pass

    def read(self):
        with self._guard:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        try:
            time.sleep(0.01)
            return True, object()
        finally:
            with self._guard:
                self.active -= 1

    def release(self):
        self.released = True


def make_cv2_stub(cap: StubCapture) -> types.ModuleType:
    cv2 = types.ModuleType("cv2")
    cv2.__spec__ = importlib.machinery.ModuleSpec("cv2", loader=None)
    cv2.CAP_PROP_FRAME_WIDTH = 3
    cv2.CAP_PROP_FRAME_HEIGHT = 4
    cv2.IMWRITE_JPEG_QUALITY = 1
    cv2.VideoCapture = lambda index: cap
    cv2.resize = lambda frame, size: frame
    cv2.imencode = lambda ext, frame, params: (True, StubEncoded(b"\xff\xd8\xff\xe0"))

    def imwrite(path, frame, params):
        Path(path).write_bytes(b"\xff\xd8\xff\xe0")
        return True

    cv2.imwrite = imwrite
    return cv2


@pytest.fixture
def cv2_stub_factory(monkeypatch):
    def factory(opened: bool = True) -> StubCapture:
        cap = StubCapture(opened=opened)
        monkeypatch.setitem(sys.modules, "cv2", make_cv2_stub(cap))
        return cap

    return factory


@pytest.fixture
def cv2_stub(cv2_stub_factory) -> StubCapture:
    return cv2_stub_factory()
