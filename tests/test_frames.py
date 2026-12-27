import shutil
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from photobooth.frames import FRAMES, apply_frame, composite_frame, get_frame
from photobooth.modes.frames import FramesMode

PLACEHOLDER = Path(__file__).resolve().parents[1] / "photobooth/ui/static/img/placeholder.jpg"


def test_frame_overlays_and_previews_exist():
    assert list(FRAMES) == [
        "2027",
        "fireworks",
        "vice-neon",
        "gold-confetti",
        "wildflower",
        "minimal-white",
    ]
    for frame in FRAMES.values():
        assert frame.overlay_path.exists()
        assert frame.preview_path.exists()
        with Image.open(frame.overlay_path) as overlay:
            assert overlay.format == "PNG"
            assert overlay.mode == "RGBA"
            assert overlay.size == (1920, 1080)
            assert overlay.getchannel("A").getextrema() == (0, 255)
        with Image.open(frame.preview_path) as preview:
            assert preview.format == "JPEG"
            assert preview.size == (640, 360)


def test_every_frame_changes_the_photo():
    for frame_id in FRAMES:
        with Image.new("RGB", (640, 360), (80, 90, 100)) as source:
            framed = composite_frame(source, frame_id)
            assert ImageChops.difference(source, framed).getbbox() is not None
            framed.close()


def test_apply_frame_replaces_photo_atomically(tmp_path):
    photo = tmp_path / "photo.jpg"
    Image.new("RGB", (640, 360), (20, 40, 60)).save(photo)

    result = apply_frame(str(photo), "minimal-white")

    assert result == photo
    assert [path.name for path in tmp_path.iterdir()] == [photo.name]
    with Image.open(photo) as framed:
        center = framed.getpixel((320, 180))
        assert all(abs(actual - expected) < 10 for actual, expected in zip(center, (20, 40, 60)))
        bottom = framed.getpixel((320, 340))
        assert all(channel > 240 for channel in bottom)


def test_frames_mode_uses_the_selected_frame(tmp_path):
    photo = tmp_path / "framed.jpg"
    shutil.copyfile(PLACEHOLDER, photo)
    mode = FramesMode()

    result = mode.on_capture(str(photo), {"frame_id": "fireworks"})

    assert result["frame_id"] == "fireworks"
    assert result["frame_name"] == "Fireworks"
    view = mode.result_view(result)
    assert view["theme"] == "frames"
    assert view["headline"] == "Your framed photo"
    assert view["frame_id"] == "fireworks"
    with Image.open(PLACEHOLDER) as original, Image.open(photo) as framed:
        assert ImageChops.difference(
            original.convert("RGB"), framed.convert("RGB")
        ).getbbox() is not None


def test_unknown_frame_is_rejected():
    with pytest.raises(KeyError):
        get_frame("missing")
    with Image.new("RGB", (640, 360)) as source:
        with pytest.raises(KeyError):
            composite_frame(source, "missing")
