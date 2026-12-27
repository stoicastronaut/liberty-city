import copy
import hashlib
import json
import random
from pathlib import Path

import pytest
from PIL import Image

from photobooth.app import create_app
from photobooth.modes.prediction_card import HEIGHT, WIDTH
from photobooth.modes.predictions import PredictionsMode

DATABASE_PATH = (
    Path(__file__).resolve().parents[1]
    / "photobooth"
    / "modes"
    / "predictions_data.json"
)


def load_database():
    return json.loads(DATABASE_PATH.read_text(encoding="utf-8"))


def make_photo(tmp_path, name="original.jpg"):
    path = tmp_path / "data" / "photos" / "predictions" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (320, 180), (42, 24, 72)).save(path, quality=95)
    return path


def make_mode(tmp_path, seed=7, **kwargs):
    return PredictionsMode(
        storage_dir=tmp_path / "data",
        rng=random.Random(seed),
        **kwargs,
    )


def read_history(tmp_path):
    path = tmp_path / "data" / "photos" / "predictions" / "history.json"
    return json.loads(path.read_text(encoding="utf-8"))["recent"]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def make_app(tmp_path, countdown=0, result_timeout=20):
    app = create_app(
        {
            "countdown_seconds": countdown,
            "idle_timeout_seconds": 30,
            "result_timeout_seconds": result_timeout,
            "storage_dir": str(tmp_path / "data"),
            "camera": {"backend": "fake"},
            "modes": ["predictions"],
        }
    )
    app.config.update(TESTING=True)
    return app


def test_database_has_distinct_content_metadata_and_all_supplied_examples():
    database = load_database()
    predictions = database["predictions"]
    personalities = database["personalities"]
    texts = {entry["text"] for entry in predictions}

    assert len(predictions) >= 100
    assert len(texts) == len(predictions)
    assert len({entry["id"] for entry in predictions}) == len(predictions)
    assert len(personalities) >= 25
    assert len(set(personalities)) == len(personalities)
    assert {entry["category"] for entry in predictions} == {
        "love",
        "money",
        "travel",
        "life",
        "luck",
        "drama",
    }

    supplied_predictions = {
        "You will meet someone special while complaining about how difficult it is to meet someone special.",
        "Someone from your past will return. Change your Wi-Fi password.",
        "Your greatest romance will begin with a shared dislike of another person.",
        "You will discover a new source of income and immediately spend it on flights.",
        "Your bank account will experience character development.",
        "One questionable investment will become your entire personality.",
        "You will book a spontaneous trip that becomes your favourite memory.",
        "You will visit a country you currently couldn't locate on a map.",
        "You will spend more time planning holidays than working.",
        "You will finally start that hobby you bought all the equipment for.",
        "You will become surprisingly passionate about something incredibly boring.",
        "You will receive life-changing advice from someone who absolutely shouldn't be giving advice.",
        "You will make a financially irresponsible decision that somehow changes your life for the better.",
    }
    supplied_titles = {
        "The Chaotic Millionaire",
        "The Accidental Influencer",
        "The Romantic Disaster",
        "The Professional Overthinker",
        "The Unexpected CEO",
        "The International Heartbreaker",
        "The Financial Miracle",
        "The Airport Regular",
        "The Main Character",
        "The Responsible Adult (Allegedly)",
        "The Retired Party Animal",
        "The Walking Plot Twist",
    }
    assert supplied_predictions <= texts
    assert supplied_titles <= set(personalities)

    for entry in predictions:
        assert entry["score"] in PredictionsMode.SCORE_NAMES
        assert entry["band"] in database["score_bands"]
        expected_band = database["score_bands"][entry["band"]]
        assert entry["min_score"] == expected_band["min_score"]
        assert entry["max_score"] == expected_band["max_score"]
        assert 1 <= entry["min_score"] <= entry["max_score"] <= 100

    attributes = database["attributes"]
    for key in (
        "months",
        "lucky_colours",
        "biggest_threats",
        "unexpected_talents",
        "achievements",
        "mottos",
    ):
        assert attributes[key]
    assert "September" in attributes["months"]
    assert "Your online shopping cart" in attributes["biggest_threats"]


def test_intro_and_theatrical_sequence_use_the_supplied_copy():
    mode = PredictionsMode()
    instructions = mode.instructions()

    assert mode.capture_count == 1
    assert instructions["tagline"] == "What does 2027 hold for you?"
    assert instructions["prompt"] == "Look into the camera."
    assert instructions["details"] == "The universe has something to tell you."
    assert instructions["reveal_messages"] == [
        "Consulting the stars...",
        "Checking your questionable decisions...",
        "Calculating your financial destiny...",
        "Negotiating with the universe...",
        "Your future is ready.",
    ]
    assert 2 <= instructions["reveal_duration_seconds"] <= 3


def test_capture_generates_a_complete_correlated_fortune_and_preserves_photo(tmp_path):
    photo = make_photo(tmp_path)
    original_digest = digest(photo)
    mode = make_mode(tmp_path, seed=19)

    result = mode.on_capture(str(photo))
    database = load_database()
    entry = next(
        item for item in database["predictions"] if item["id"] == result["prediction_id"]
    )

    assert set(result["scores"]) == {"love", "money", "luck", "drama"}
    assert all(1 <= value <= 100 for value in result["scores"].values())
    relevant_score = result["scores"][entry["score"]]
    assert entry["min_score"] <= relevant_score <= entry["max_score"]
    assert result["prediction"] == entry["text"]
    assert result["prediction_category"] == entry["category"]
    assert result["personality_title"] in database["personalities"]

    assert set(result["attributes"]) == {
        "lucky_number",
        "lucky_month",
        "lucky_colour",
        "biggest_threat",
        "unexpected_talent",
        "achievement",
        "motto",
    }
    assert 1 <= result["attributes"]["lucky_number"] <= 99
    selected = result["selected_attributes"]
    assert len(selected) == 4
    assert [item["key"] for item in selected[:3]] == [
        "lucky_number",
        "lucky_month",
        "lucky_colour",
    ]
    assert selected[3]["key"] in {
        "biggest_threat",
        "unexpected_talent",
        "achievement",
        "motto",
    }
    assert len({item["key"] for item in selected}) == 4
    for item in selected:
        assert item["value"] == result["attributes"][item["key"]]
        assert item["label"]

    card = Path(result["card_path"])
    assert card.parent == tmp_path / "data" / "photos" / "predictions" / "cards"
    assert card.is_file()
    assert result["card_url"] == f"/api/predictions/cards/{card.name}"
    assert digest(photo) == original_digest
    with Image.open(card) as image:
        assert image.format == "JPEG"
        assert image.size == (WIDTH, HEIGHT)
        image.verify()
    assert not list(card.parent.glob(".*.tmp.jpg"))

    view = mode.result_view({**result, "photo_url": "/api/photos/predictions/original.jpg"})
    assert view["theme"] == "predictions"
    assert view["headline"] == "YOUR 2027 FORECAST"
    assert view["card_url"] == result["card_url"]
    assert view["photo_url"] == "/api/photos/predictions/original.jpg"
    assert view["reveal"]["messages"] == list(PredictionsMode.REVEAL_MESSAGES)
    assert "card_path" not in view
    assert "photo_path" not in view


def test_seeded_randomness_is_deterministic(tmp_path):
    first_root = tmp_path / "first"
    second_root = tmp_path / "second"
    first_photo = make_photo(first_root)
    second_photo = make_photo(second_root)
    first = make_mode(first_root, seed=1234).on_capture(str(first_photo))
    second = make_mode(second_root, seed=1234).on_capture(str(second_photo))

    keys = (
        "personality_title",
        "prediction_id",
        "scores",
        "attributes",
        "selected_attributes",
    )
    assert {key: first[key] for key in keys} == {
        key: second[key] for key in keys
    }


def test_cards_have_unique_names_and_no_temporary_files_remain(tmp_path):
    photo = make_photo(tmp_path)
    original_digest = digest(photo)
    mode = make_mode(tmp_path, seed=5)

    first = mode.on_capture(str(photo))
    second = mode.on_capture(str(photo))

    assert first["card_path"] != second["card_path"]
    assert first["prediction_id"] != second["prediction_id"]
    cards = list((tmp_path / "data" / "photos" / "predictions" / "cards").glob("*.jpg"))
    assert len(cards) == 2
    assert not list((tmp_path / "data" / "photos" / "predictions").rglob("*.tmp"))
    assert not list((tmp_path / "data" / "photos" / "predictions").rglob("*.tmp.jpg"))
    assert digest(photo) == original_digest


def test_recent_history_survives_restarts_and_prevents_consecutive_repeats(tmp_path):
    photo = make_photo(tmp_path)
    prediction_ids = []

    for seed in range(6):
        # A fresh mode instance simulates an application restart.
        result = make_mode(tmp_path, seed=100 + seed).on_capture(str(photo))
        prediction_ids.append(result["prediction_id"])

    assert len(set(prediction_ids)) == len(prediction_ids)
    assert read_history(tmp_path) == prediction_ids


def test_recent_history_is_bounded_and_written_atomically(tmp_path):
    photo = make_photo(tmp_path)
    mode = make_mode(tmp_path, seed=33, history_limit=3)
    prediction_ids = [mode.on_capture(str(photo))["prediction_id"] for _ in range(5)]

    assert read_history(tmp_path) == prediction_ids[-3:]
    history_path = tmp_path / "data" / "photos" / "predictions" / "history.json"
    assert not list(history_path.parent.glob("*.tmp"))
    assert not list(history_path.parent.glob(".*.tmp"))


def test_corrupt_history_is_ignored_and_replaced(tmp_path, caplog):
    photo = make_photo(tmp_path)
    history_path = tmp_path / "data" / "photos" / "predictions" / "history.json"
    history_path.parent.mkdir(parents=True, exist_ok=True)
    history_path.write_text("not json", encoding="utf-8")

    result = make_mode(tmp_path).on_capture(str(photo))

    assert read_history(tmp_path) == [result["prediction_id"]]
    assert "Ignoring unreadable Predictions history" in caplog.text


def test_tiny_exhausted_pool_and_unmatched_band_still_produce_a_reading(tmp_path):
    database = copy.deepcopy(load_database())
    database["predictions"] = [database["predictions"][0]]
    database["personalities"] = ["The Only Title"]
    database_path = tmp_path / "tiny.json"
    database_path.write_text(json.dumps(database), encoding="utf-8")

    class HighScores(random.Random):
        def randint(self, minimum, maximum):
            if (minimum, maximum) == (1, 100):
                return 100
            return super().randint(minimum, maximum)

    mode = PredictionsMode(
        storage_dir=tmp_path / "data",
        database_path=database_path,
        rng=HighScores(8),
        history_limit=1,
    )
    photo = make_photo(tmp_path)
    first = mode.on_capture(str(photo))
    second = mode.on_capture(str(photo))

    # The only entry is a low band, so a score of 100 forces the graceful
    # fallback. The second draw must also succeed when that entry is recent.
    assert first["prediction_id"] == database["predictions"][0]["id"]
    assert second["prediction_id"] == first["prediction_id"]
    assert first["scores"]["love"] == 100
    assert read_history(tmp_path) == [first["prediction_id"]]


def test_card_failure_preserves_original_and_does_not_consume_history(
    tmp_path, monkeypatch
):
    photo = make_photo(tmp_path)
    original_digest = digest(photo)
    mode = make_mode(tmp_path)
    cards_dir = tmp_path / "data" / "photos" / "predictions" / "cards"
    original_save = Image.Image.save

    def fail_card_save(image, destination, *args, **kwargs):
        if Path(destination).parent == cards_dir:
            raise RuntimeError("simulated card failure")
        return original_save(image, destination, *args, **kwargs)

    monkeypatch.setattr(Image.Image, "save", fail_card_save)
    with pytest.raises(RuntimeError, match="simulated card failure"):
        mode.on_capture(str(photo))

    assert digest(photo) == original_digest
    assert not list(cards_dir.glob("*"))
    assert not (tmp_path / "data" / "photos" / "predictions" / "history.json").exists()


def test_history_write_failure_does_not_discard_a_finished_card(
    tmp_path, monkeypatch, caplog
):
    photo = make_photo(tmp_path)
    mode = make_mode(tmp_path)

    def fail_history(*args):
        raise OSError("simulated history failure")

    monkeypatch.setattr(mode, "_write_recent", fail_history)
    result = mode.on_capture(str(photo))

    assert Path(result["card_path"]).is_file()
    assert "Could not save Predictions history" in caplog.text


def test_full_fake_camera_flow_saves_serves_and_records_card_exactly_once(tmp_path):
    app = make_app(tmp_path)
    client = app.test_client()
    storage = app.extensions["booth_storage"]

    assert client.get("/api/state").get_json()["camera_backend"] == "FakeCamera"
    assert client.post("/api/start").status_code == 200
    assert client.post("/api/modes/predictions/select").status_code == 200
    intro = client.get("/api/state").get_json()
    assert intro["state"] == "intro"
    assert intro["instructions"]["tagline"] == "What does 2027 hold for you?"
    assert client.post("/api/modes/predictions/begin").status_code == 200

    state = client.get("/api/state").get_json()
    assert state["state"] == "result"
    assert state["completed_captures"] == 1
    assert state["capture_count"] == 1
    result = state["result"]
    assert result["theme"] == "predictions"
    assert result["card_url"].startswith("/api/predictions/cards/")
    assert result["photo_url"].startswith("/api/photos/predictions/")
    assert "card_path" not in result
    assert "photo_path" not in result

    photo_reference = result["photo_url"].removeprefix("/api/photos/")
    photo = storage.photos_dir / photo_reference
    card = storage.photos_dir / "predictions" / "cards" / result["card_url"].rsplit("/", 1)[-1]
    assert photo.parent == storage.photos_dir / "predictions"
    assert card.parent == storage.photos_dir / "predictions" / "cards"
    placeholder = Path(app.static_folder) / "img" / "placeholder.jpg"
    assert photo.read_bytes() == placeholder.read_bytes()
    assert card.read_bytes() != photo.read_bytes()
    assert client.get(result["photo_url"]).status_code == 200
    card_response = client.get(result["card_url"])
    assert card_response.status_code == 200
    assert card_response.mimetype == "image/jpeg"
    assert card_response.data.startswith(b"\xff\xd8")

    # Polling the result must not capture, render, or record a second fortune.
    assert client.get("/api/state").get_json()["result"] == result
    assert len(list(photo.parent.glob("*.jpg"))) == 1
    assert len(list(card.parent.glob("*.jpg"))) == 1
    records = [
        json.loads(line)
        for line in (storage.root / "sessions.jsonl").read_text().splitlines()
    ]
    assert len(records) == 1
    assert records[0]["mode"] == "predictions"
    assert records[0]["photo"] == f"predictions/{photo.name}"
    assert records[0]["result"]["card_url"] == result["card_url"]
    assert records[0]["result"]["prediction_id"] == result["prediction_id"]
    assert read_history(tmp_path) == [result["prediction_id"]]

    for unsafe_url in (
        "/api/predictions/cards/..%2F..%2Fsessions.jsonl",
        "/api/predictions/cards/..%2Fhistory.json",
        "/api/predictions/cards/not-a-card.png",
    ):
        response = client.get(unsafe_url)
        assert response.status_code in (400, 403, 404)
        assert b"Liberty City Photo Booth" not in response.data


def test_existing_countdown_and_result_timeout_control_predictions(tmp_path):
    class FakeClock:
        now = 0.0

        def __call__(self):
            return self.now

        def advance(self, seconds):
            self.now += seconds

    app = make_app(tmp_path, countdown=3, result_timeout=20)
    client = app.test_client()
    booth = app.extensions["booth"]
    clock = FakeClock()
    booth.clock = clock
    booth.reset()
    storage = app.extensions["booth_storage"]

    client.post("/api/start")
    client.post("/api/modes/predictions/select")
    client.post("/api/modes/predictions/begin")
    clock.advance(2.9)
    state = client.get("/api/state").get_json()
    assert state["state"] == "countdown"
    assert state["completed_captures"] == 0
    assert state["countdown_remaining"] == 0.1

    clock.advance(0.2)
    state = client.get("/api/state").get_json()
    assert state["state"] == "result"
    assert state["completed_captures"] == 1
    result = state["result"]
    assert len(list((storage.photos_dir / "predictions").glob("*.jpg"))) == 1
    assert len(list((storage.photos_dir / "predictions" / "cards").glob("*.jpg"))) == 1

    clock.advance(19.9)
    assert client.get("/api/state").get_json()["result"] == result
    clock.advance(0.2)
    reset = client.get("/api/state").get_json()
    assert reset["state"] == "attract"
    assert reset["mode"] is None
    assert reset["result"] is None
    # Automatic reset never deletes the guest's original or finished card.
    assert len(list((storage.photos_dir / "predictions").glob("*.jpg"))) == 1
    assert len(list((storage.photos_dir / "predictions" / "cards").glob("*.jpg"))) == 1


def test_index_and_static_prediction_assets_are_served(tmp_path):
    app = make_app(tmp_path)
    client = app.test_client()

    index = client.get("/")
    assert index.status_code == 200
    assert b"predictions.css" in index.data
    assert b"predictions.js" in index.data
    css = client.get("/static/predictions.css")
    script = client.get("/static/predictions.js")
    assert css.status_code == 200
    assert b"body.theme-predictions" in css.data
    assert script.status_code == 200
    assert b"Consulting the stars..." in script.data


def test_card_route_is_not_enabled_for_other_modes(tmp_path):
    app = create_app(
        {
            "storage_dir": str(tmp_path / "data"),
            "camera": {"backend": "fake"},
            "modes": ["gta"],
        }
    )
    app.config.update(TESTING=True)
    assert app.test_client().get("/api/predictions/cards/card.jpg").status_code == 404
