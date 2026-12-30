from io import BytesIO

import pytest
from PIL import Image, ImageOps, ImageChops, ImageStat

from photobooth.app import create_app
from photobooth.frames import ASSET_DIR, FRAMES, composite_frame
from photobooth.frames.background import Background
from photobooth.hardware.camera import FakeCamera

pytest.importorskip("cv2")
URL = "/api/modes/frames/background/"


def test_virtual_background_flow(tmp_path):
    camera = FakeCamera()
    sample = ASSET_DIR.parent / "img/gta-vi/jason-and-lucia.jpg"
    with Image.open(sample) as image:
        source = ImageOps.fit(image, (640, 360))
    buf = BytesIO()
    source.save(buf, "JPEG", quality=95)
    camera._frame = buf.getvalue()
    app = create_app(dict(countdown_seconds=0, storage_dir=str(tmp_path), modes=["frames"]), camera)
    client = app.test_client()
    assert client.post(URL + "on").status_code == 409
    client.post("/api/start")
    state = client.post("/api/modes/frames/select").get_json()
    assert state["background_available"] and not state["virtual_background"]
    assert client.post(URL + "invalid").status_code == 400
    assert client.post(URL + "on").get_json()["virtual_background"]
    assert not client.post(URL + "off").get_json()["virtual_background"]
    client.post(URL + "on")
    client.post("/api/modes/frames/frames/fireworks/select")
    client.post("/api/modes/frames/begin")
    assert client.post(URL + "off").status_code == 409
    with client.get("/video_feed", buffered=False) as feed:
        jpeg = next(feed.response).split(b"\r\n\r\n", 1)[1]
        with Image.open(BytesIO(jpeg)) as preview:
            check_people_and_scene(source, preview)
    result = client.get("/api/state").get_json()["result"]
    with Image.open(BytesIO(client.get(result["photo_url"]).data)) as saved:
        check_people_and_scene(composite_frame(source, "fireworks"), saved)
    assert not client.post("/api/reset").get_json()["virtual_background"]


def check_people_and_scene(original, output):
    diff = ImageChops.difference(original, output)
    for box in [(350, 115, 410, 203), (485, 130, 535, 190)]:
        assert max(ImageStat.Stat(diff.crop(box)).mean) < 14
    assert max(ImageStat.Stat(diff.crop((100, 120, 200, 200))).mean) > 25


def test_empty_mask_preserves_photo(monkeypatch):
    bg = Background()
    monkeypatch.setattr(bg, "_infer", lambda rgb: bg.np.zeros((144, 256)))
    assert bg.replace(Image.new("RGB", (640, 360)), "2027") is None
    assert bg.preview(b"bad jpeg", "2027") == b"bad jpeg"


def test_scene_assets():
    for frame_id in FRAMES:
        for suffix in (".jpg", "-preview.jpg"):
            with Image.open(ASSET_DIR.parent / "backgrounds" / (frame_id + suffix)) as image:
                image.verify()
