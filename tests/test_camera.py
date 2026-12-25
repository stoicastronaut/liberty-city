import importlib
import threading
import time

import pytest

from photobooth.hardware.camera import (
    FakeCamera,
    OpenCVCamera,
    Picamera2Camera,
    create_camera,
)


def test_fake_camera_produces_jpeg(tmp_path):
    cam = create_camera({"backend": "fake"})
    cam.start()
    assert cam.preview_frame()[:2] == b"\xff\xd8"
    dest = tmp_path / "photo.jpg"
    cam.capture(dest)
    assert dest.exists()
    assert dest.read_bytes()[:2] == b"\xff\xd8"
    cam.close()
    assert not cam.started


def _can_import(name):
    try:
        importlib.import_module(name)
        return True
    except Exception:
        return False


def test_auto_backend_matches_environment():
    cam = create_camera({"backend": "auto"})
    if _can_import("picamera2") and _can_import("PIL"):
        assert isinstance(cam, Picamera2Camera)
    elif _can_import("cv2"):
        assert isinstance(cam, OpenCVCamera)
    else:
        assert isinstance(cam, FakeCamera)


def test_unknown_backend_raises():
    with pytest.raises(ValueError):
        create_camera({"backend": "nope"})


def test_picamera2_requires_start():
    cam = Picamera2Camera({})
    with pytest.raises(RuntimeError):
        cam.preview_frame()
    with pytest.raises(RuntimeError):
        cam.capture("out.jpg")


class StubPicam:
    def __init__(self):
        self.active = 0
        self.max_active = 0
        self._guard = threading.Lock()

    def _enter(self):
        with self._guard:
            self.active += 1
            self.max_active = max(self.max_active, self.active)

    def _exit(self):
        with self._guard:
            self.active -= 1

    def create_preview_configuration(self, **kwargs):
        return {"kind": "preview"}

    def create_still_configuration(self, **kwargs):
        return {"kind": "still"}

    def configure(self, config):
        pass

    def start(self):
        pass

    def stop(self):
        pass

    def capture_array(self, name):
        self._enter()
        try:
            time.sleep(0.02)
            return object()
        finally:
            self._exit()


def make_stubbed_camera():
    cam = Picamera2Camera({})
    cam._picam = StubPicam()
    cam._encode_jpeg = lambda frame, quality: b"\xff\xd8\xff\xe0"
    cam._save_jpeg = lambda frame, dest, quality: None
    return cam


def test_picamera2_serializes_concurrent_access():
    cam = make_stubbed_camera()
    errors = []

    def consume():
        try:
            for _ in range(5):
                cam.preview_frame()
        except Exception as exc:
            errors.append(exc)

    def capture():
        try:
            cam.capture("out.jpg")
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=consume) for _ in range(3)]
    threads.append(threading.Thread(target=capture))
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert not errors
    assert cam._picam.max_active == 1


def test_opencv_camera_flow(tmp_path, cv2_stub):
    cam = OpenCVCamera({"index": 0})
    cam.start()
    assert cam.preview_frame()[:2] == b"\xff\xd8"
    dest = tmp_path / "photo.jpg"
    cam.capture(dest)
    assert dest.read_bytes()[:2] == b"\xff\xd8"
    cam.close()
    assert cv2_stub.released


def test_opencv_camera_open_failure(cv2_stub_factory):
    cv2_stub_factory(opened=False)
    cam = OpenCVCamera({})
    with pytest.raises(RuntimeError, match="Could not open camera"):
        cam.start()


def test_opencv_camera_requires_start():
    cam = OpenCVCamera({})
    with pytest.raises(RuntimeError):
        cam.preview_frame()
    with pytest.raises(RuntimeError):
        cam.capture("out.jpg")


def test_opencv_serializes_concurrent_access(tmp_path, cv2_stub):
    cam = OpenCVCamera({})
    cam.start()
    errors = []

    def consume():
        try:
            for _ in range(5):
                cam.preview_frame()
        except Exception as exc:
            errors.append(exc)

    def capture():
        try:
            cam.capture(str(tmp_path / "out.jpg"))
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=consume) for _ in range(3)]
    threads.append(threading.Thread(target=capture))
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert not errors
    assert cv2_stub.max_active == 1
