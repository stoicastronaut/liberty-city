import importlib.util
import threading
import time

import pytest

from photobooth.hardware.camera import FakeCamera, Picamera2Camera, create_camera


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


def test_auto_backend_matches_environment():
    cam = create_camera({"backend": "auto"})
    picamera2_available = importlib.util.find_spec("picamera2") is not None
    pil_available = importlib.util.find_spec("PIL") is not None
    if picamera2_available and pil_available:
        assert isinstance(cam, Picamera2Camera)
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
