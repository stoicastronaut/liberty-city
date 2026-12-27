from pathlib import Path

import pytest

from photobooth.config import load_config, with_defaults
from photobooth.modes import load_modes
from photobooth.modes.busted import BustedMode
from photobooth.modes.frames import FramesMode
from photobooth.modes.gif_booth import GifBoothMode
from photobooth.modes.gta import CHARACTERS, GTAMode
from photobooth.modes.photoboot_classic import PhotobootClassicMode
from photobooth.modes.predictions import PredictionsMode


def test_registry_loads_builtin_modes():
    modes = load_modes(
        ["gta", "photoboot-classic", "frames", "busted", "gif-booth", "predictions"]
    )
    assert isinstance(modes["gta"], GTAMode)
    assert isinstance(modes["photoboot-classic"], PhotobootClassicMode)
    assert isinstance(modes["frames"], FramesMode)
    assert isinstance(modes["busted"], BustedMode)
    assert isinstance(modes["gif-booth"], GifBoothMode)
    assert isinstance(modes["predictions"], PredictionsMode)


def test_registry_rejects_unknown_mode():
    with pytest.raises(ValueError):
        load_modes(["nope"])


def test_gta_capture_returns_known_character(tmp_path):
    mode = GTAMode()
    result = mode.on_capture(str(tmp_path / "p.jpg"))
    assert result["character"] in CHARACTERS
    view = mode.result_view(result)
    assert view["theme"] == "gta"
    assert view["headline"]
    assert view["character"]["name"]
    assert view["character"]["quote"]


def test_gta_picks_vary_across_draws():
    mode = GTAMode()
    seen = {mode.on_capture("p")["character"]["id"] for _ in range(200)}
    assert len(seen) > 1


def test_gta_bundled_models_on_single_pair_and_empty_images(caplog):
    pytest.importorskip("cv2")
    images = Path(__file__).resolve().parents[1] / "photobooth/ui/static/img"
    matcher = GTAMode().matcher
    assert matcher.match(str(images / "gta-vi/bae-luxe.jpg")) == "women"
    assert "GTA estimate" not in caplog.text
    caplog.set_level("DEBUG", logger="photobooth")
    assert matcher.match(str(images / "gta-vi/jason-duval.jpg")) == "men"
    assert "faces=1" in caplog.text
    assert "GTA estimate female=" in caplog.text
    assert " male=" in caplog.text
    assert "threshold=75%" in caplog.text
    assert matcher.match(str(images / "gta-vi/jason-and-lucia.jpg")) is None
    assert "reason=multiple_faces" in caplog.text
    assert matcher.match(str(images / "placeholder.jpg")) is None
    assert "reason=no_face" in caplog.text


def test_gta_debug_distinguishes_uncertain_estimate_from_random_draw(caplog, monkeypatch):
    pytest.importorskip("cv2")
    import numpy as np

    mode = GTAMode()
    photo = Path(__file__).resolve().parents[1] / "photobooth/ui/static/img/gta-vi/jason-duval.jpg"

    class UncertainClassifier:
        def setInput(self, blob):
            pass

        def forward(self):
            return np.array([[0, np.log(1.5)]])

    monkeypatch.setattr(mode.matcher, "classifier", UncertainClassifier())
    monkeypatch.setattr("photobooth.modes.gta.random.choice", lambda pool: pool[0])
    caplog.set_level("DEBUG", logger="photobooth")
    result = mode.on_capture(str(photo))
    assert "female=40.00% male=60.00%" in caplog.text
    assert "reason=low_confidence" in caplog.text
    assert f"pool=all character={result['character']['name']}" in caplog.text


def test_gta_instructions():
    instructions = GTAMode().instructions()
    assert instructions["tagline"]
    assert instructions["details"]


def test_classic_mode_takes_three_photos_and_builds_a_collage(tmp_path):
    mode = PhotobootClassicMode()
    assert mode.capture_count == 3
    assert "Three seconds" in mode.instructions()["tagline"]
    assert mode.on_capture(str(tmp_path / "one.jpg"))["photo_path"].endswith("one.jpg")

    captures = [
        {"photo_url": f"/api/photos/photoboot-classic/{index}.jpg"}
        for index in range(1, 4)
    ]
    view = mode.result_view({"captures": captures})
    assert view["theme"] == "photoboot-classic"
    assert view["headline"] == "Your photo collage"
    assert view["photo_urls"] == [capture["photo_url"] for capture in captures]


def test_config_defaults():
    cfg = with_defaults({})
    assert cfg["camera"]["backend"] == "auto"
    assert cfg["modes"] == [
        "gta",
        "photoboot-classic",
        "frames",
        "busted",
        "gif-booth",
        "predictions",
    ]
    assert cfg["port"] == 8080


def test_config_file_overrides_defaults(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("countdown_seconds: 5\ncamera:\n  backend: fake\nmodes:\n  - gta\n")
    cfg = load_config(path)
    assert cfg["countdown_seconds"] == 5
    assert cfg["camera"]["backend"] == "fake"
    assert cfg["camera"]["preview_size"] == [640, 480]
    assert cfg["modes"] == ["gta"]
    assert cfg["idle_timeout_seconds"] == 30
