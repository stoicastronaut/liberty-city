import io
import json
import threading
import time

import pytest
from PIL import Image, ImageDraw, ImageSequence

from photobooth.app import create_app
from photobooth.modes import gif_booth


class MovingCamera:
    def __init__(self):
        self.calls = 0

    def start(self):
        pass

    def preview_frame(self):
        image = Image.new("RGB", (640, 360), "black")
        x = self.calls * 16
        ImageDraw.Draw(image).rectangle((x, 50, x + 12, 100), fill="white")
        self.calls += 1
        output = io.BytesIO()
        image.save(output, "JPEG")
        return output.getvalue()


def setup_booth(tmp_path, camera):
    app = create_app({
        "storage_dir": tmp_path,
        "countdown_seconds": 0,
        "modes": ["gif-booth"],
    }, camera=camera)
    app.testing = True
    client = app.test_client()
    client.post("/api/start")
    intro = client.post("/api/modes/gif-booth/select").get_json()
    assert intro["recording_options"] == {"style": "boomerang", "stamp": False}
    assert intro["challenge"] == client.get("/api/state").get_json()["challenge"]
    return client


def wait_for_result(client):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        state = client.get("/api/state").get_json()
        if state["state"] == "result":
            return state["result"]
        time.sleep(0.02)
    pytest.fail("GIF did not finish")


def test_gif_lifecycle(tmp_path):
    camera = MovingCamera()
    client = setup_booth(tmp_path, camera)
    begin = "/api/modes/gif-booth/begin"
    assert client.post(begin, data={"style": "invalid"}).status_code == 400
    assert client.post(begin, data={"stamp": "on"}).status_code == 200
    state = client.get("/api/state").get_json()
    assert state["state"] == "recording"
    assert state["recording"]["duration"] == 3
    assert client.post(begin).status_code == 409
    assert client.post("/api/modes/gif-booth/again").status_code == 409
    result = wait_for_result(client)
    assert camera.calls == 36
    assert result["style"] == "boomerang"
    assert client.get("/api/state").get_json()["result"] == result
    response = client.get(result["gif_url"])
    assert response.mimetype == "image/gif"
    with Image.open(io.BytesIO(response.data)) as gif:
        assert gif.size == (640, 360)
        assert gif.info["loop"] == 0
        positions = []
        duration = 0
        for frame in ImageSequence.Iterator(gif):
            positions.append(frame.convert("L").crop((0, 60, 640, 80)).getbbox()[0])
            duration += frame.info["duration"]
        assert len(positions) == 70
        assert positions[:36] == sorted(set(positions))
        assert positions[36:] == positions[34:0:-1]
        assert duration == 5830
    thumbnail = client.get(result["thumbnail_url"])
    with Image.open(io.BytesIO(thumbnail.data)) as image:
        assert image.size == (320, 180)
        assert image.crop((250, 155, 315, 174)).convert("L").getextrema()[1] > 100
    metadata = json.loads((tmp_path / "sessions.jsonl").read_text())
    assert metadata["result"] == result
    assert metadata["gif"].startswith("photos/gif-booth/gifs/")
    assert metadata["thumbnail"].startswith("photos/gif-booth/thumbnails/")
    assert (tmp_path / metadata["gif"]).read_bytes() == response.data
    assert (tmp_path / metadata["thumbnail"]).read_bytes() == thumbnail.data

    again = client.post("/api/modes/gif-booth/again").get_json()
    assert again["state"] == "intro"
    assert again["challenge"] != state["challenge"]
    assert again["recording_options"]["stamp"]
    assert again["result"] is None
    assert client.post("/api/reset").get_json()["recording_options"] is None


@pytest.mark.parametrize(("style", "duration"), [("classic", 3000), ("fast-forward", 1500)])
def test_forward_timings(style, duration):
    frames = [Image.new("RGB", (80, 45), (i * 7, 0, 0)) for i in range(36)]
    output = io.BytesIO()
    gif_booth._encode(frames, style, output)
    with Image.open(output) as gif:
        assert gif.n_frames == 36
        assert sum(frame.info["duration"] for frame in ImageSequence.Iterator(gif)) == duration


def test_reset_during_encoding_discards_take(tmp_path, monkeypatch):
    camera = MovingCamera()
    client = setup_booth(tmp_path, camera)
    encoding = threading.Event()
    release = threading.Event()

    def hold_encoder(frames, style, destination):
        destination.write_bytes(b"partial")
        encoding.set()
        release.wait(5)

    monkeypatch.setattr(gif_booth, "_encode", hold_encoder)
    monkeypatch.setattr(gif_booth, "FPS", 1)
    monkeypatch.setattr(gif_booth, "SECONDS", 1)
    client.post("/api/modes/gif-booth/begin")
    client.get("/api/state")
    worker = client.application.extensions["booth"]._recording
    try:
        assert encoding.wait(5)
        assert client.get("/api/state").get_json()["state"] == "encoding"
        client.post("/api/reset")
    finally:
        release.set()
    assert worker.done.wait(3)
    assert client.get("/api/state").get_json()["state"] == "attract"
    assert not any(path.is_file() for path in tmp_path.rglob("*"))


def test_camera_failure_offers_retry(tmp_path, monkeypatch):
    camera = MovingCamera()
    monkeypatch.setattr(camera, "preview_frame", lambda: b"bad frame")
    client = setup_booth(tmp_path, camera)
    monkeypatch.setattr(gif_booth, "SECONDS", 1)
    client.post("/api/modes/gif-booth/begin")
    assert "error" in wait_for_result(client)
    assert client.post("/api/modes/gif-booth/again").get_json()["state"] == "intro"
    assert not (tmp_path / "sessions.jsonl").exists()
