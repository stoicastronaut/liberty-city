import json
import logging
import os
import random
import threading
import uuid
from pathlib import Path
from urllib.parse import quote

from .base import Mode
from .prediction_card import save_fortune_card

log = logging.getLogger(__name__)


class PredictionsMode(Mode):
    """Offline, locally generated 2027 fortune-telling experience."""

    id = "predictions"
    name = "2027 Predictions"
    capture_count = 1

    REVEAL_MESSAGES = (
        "Consulting the stars...",
        "Checking your questionable decisions...",
        "Calculating your financial destiny...",
        "Negotiating with the universe...",
        "Your future is ready.",
    )
    REVEAL_DURATION_SECONDS = 2.5
    SCORE_NAMES = ("love", "money", "luck", "drama")
    ATTRIBUTE_LABELS = {
        "lucky_number": "Lucky number",
        "lucky_month": "Lucky month",
        "lucky_colour": "Lucky colour",
        "biggest_threat": "Biggest threat",
        "unexpected_talent": "Unexpected talent",
        "achievement": "Most likely achievement",
        "motto": "Personal motto for 2027",
    }

    def __init__(
        self,
        storage_dir=None,
        *,
        database_path=None,
        rng=None,
        history_limit=20,
    ):
        self.storage_dir = (
            Path(storage_dir).expanduser().resolve()
            if storage_dir is not None
            else None
        )
        self.database_path = Path(
            database_path or Path(__file__).with_name("predictions_data.json")
        )
        self.database = json.loads(self.database_path.read_text(encoding="utf-8"))
        self.predictions = self.database.get("predictions", [])
        self.personalities = self.database.get("personalities", [])
        if not self.predictions:
            raise ValueError("Predictions database must contain at least one prediction")
        if not all(
            isinstance(entry, dict) and entry.get("text") for entry in self.predictions
        ):
            raise ValueError("Every prediction must be an object with text")

        self.rng = rng if rng is not None else random.Random()
        self.history_limit = max(1, int(history_limit))
        self._lock = threading.RLock()

    def bind_storage(self, storage) -> None:
        """Receive the app's storage without changing other mode constructors."""
        self.storage_dir = Path(storage.root).expanduser().resolve()

    def _storage_root(self, photo_path=None) -> Path:
        if self.storage_dir is not None:
            return self.storage_dir
        if photo_path is not None:
            photo = Path(photo_path).expanduser().resolve()
            if photo.parent.name == self.id and photo.parent.parent.name == "photos":
                return photo.parent.parent.parent
            # Direct users and tests never implicitly write to the real data dir.
            return photo.parent
        return Path.cwd() / "data"

    def _mode_dir(self, root: Path) -> Path:
        return root / "photos" / self.id

    @property
    def cards_dir(self) -> Path:
        return self._mode_dir(self._storage_root()) / "cards"

    @property
    def history_path(self) -> Path:
        return self._mode_dir(self._storage_root()) / "history.json"

    def instructions(self) -> dict:
        return {
            "tagline": "What does 2027 hold for you?",
            "prompt": "Look into the camera.",
            "details": "The universe has something to tell you.",
            "reveal_messages": list(self.REVEAL_MESSAGES),
            "reveal_duration_seconds": self.REVEAL_DURATION_SECONDS,
        }

    def _read_recent(self, path: Path) -> list[str]:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                raw = raw.get("recent", [])
            if not isinstance(raw, list):
                raise ValueError("recent history must be a list")
            return [
                item for item in raw if isinstance(item, str) and item
            ][-self.history_limit :]
        except FileNotFoundError:
            return []
        except (OSError, ValueError, TypeError) as exc:
            log.warning("Ignoring unreadable Predictions history %s: %s", path, exc)
            return []

    def _write_recent(self, path: Path, recent: list[str]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        bounded = recent[-self.history_limit :]
        temporary = path.with_name(f".{path.stem}-{uuid.uuid4().hex}.tmp")
        try:
            with temporary.open("w", encoding="utf-8") as handle:
                json.dump({"version": 1, "recent": bounded}, handle, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)

    @staticmethod
    def _available(entries, recent: set[str]) -> list[dict]:
        return [
            entry
            for entry in entries
            if str(entry.get("id") or entry["text"]) not in recent
        ]

    def _draw_prediction(self, scores: dict, recent: list[str]) -> dict:
        categories = list(
            dict.fromkeys(str(entry.get("category", "life")) for entry in self.predictions)
        )
        category = self.rng.choice(categories)
        pool = [
            entry
            for entry in self.predictions
            if str(entry.get("category", "life")) == category
        ]
        recent_set = set(recent)

        # Bands deliberately overlap: scores influence the draw without making
        # the reading feel mechanically determined.
        correlated = []
        for entry in pool:
            score_name = str(entry.get("score", "luck"))
            score = scores.get(score_name, scores["luck"])
            minimum = int(entry.get("min_score", 1))
            maximum = int(entry.get("max_score", 100))
            if minimum <= score <= maximum:
                correlated.append(entry)

        candidates = self._available(correlated, recent_set)
        if not candidates:
            # Relax the band before repeating a recent reading.
            candidates = self._available(pool, recent_set)
        if not candidates:
            # A tiny or fully exhausted pool must still produce a reading.
            candidates = correlated or pool
        return self.rng.choice(candidates)

    def _choice(self, options, fallback: str) -> str:
        return self.rng.choice(options) if options else fallback

    def _draw_fortune(self, recent: list[str]) -> dict:
        scores = {name: self.rng.randint(1, 100) for name in self.SCORE_NAMES}
        prediction = self._draw_prediction(scores, recent)
        content = self.database.get("attributes", {})
        attributes = {
            "lucky_number": self.rng.randint(1, 99),
            "lucky_month": self._choice(content.get("months"), "January"),
            "lucky_colour": self._choice(content.get("lucky_colours"), "Gold"),
            "biggest_threat": self._choice(
                content.get("biggest_threats"), "Your online shopping cart"
            ),
            "unexpected_talent": self._choice(
                content.get("unexpected_talents"), "Finding lost things"
            ),
            "achievement": self._choice(
                content.get("achievements"), "Finally finishing something"
            ),
            "motto": self._choice(content.get("mottos"), "Trust the plot twist."),
        }

        # Always show the three lucky attributes and curate one of the four
        # longer attributes, keeping both the card and touchscreen uncluttered.
        optional = ["biggest_threat", "unexpected_talent", "achievement", "motto"]
        selected_keys = ["lucky_number", "lucky_month", "lucky_colour"]
        selected_keys.append(self.rng.choice(optional))
        selected_attributes = [
            {
                "key": key,
                "label": self.ATTRIBUTE_LABELS[key],
                "value": attributes[key],
            }
            for key in selected_keys
        ]

        prediction_id = str(prediction.get("id") or prediction["text"])
        return {
            "personality_title": self._choice(
                self.personalities, "The Walking Plot Twist"
            ),
            "prediction": prediction["text"],
            "prediction_id": prediction_id,
            "prediction_category": str(prediction.get("category", "life")),
            "prediction_score": str(prediction.get("score", "luck")),
            "prediction_band": str(prediction.get("band", "any")),
            "scores": scores,
            "attributes": attributes,
            "selected_attributes": selected_attributes,
        }

    def on_capture(self, photo_path: str, context: dict | None = None) -> dict:
        root = self._storage_root(photo_path)
        mode_dir = self._mode_dir(root)
        cards_dir = mode_dir / "cards"
        history_path = mode_dir / "history.json"

        with self._lock:
            recent = self._read_recent(history_path)
            fortune = self._draw_fortune(recent)
            card_path = save_fortune_card(photo_path, fortune, cards_dir)
            try:
                self._write_recent(
                    history_path, recent + [fortune["prediction_id"]]
                )
            except OSError as exc:
                # History is an anti-repeat aid; a storage problem must not
                # discard an otherwise successfully generated fortune card.
                log.warning("Could not save Predictions history %s: %s", history_path, exc)

        fortune.update(
            {
                "photo_path": str(photo_path),
                "card_path": str(card_path),
                "card_url": (
                    f"/api/predictions/cards/{quote(card_path.name)}"
                ),
            }
        )
        log.debug(
            "Predictions photo=%s prediction=%s card=%s",
            Path(photo_path).name,
            fortune["prediction_id"],
            card_path.name,
        )
        return fortune

    def result_view(self, result: dict) -> dict:
        view = {
            key: result[key]
            for key in (
                "personality_title",
                "prediction",
                "prediction_id",
                "prediction_category",
                "prediction_score",
                "prediction_band",
                "scores",
                "attributes",
                "selected_attributes",
                "card_url",
            )
            if key in result
        }
        view.update(
            {
                "theme": self.id,
                "headline": "YOUR 2027 FORECAST",
                "reveal": {
                    "messages": list(self.REVEAL_MESSAGES),
                    "duration_seconds": self.REVEAL_DURATION_SECONDS,
                },
            }
        )
        if result.get("photo_url"):
            view["photo_url"] = result["photo_url"]
        return view
