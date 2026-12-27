import json
import random
from pathlib import Path

import pytest
from PIL import Image

from photobooth.app import create_app
from photobooth.modes import load_modes
from photobooth.modes.busted import BustedMode
from photobooth.modes.busted_content import (
    CRIMES,
    MAX_BAIL,
    MIN_BAIL,
    POSES,
    SENTENCES,
)
from photobooth.modes.busted_render import (
    CARD_SIZE,
    _mugshot,
    save_criminal_record,
)
from photobooth.state_machine import BoothStateMachine


SUPPLIED_CRIMES = {
    "Double-dipping the nachos",
    "Taking 47 selfies in the bathroom",
    "Leaving the party without saying goodbye",
    "Texting an ex after midnight",
    "Kidnapping the Bluetooth speaker",
    "Financial fraud involving the group dinner bill",
    "Premeditated destruction of the dance floor",
    "Organising an illegal afterparty",
    "Attempting to bring 2026 problems into 2027",
    "Grand theft of the last slice of pizza.",
}

SUPPLIED_SENTENCES = {
    "Three mandatory shots of water.",
    "Lifetime ban from controlling the music.",
    "Five years of assembling IKEA furniture.",
    "Community service as the designated photographer.",
    "Mandatory dance battle with another suspect.",
    "Immediate deportation to the dance floor.",
    "Mandatory karaoke until 3 AM.",
}


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


@pytest.fixture
def original_photo(tmp_path):
    path = tmp_path / "data" / "photos" / "busted" / "original.jpg"
    path.parent.mkdir(parents=True)
    Image.new("RGB", (320, 240), (180, 80, 40)).save(path, quality=95)
    return path


def make_mode(tmp_path, seed=7):
    return BustedMode(
        storage_root=tmp_path / "data",
        rng=random.Random(seed),
    )


def make_client(tmp_path, **overrides):
    config = {
        "countdown_seconds": 0,
        "idle_timeout_seconds": 30,
        "result_timeout_seconds": 20,
        "storage_dir": str(tmp_path / "data"),
        "camera": {"backend": "fake"},
        "modes": ["busted"],
    }
    config.update(overrides)
    app = create_app(config)
    app.config.update(TESTING=True)
    return app.test_client(), app


def test_content_database_is_large_unique_and_contains_all_examples():
    descriptions = [crime["crime"] for crime in CRIMES]
    assert len(CRIMES) >= 60
    assert len(descriptions) == len(set(descriptions))
    assert SUPPLIED_CRIMES <= set(descriptions)
    assert set(POSES) == {
        "Look like you just got caught.",
        "Pretend you're completely innocent.",
        "Give us your most intimidating stare.",
        "Look like you regret everything.",
        "Act like your lawyer is on the way.",
        "Show us your worst passport face.",
    }
    assert SUPPLIED_SENTENCES <= set(SENTENCES)
    for crime in CRIMES:
        assert isinstance(crime["crime"], str) and crime["crime"]
        assert isinstance(crime["wanted_level"], int)
        assert 1 <= crime["wanted_level"] <= 5


def test_random_records_are_valid_not_exact_random_values(tmp_path):
    mode = make_mode(tmp_path, seed=19)
    records = [mode.generate_record() for _ in range(250)]
    crimes = {crime["crime"]: crime["wanted_level"] for crime in CRIMES}

    for record in records:
        assert record["crime"] in crimes
        assert record["wanted_level"] == crimes[record["crime"]]
        assert record["wanted_stars"] == (
            "★" * record["wanted_level"] + "☆" * (5 - record["wanted_level"])
        )
        assert record["sentence"] in SENTENCES
        assert record["pose"] in POSES
        assert MIN_BAIL <= record["bail"] <= MAX_BAIL
        assert record["bail_amount"] == record["bail"]
        assert record["bail_formatted"] == f"€{record['bail']:,}"
        assert record["case_number"]

    assert len({record["case_number"] for record in records}) == len(records)
    assert len({record["crime"] for record in records}) > 1
    assert len({record["sentence"] for record in records}) > 1
    assert len({record["bail"] for record in records}) > 1


def test_pose_is_stable_and_refreshes_for_the_next_guest(tmp_path):
    mode = make_mode(tmp_path)
    first_pose = mode.start_session()
    first = mode.instructions()
    assert first["pose"] == first_pose
    assert first["instruction"] == first_pose
    for _ in range(20):
        assert mode.instructions() == first

    mode.end_session()
    second = mode.instructions()
    assert second["pose"] in POSES
    assert second["pose"] != first_pose
    mode.end_session()
    third = mode.instructions()
    assert third["pose"] in POSES
    assert third["pose"] != second["pose"]


def test_state_machine_keeps_pose_through_countdown_and_automatic_reset(tmp_path, original_photo):
    clock = FakeClock()
    mode = make_mode(tmp_path)
    captures = []

    def capture(active_mode):
        captures.append(active_mode.id)
        result = active_mode.generate_record(str(original_photo))
        result["photo_url"] = "/api/photos/busted/fake.jpg"
        return result

    machine = BoothStateMachine(
        {"busted": mode},
        capture_handler=capture,
        countdown_seconds=3,
        result_timeout_seconds=20,
        clock=clock,
    )
    assert machine.start()
    assert machine.select_mode("busted")
    intro = machine.snapshot()
    pose = intro["instructions"]["pose"]
    assert machine.snapshot()["instructions"]["pose"] == pose
    assert machine.begin_countdown()
    assert machine.snapshot()["instructions"]["pose"] == pose
    clock.advance(1)
    assert machine.poll()["instructions"]["pose"] == pose
    clock.advance(2)
    result = machine.poll()
    assert result["state"] == "result"
    assert result["result"]["pose"] == pose
    assert captures == ["busted"]
    assert machine.poll()["state"] == "result"
    assert captures == ["busted"]

    clock.advance(20)
    assert machine.poll()["state"] == "attract"
    assert machine.start()
    assert machine.select_mode("busted")
    assert machine.snapshot()["instructions"]["pose"] != pose


def test_capture_preserves_original_and_saves_unique_jpegs(tmp_path, original_photo):
    mode = make_mode(tmp_path, seed=11)
    original_bytes = original_photo.read_bytes()

    first = mode.on_capture(str(original_photo))
    second = mode.on_capture(str(original_photo))

    assert original_photo.read_bytes() == original_bytes
    first_path = Path(first["record_path"])
    second_path = Path(second["record_path"])
    records_dir = tmp_path / "data" / "photos" / "busted" / "records"
    assert first_path.parent == records_dir
    assert second_path.parent == records_dir
    assert first_path != second_path
    assert first["case_number"] != second["case_number"]
    assert first["record"] == f"photos/busted/records/{first_path.name}"
    assert len(list(records_dir.glob("*.jpg"))) == 2
    assert not [path for path in records_dir.iterdir() if ".tmp" in path.name]
    for path in (first_path, second_path):
        with Image.open(path) as record:
            assert record.format == "JPEG"
            assert record.size == CARD_SIZE
            assert record.mode == "RGB"


def test_failed_record_write_is_atomic_and_leaves_no_partial_file(
    tmp_path, original_photo, monkeypatch
):
    mode = make_mode(tmp_path)
    record = mode.generate_record(str(original_photo))
    records_dir = tmp_path / "data" / "photos" / "busted" / "records"

    def fail_save(*args, **kwargs):
        raise RuntimeError("simulated JPEG failure")

    monkeypatch.setattr(Image.Image, "save", fail_save)
    with pytest.raises(RuntimeError, match="simulated JPEG failure"):
        save_criminal_record(original_photo, record, records_dir)
    assert records_dir.is_dir()
    assert list(records_dir.iterdir()) == []
    assert original_photo.is_file()


def test_mugshot_treatment_reduces_color_saturation(tmp_path):
    photo = tmp_path / "red.jpg"
    Image.new("RGB", (80, 80), (240, 20, 20)).save(photo)
    processed = _mugshot(photo, (80, 80))
    try:
        red, green, blue = processed.getpixel((40, 40))
        assert max(red, green, blue) - min(red, green, blue) < 180
    finally:
        processed.close()


def test_busted_registry_receives_the_storage_root(tmp_path):
    modes = load_modes(["busted"], storage_root=tmp_path / "data")
    assert isinstance(modes["busted"], BustedMode)
    assert modes["busted"].capture_count == 1
    assert modes["busted"].records_dir == tmp_path / "data" / "photos" / "busted" / "records"


def test_fake_camera_flow_serves_record_and_metadata(tmp_path):
    client, app = make_client(tmp_path)
    index = client.get("/")
    assert b"busted.css" in index.data
    assert b"busted.js" in index.data

    assert client.post("/api/start").status_code == 200
    selected = client.post("/api/modes/busted/select")
    assert selected.status_code == 200
    first_intro = selected.get_json()
    pose = first_intro["instructions"]["pose"]
    assert client.get("/api/state").get_json()["instructions"]["pose"] == pose
    assert client.get("/api/state").get_json()["instructions"]["pose"] == pose

    begun = client.post("/api/modes/busted/begin")
    assert begun.status_code == 200
    assert begun.get_json()["state"] == "countdown"
    assert begun.get_json()["instructions"]["pose"] == pose
    state = client.get("/api/state").get_json()
    assert state["state"] == "result"
    assert state["completed_captures"] == 1
    assert state["capture_count"] == 1
    result = state["result"]
    assert result["theme"] == "busted"
    assert result["pose"] == pose
    assert result["record_url"].startswith("/api/busted/records/")
    assert result["photo_url"].startswith("/api/photos/busted/")
    assert "record_path" not in result

    storage = app.extensions["booth_storage"]
    photos = list((storage.photos_dir / "busted").glob("*.jpg"))
    records = list((storage.photos_dir / "busted" / "records").glob("*.jpg"))
    assert len(photos) == 1
    assert len(records) == 1
    camera = app.extensions["booth_camera"]
    assert photos[0].read_bytes() == camera._frame
    record_response = client.get(result["record_url"])
    assert record_response.status_code == 200
    assert record_response.mimetype == "image/jpeg"
    assert record_response.data == records[0].read_bytes()
    record_response.close()
    photo_response = client.get(result["photo_url"])
    assert photo_response.data == photos[0].read_bytes()
    photo_response.close()

    lines = (storage.root / "sessions.jsonl").read_text().splitlines()
    assert len(lines) == 1
    metadata = json.loads(lines[0])
    assert metadata["mode"] == "busted"
    assert metadata["record_type"] == "busted_record"
    assert metadata["record"] == f"photos/busted/records/{records[0].name}"
    assert metadata["record_url"] == result["record_url"]
    assert metadata["result"]["record_url"] == result["record_url"]
    assert metadata["result"]["photo_url"] == result["photo_url"]

    assert client.get("/api/busted/records/missing.jpg").status_code == 404
    assert client.get("/api/busted/records/..%2F..%2Fconfig.yaml").status_code in (403, 404)
    assert client.get("/api/busted/records/%2E%2E%2Fconfig.yaml").status_code in (403, 404)
    assert client.get("/api/busted/records/.hidden.tmp.jpg").status_code == 404
    assert client.get(result["record_url"] + "/extra").status_code == 404

    client.post("/api/reset")
    client.post("/api/start")
    next_guest = client.post("/api/modes/busted/select").get_json()
    assert next_guest["instructions"]["pose"] in POSES
    assert next_guest["instructions"]["pose"] != pose


def test_record_route_does_not_serve_original_photo_directory(tmp_path):
    client, _ = make_client(tmp_path)
    response = client.get("/api/busted/records/..%2Fphotos%2Fbusted%2Foriginal.jpg")
    assert response.status_code in (403, 404)


def test_filenames_stay_unique_when_uuid_and_time_are_repeated(
    tmp_path, original_photo, monkeypatch
):
    from datetime import datetime
    from types import SimpleNamespace
    import photobooth.modes.busted_render as renderer

    record = make_mode(tmp_path).generate_record(str(original_photo))

    class FixedDateTime:
        @classmethod
        def now(cls, tz):
            return datetime(2027, 1, 1, tzinfo=tz)

    monkeypatch.setattr(renderer, "datetime", FixedDateTime)
    monkeypatch.setattr(renderer.uuid, "uuid4", lambda: SimpleNamespace(hex="fixed"))
    records_dir = tmp_path / "data" / "photos" / "busted" / "records"
    first = save_criminal_record(original_photo, record, records_dir)
    second = save_criminal_record(original_photo, record, records_dir)
    assert first != second
    assert first.is_file() and second.is_file()
    assert len(list(records_dir.glob("*.jpg"))) == 2


def test_record_route_rejects_symlink_escape(tmp_path):
    client, app = make_client(tmp_path)
    storage = app.extensions["booth_storage"]
    records_dir = storage.photos_dir / "busted" / "records"
    records_dir.mkdir(parents=True)
    outside = tmp_path / "outside.jpg"
    outside.write_bytes(b"not a record")
    (records_dir / "escape.jpg").symlink_to(outside)
    assert client.get("/api/busted/records/escape.jpg").status_code == 404
