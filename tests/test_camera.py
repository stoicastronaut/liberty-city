import importlib.util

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
