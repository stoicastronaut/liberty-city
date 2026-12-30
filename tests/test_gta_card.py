import json
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageDraw, ImageOps, ImageStat

from photobooth.app import create_app
from photobooth.modes.gta import CHARACTERS
from photobooth.modes.gta_card import (
    CARD_SIZE,
    CARD_Y,
    CHARACTER_CARD_X,
    USER_CARD_X,
    _fit_font,
    render_match_card,
    save_match_card,
)
from photobooth.storage import Storage

ROOT = Path(__file__).resolve().parents[1]
STATIC_ROOT = ROOT / "photobooth" / "ui" / "static"
PLACEHOLDER = STATIC_ROOT / "img" / "placeholder.jpg"


def character(slug):
    return next(item for item in CHARACTERS if item["id"] == slug)


def artwork(slug):
    return STATIC_ROOT / "img" / "gta-vi" / f"{slug}.jpg"


def test_all_cast_artwork_is_available():
    missing = [item["id"] for item in CHARACTERS if not artwork(item["id"]).is_file()]
    assert missing == []


@pytest.mark.parametrize("slug", ["lucia-caminos", "dre-quan-priest", "kat-rosselli"])
def test_rendered_card_contains_both_foreground_images(tmp_path, slug):
    selected = character(slug)
    card = render_match_card(PLACEHOLDER, artwork(slug), selected)
    assert card.size == (1920, 1080)
    output = tmp_path / f"{slug}.jpg"
    card.save(output, format="JPEG", quality=95)
    card.close()

    with Image.open(output) as result, Image.open(PLACEHOLDER) as user, Image.open(
        artwork(slug)
    ) as character_image:
        result = result.convert("RGB")
        user_fit = ImageOps.fit(
            user.convert("RGB"), CARD_SIZE, method=Image.Resampling.LANCZOS
        )
        character_fit = ImageOps.fit(
            character_image.convert("RGB"),
            CARD_SIZE,
            method=Image.Resampling.LANCZOS,
        )
        comparisons = (
            (
                result.crop(
                    (
                        USER_CARD_X + 32,
                        CARD_Y + 60,
                        USER_CARD_X + 736,
                        CARD_Y + 420,
                    )
                ),
                user_fit.crop((32, 60, 736, 420)),
            ),
            (
                result.crop(
                    (
                        CHARACTER_CARD_X + 64,
                        CARD_Y + 60,
                        CHARACTER_CARD_X + 768,
                        CARD_Y + 420,
                    )
                ),
                character_fit.crop((64, 60, 768, 420)),
            ),
        )
        for actual, expected in comparisons:
            difference = ImageStat.Stat(ImageChops.difference(actual, expected)).mean
            assert sum(difference) / 3 < 12


def test_long_character_name_fits_the_card():
    font = _fit_font("DRE'QUAN PRIEST", 1760, start=76, minimum=44)
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    assert draw.textlength("DRE'QUAN PRIEST", font=font) <= 1760


def test_save_match_card_is_atomic_and_preserves_the_original(tmp_path):
    storage = Storage(tmp_path / "data")
    original = PLACEHOLDER.read_bytes()

    destination = save_match_card(
        PLACEHOLDER, character("lucia-caminos"), storage, STATIC_ROOT
    )

    assert destination.parent == storage.mode_dir("gta", "matches")
    assert destination.is_file()
    assert PLACEHOLDER.read_bytes() == original
    assert list(destination.parent.glob("*.tmp.jpg")) == []
    with Image.open(destination) as card:
        assert card.size == (1920, 1080)
        assert card.format == "JPEG"


def make_app(tmp_path, monkeypatch, slug="lucia-caminos", sharing=True):
    monkeypatch.setattr(
        "photobooth.modes.gta.random.choice", lambda pool: character(slug)
    )
    app = create_app(
        {
            "countdown_seconds": 0,
            "storage_dir": str(tmp_path / "data"),
            "camera": {"backend": "fake"},
            "modes": ["gta"],
            "share": {
                "enabled": sharing,
                "base_url": "http://booth.test:8080",
                "remote_share_only": True,
            },
        }
    )
    app.testing = True
    return app


def capture(client):
    client.post("/api/start")
    client.post("/api/modes/gta/select")
    assert client.post("/api/modes/gta/begin").status_code == 200
    state = client.get("/api/state").get_json()
    assert state["state"] == "result"
    return state


def test_gta_capture_serves_and_shares_the_composite(tmp_path, monkeypatch):
    app = make_app(tmp_path, monkeypatch)
    client = app.test_client()
    state = capture(client)
    result = state["result"]
    storage = app.extensions["booth_storage"]

    match_url = result["match_url"]
    assert match_url.startswith("/api/gta/matches/")
    match_path = storage.mode_dir("gta", "matches") / match_url.rsplit("/", 1)[-1]
    original_path = storage.photos_dir / result["photo_url"].removeprefix(
        "/api/photos/"
    )
    assert match_path.is_file()
    assert original_path.is_file()
    assert match_path.read_bytes() != original_path.read_bytes()
    with Image.open(match_path) as card:
        assert card.size == (1920, 1080)

    assert client.get(match_url).status_code == 200
    assert client.get(match_url).mimetype == "image/jpeg"
    assert client.get("/api/gta/matches/..%2F..%2Fconfig.yaml").status_code == 404

    metadata = json.loads((storage.root / "sessions.jsonl").read_text())
    assert metadata["record_type"] == "gta_match"
    assert metadata["match"] == f"photos/gta/matches/{match_path.name}"
    assert metadata["result"]["match_url"] == match_url

    token = state["share"]["url"].rsplit("/", 1)[-1]
    share_record = json.loads(
        (storage.root / "shares" / f"{token}.json").read_text()
    )
    assert share_record["media"] == metadata["match"]
    shared = client.get(f"/share/{token}/media")
    assert shared.status_code == 200
    assert shared.data == match_path.read_bytes()
    assert shared.data != original_path.read_bytes()


def test_artwork_failure_falls_back_to_the_original_capture(
    tmp_path, monkeypatch, caplog
):
    def fail(*args):
        raise RuntimeError("artwork unavailable")

    monkeypatch.setattr("photobooth.app.save_match_card", fail)
    app = make_app(tmp_path, monkeypatch, sharing=False)
    client = app.test_client()
    state = capture(client)

    assert "match_url" not in state["result"]
    assert client.get(state["result"]["photo_url"]).status_code == 200
    assert "Could not create GTA match card" in caplog.text
    assert not app.extensions["booth_storage"].mode_dir("gta", "matches").exists()
