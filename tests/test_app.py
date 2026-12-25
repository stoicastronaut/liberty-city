import json

from photobooth.app import create_app


def make_client(tmp_path):
    config = {
        "countdown_seconds": 0,
        "idle_timeout_seconds": 30,
        "result_timeout_seconds": 20,
        "storage_dir": str(tmp_path / "data"),
        "camera": {"backend": "fake"},
        "modes": ["gta"],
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
    assert result["character"]["name"]
    assert result["character"]["quote"]
    photo_url = result["photo_url"]

    storage = app.extensions["booth_storage"]
    photo = storage.photos_dir / photo_url.rsplit("/", 1)[-1]
    assert photo.exists()

    resp = client.get(photo_url)
    assert resp.status_code == 200
    assert resp.mimetype == "image/jpeg"

    lines = (storage.root / "sessions.jsonl").read_text().strip().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record["mode"] == "gta"
    assert record["photo"] == photo.name
    assert record["result"]["character"]["name"] == result["character"]["name"]
    assert record["timestamp"]

    assert client.post("/api/modes/gta/begin").status_code == 409

    assert client.post("/api/reset").status_code == 200
    assert client.get("/api/state").get_json()["state"] == "attract"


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


def test_photo_path_traversal_blocked(tmp_path):
    client, _ = make_client(tmp_path)
    resp = client.get("/api/photos/..%2F..%2Fconfig.yaml")
    assert resp.status_code in (403, 404)
