import copy
from pathlib import Path

import yaml

DEFAULT_CONFIG = {
    "host": "127.0.0.1",
    "port": 8080,
    "countdown_seconds": 3,
    "idle_timeout_seconds": 30,
    "result_timeout_seconds": 20,
    "storage_dir": "data",
    "share": {
        "enabled": False,
        "base_url": None,
        "remote_share_only": True,
    },
    "mdns": {
        "enabled": False,
        "name": "Liberty City Photo Booth",
        "server": None,
        "address": None,
    },
    "camera": {
        "backend": "auto",
        "index": 0,
        "preview_size": [640, 480],
        "capture_size": [1920, 1080],
    },
    "modes": [
        "gta",
        "photoboot-classic",
        "frames",
        "busted",
        "gif-booth",
        "predictions",
    ],
}


def with_defaults(config: dict | None) -> dict:
    merged = copy.deepcopy(DEFAULT_CONFIG)
    for key, value in (config or {}).items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key].update(value)
        else:
            merged[key] = value
    return merged


def load_config(path: str | Path) -> dict:
    path = Path(path)
    raw = yaml.safe_load(path.read_text()) if path.exists() else {}
    return with_defaults(raw)
