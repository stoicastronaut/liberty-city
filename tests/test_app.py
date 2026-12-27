import json
from pathlib import Path

from PIL import Image, ImageChops

from photobooth.app import create_app
from photobooth.modes.gta import CAST, CHARACTERS


def make_client(tmp_path, modes=None):
    config = {
        "countdown_seconds": 0,
        "idle_timeout_seconds": 30,
        "result_timeout_seconds": 20,
        "storage_dir": str(tmp_path / "data"),
        "camera": {"backend": "fake"},
        "modes": modes or ["gta"],
    }
    app = create_app(config)
    app.config.update(TESTING=True)
    return app.test_client(), app


def test_full_gta_flow(tmp_path):
    client, app = make_client(tmp_path)

    state = client.get("/api/state").get_json()
    assert state["state"] == "attract"
    assert state["camera_backend"] == "FakeCamera"
    assert [m["id"] for m in state["modes"]] == ["gta"]

    assert client.post("/api/modes/gta/begin").status_code == 409

    assert client.post("/api/start").status_code == 200
    assert client.get("/api/state").get_json()["state"] == "mode_select"

    assert client.post("/api/modes/nope/select").status_code == 404

    assert client.post("/api/modes/gta/select").status_code == 200
    state = client.get("/api/state").get_json()
    assert state["state"] == "intro"
    assert state["mode"]["id"] == "gta"
    assert state["instructions"]["tagline"]

    assert client.post("/api/modes/gta/begin").status_code == 200
    state = client.get("/api/state").get_json()
    assert state["state"] == "result"

    result = state["result"]
    assert result["theme"] == "gta"
    assert "collage_url" not in result
    assert result["character"]["name"]
    assert result["character"]["quote"]
    assert client.get(result["character"]["image_url"]).mimetype == "image/jpeg"
    photo_url = result["photo_url"]

    storage = app.extensions["booth_storage"]
    photo = storage.photos_dir / photo_url.removeprefix("/api/photos/")
    assert photo.exists()
    assert photo.parent == storage.photos_dir / "gta"

    resp = client.get(photo_url)
    assert resp.status_code == 200
    assert resp.mimetype == "image/jpeg"

    lines = (storage.root / "sessions.jsonl").read_text().strip().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record["mode"] == "gta"
    assert record["photo"] == f"gta/{photo.name}"
    assert record["result"]["character"]["name"] == result["character"]["name"]
    assert record["timestamp"]

    assert client.post("/api/modes/gta/begin").status_code == 409

    assert client.post("/api/reset").status_code == 200
    assert client.get("/api/state").get_json()["state"] == "attract"


def test_gta_auto_match_runs_once_per_capture(tmp_path, monkeypatch):
    client, app = make_client(tmp_path)
    matcher = app.extensions["booth"].modes["gta"].matcher
    estimates = iter(["women", "men", None])
    pools = []

    def match(path):
        assert Path(path).is_file()
        return next(estimates)

    def pick(pool):
        pools.append(pool)
        return pool[0]

    monkeypatch.setattr(matcher, "match", match)
    monkeypatch.setattr("photobooth.modes.gta.random.choice", pick)
    for _ in range(3):
        client.post("/api/start")
        client.post("/api/modes/gta/select")
        assert client.post("/api/modes/gta/begin").status_code == 200
        result = client.get("/api/state").get_json()["result"]
        assert result["character"] == pools[-1][0]
        assert "cast" not in result
        assert client.get("/api/state").get_json()["result"] == result
        client.post("/api/reset")

    assert pools == [CAST["women"], CAST["men"], CHARACTERS]
    for character in CHARACTERS:
        assert client.get(character["image_url"]).mimetype == "image/jpeg"


def test_classic_flow_takes_three_photos_and_saves_collage(tmp_path):
    client, app = make_client(tmp_path, ["gta", "photoboot-classic"])
    assert [m["id"] for m in client.get("/api/state").get_json()["modes"]] == [
        "gta",
        "photoboot-classic",
    ]

    client.post("/api/start")
    client.post("/api/modes/photoboot-classic/select")
    client.post("/api/modes/photoboot-classic/begin")

    first = client.get("/api/state").get_json()
    second = client.get("/api/state").get_json()
    third = client.get("/api/state").get_json()
    assert first["state"] == "countdown"
    assert first["completed_captures"] == 1
    assert first["capture_count"] == 3
    assert second["state"] == "countdown"
    assert second["completed_captures"] == 2
    assert third["state"] == "result"
    assert third["completed_captures"] == 3

    result = third["result"]
    assert result["theme"] == "photoboot-classic"
    photo_urls = result["photo_urls"]
    assert len(photo_urls) == 3
    assert len(set(photo_urls)) == 3
    assert all(url.startswith("/api/photos/photoboot-classic/") for url in photo_urls)
    collage_url = result["collage_url"]
    assert collage_url.startswith("/api/collage/photoboot-classic/")

    storage = app.extensions["booth_storage"]
    classic_dir = storage.photos_dir / "photoboot-classic"
    assert len(list(classic_dir.glob("*.jpg"))) == 3
    assert not list(storage.photos_dir.glob("*.jpg"))
    for url in photo_urls:
        photo = storage.photos_dir / url.removeprefix("/api/photos/")
        assert photo.exists()
        assert client.get(url).status_code == 200

    collage_path = (
        storage.photos_dir
        / "photoboot-classic"
        / "collage"
        / collage_url.rsplit("/", 1)[-1]
    )
    assert collage_path.exists()
    collage_response = client.get(collage_url)
    assert collage_response.status_code == 200
    assert collage_response.mimetype == "image/jpeg"
    with Image.open(collage_path) as collage:
        assert collage.height > collage.width
    assert len(list(collage_path.parent.glob("*.jpg"))) == 1

    client.get("/api/state")
    assert len(list(collage_path.parent.glob("*.jpg"))) == 1

    records = [
        json.loads(line)
        for line in (storage.root / "sessions.jsonl").read_text().splitlines()
    ]
    assert len(records) == 4
    photo_records = [record for record in records if "photo" in record]
    collage_records = [
        record for record in records if record.get("record_type") == "collage"
    ]
    assert len(photo_records) == 3
    assert len(collage_records) == 1
    assert all(record["mode"] == "photoboot-classic" for record in records)
    assert all(
        record["photo"].startswith("photoboot-classic/")
        for record in photo_records
    )
    collage_record = collage_records[0]
    assert collage_record["collage"] == (
        f"photos/photoboot-classic/collage/{collage_path.name}"
    )
    assert collage_record["photos"] == [
        url.removeprefix("/api/photos/") for url in photo_urls
    ]
    assert collage_record["result"]["collage_url"] == collage_url


def test_frames_flow_selects_frame_and_saves_composite(tmp_path):
    client, app = make_client(tmp_path, ["gta", "frames"])
    assert client.post("/api/modes/gta/frames/2027/select").status_code == 404

    client.post("/api/start")
    client.post("/api/modes/frames/select")
    state = client.get("/api/state").get_json()
    assert state["state"] == "intro"
    assert state["selected_frame_id"] == "2027"
    assert [frame["id"] for frame in state["frames"]] == [
        "2027",
        "fireworks",
        "vice-neon",
        "gold-confetti",
        "wildflower",
        "minimal-white",
    ]
    assert client.post("/api/modes/frames/frames/missing/select").status_code == 404

    response = client.post("/api/modes/frames/frames/fireworks/select")
    assert response.status_code == 200
    assert response.get_json()["selected_frame_id"] == "fireworks"
    assert client.get("/static/frames/fireworks.jpg").mimetype == "image/jpeg"
    assert client.get("/static/frames/fireworks.png").mimetype == "image/png"

    client.post("/api/modes/frames/begin")
    state = client.get("/api/state").get_json()
    assert state["state"] == "result"
    result = state["result"]
    assert result["frame_id"] == "fireworks"
    assert result["frame_name"] == "Fireworks"
    assert result["headline"] == "Your framed photo"
    assert "collage_url" not in result

    storage = app.extensions["booth_storage"]
    photo_url = result["photo_url"]
    photo = storage.photos_dir / photo_url.removeprefix("/api/photos/")
    assert photo.parent == storage.photos_dir / "frames"
    assert len(list(photo.parent.glob("*.jpg"))) == 1
    assert client.get(photo_url).mimetype == "image/jpeg"
    placeholder = Path(app.static_folder) / "img" / "placeholder.jpg"
    with Image.open(placeholder) as original, Image.open(photo) as framed:
        assert ImageChops.difference(
            original.convert("RGB"), framed.convert("RGB")
        ).getbbox() is not None

    records = [
        json.loads(line)
        for line in (storage.root / "sessions.jsonl").read_text().splitlines()
    ]
    assert len(records) == 1
    assert records[0]["mode"] == "frames"
    assert records[0]["photo"].startswith("frames/")
    assert records[0]["result"]["frame_id"] == "fireworks"
    assert client.post("/api/modes/frames/frames/2027/select").status_code == 409


def test_index_served(tmp_path):
    client, _ = make_client(tmp_path)
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Liberty City Photo Booth" in resp.data


def test_video_feed_streams_jpeg_frames(tmp_path):
    client, _ = make_client(tmp_path)
    resp = client.get("/video_feed", buffered=False)
    chunk = next(resp.response)
    assert chunk.startswith(b"--frame")
    assert b"Content-Type: image/jpeg" in chunk
    assert b"\xff\xd8" in chunk
    resp.close()


def test_two_concurrent_video_streams(tmp_path):
    client, _ = make_client(tmp_path)
    resp1 = client.get("/video_feed", buffered=False)
    resp2 = client.get("/video_feed", buffered=False)
    chunk1 = next(resp1.response)
    chunk2 = next(resp2.response)
    assert b"--frame" in chunk1
    assert b"--frame" in chunk2
    resp1.close()
    resp2.close()


def test_opencv_backend_full_flow(tmp_path, cv2_stub):
    config = {
        "countdown_seconds": 0,
        "storage_dir": str(tmp_path / "data"),
        "camera": {"backend": "opencv"},
        "modes": ["gta"],
    }
    app = create_app(config)
    app.config.update(TESTING=True)
    client = app.test_client()

    state = client.get("/api/state").get_json()
    assert state["camera_backend"] == "OpenCVCamera"

    client.post("/api/start")
    client.post("/api/modes/gta/select")
    client.post("/api/modes/gta/begin")
    state = client.get("/api/state").get_json()
    assert state["state"] == "result"

    resp = client.get(state["result"]["photo_url"])
    assert resp.status_code == 200
    assert resp.mimetype == "image/jpeg"
    assert cv2_stub.max_active == 1


def test_legacy_flat_photo_remains_available(tmp_path):
    client, app = make_client(tmp_path)
    storage = app.extensions["booth_storage"]
    legacy = storage.photos_dir / "legacy.jpg"
    legacy.write_bytes(b"\xff\xd8\xff\xe0")

    resp = client.get("/api/photos/legacy.jpg")

    assert resp.status_code == 200
    assert resp.data == b"\xff\xd8\xff\xe0"


def test_photo_path_traversal_blocked(tmp_path):
    client, _ = make_client(tmp_path)
    resp = client.get("/api/photos/..%2F..%2Fconfig.yaml")
    assert resp.status_code in (403, 404)
