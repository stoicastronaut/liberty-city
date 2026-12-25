import pytest

from photobooth.config import load_config, with_defaults
from photobooth.modes import load_modes
from photobooth.modes.gta import CHARACTERS, GTAMode


def test_registry_loads_builtin_modes():
    modes = load_modes(["gta"])
    assert isinstance(modes["gta"], GTAMode)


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


def test_gta_instructions():
    instructions = GTAMode().instructions()
    assert instructions["tagline"]
    assert instructions["details"]


def test_config_defaults():
    cfg = with_defaults({})
    assert cfg["camera"]["backend"] == "auto"
    assert cfg["modes"] == ["gta"]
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
