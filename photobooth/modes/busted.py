"""Busted! mode: one mugshot and an offline, randomized criminal record."""

from __future__ import annotations

import random
import uuid
from pathlib import Path

from .base import Mode
from .busted_content import (
    CRIMES,
    MAX_BAIL,
    MIN_BAIL,
    POSES,
    SENTENCES,
)
from .busted_render import save_criminal_record


class BustedMode(Mode):
    id = "busted"
    name = "Busted!"
    capture_count = 1
    show_instructions_during_countdown = True

    def __init__(
        self,
        storage_root: str | Path | None = None,
        records_dir: str | Path | None = None,
        rng=None,
        case_number_factory=None,
    ):
        # The app supplies storage_root.  The per-photo fallback also makes the
        # mode useful on its own in tests and other camera integrations.
        self.storage_root = (
            Path(storage_root).expanduser().resolve() if storage_root is not None else None
        )
        self.records_dir = (
            Path(records_dir).expanduser().resolve()
            if records_dir is not None
            else (
                self.storage_root / "busted" / "records"
                if self.storage_root is not None
                else None
            )
        )
        # Injecting a random.Random instance makes tests repeatable while the
        # default remains the module-level RNG used by the other modes.
        self.rng = rng if rng is not None else random
        self._case_number_factory = case_number_factory or self._default_case_number
        self._issued_case_numbers: set[str] = set()
        self._pose: str | None = None
        self._last_pose: str | None = None

    @staticmethod
    def _default_case_number() -> str:
        # UUID-derived case IDs remain unique across booth restarts, unlike a
        # counter stored only in memory.  The year matches the NYE 2027 theme.
        return f"2027-{uuid.uuid4().hex[:10].upper()}"

    def start_session(self) -> str:
        """Draw one pose for a guest, avoiding an immediate repeat when possible."""
        choices = [pose for pose in POSES if pose != self._last_pose] or list(POSES)
        self._pose = self.rng.choice(choices)
        self._last_pose = self._pose
        return self._pose

    def end_session(self) -> None:
        """Clear the active pose on manual or automatic reset.

        _last_pose is intentionally retained so the next guest gets a fresh
        instruction rather than the same pose on every reset.
        """
        self._pose = None

    def _current_pose(self) -> str:
        # Direct users of Mode (outside BoothStateMachine) still get a stable
        # lazy session, while the state machine calls start_session on select.
        if self._pose is None:
            self.start_session()
        return self._pose

    def instructions(self) -> dict:
        pose = self._current_pose()
        return {
            "tagline": "You have the right to remain ridiculous.",
            "details": (
                "The Liberty City Police Department needs one mugshot. "
                "Hold your assigned pose through the countdown."
            ),
            "pose": pose,
            # `instruction` is a convenient alias for API consumers; both are
            # the same immutable value for the whole guest session.
            "instruction": pose,
        }

    def _new_case_number(self) -> str:
        # Normal operation uses a UUID.  A suffix also keeps a custom/deterministic
        # factory from causing duplicate IDs or an endless retry loop.
        base = str(self._case_number_factory())
        if not base:
            raise ValueError("case number factory returned an empty value")
        candidate = base
        suffix = 2
        while candidate in self._issued_case_numbers:
            candidate = f"{base}-{suffix}"
            suffix += 1
        self._issued_case_numbers.add(candidate)
        return candidate

    def generate_record(self, photo_path: str | Path | None = None) -> dict:
        """Draw valid record content without touching the filesystem."""
        crime = self.rng.choice(CRIMES)
        level = int(crime["wanted_level"])
        sentence = self.rng.choice(SENTENCES)
        bail = int(self.rng.randint(MIN_BAIL, MAX_BAIL))
        result = {
            "case_number": self._new_case_number(),
            "crime": crime["crime"],
            "charges": crime["crime"],
            "wanted_level": level,
            "wanted_stars": "★" * level + "☆" * (5 - level),
            "bail": bail,
            "bail_amount": bail,
            "bail_formatted": f"€{bail:,}",
            "sentence": sentence,
            "pose": self._current_pose(),
        }
        if photo_path is not None:
            result["photo_path"] = str(photo_path)
        return result

    def _records_dir_for(self, photo_path: str | Path) -> Path:
        if self.records_dir is not None:
            return self.records_dir
        photo = Path(photo_path).expanduser().resolve()
        if photo.parent.name == self.id and photo.parent.parent.name == "photos":
            return photo.parent.parent.parent / "busted" / "records"
        return photo.parent / "busted" / "records"

    def on_capture(self, photo_path: str, context: dict | None = None) -> dict:
        result = self.generate_record(photo_path)
        record_path = save_criminal_record(
            photo_path,
            result,
            self._records_dir_for(photo_path),
        )
        result["record_path"] = str(record_path)
        photo = Path(photo_path).expanduser().resolve()
        root = self.storage_root
        if (
            root is None
            and photo.parent.name == self.id
            and photo.parent.parent.name == "photos"
        ):
            root = photo.parent.parent.parent
        try:
            result["record"] = (
                record_path.relative_to(root).as_posix()
                if root is not None
                else record_path.name
            )
        except ValueError:
            # Custom standalone record directories need not be below the photo
            # root; the Flask app will only expose paths inside its own root.
            result["record"] = record_path.name
        return result

    def result_view(self, result: dict) -> dict:
        view = {
            "theme": self.id,
            "headline": "Criminal record",
            "case_number": result["case_number"],
            "crime": result["crime"],
            "charges": result.get("charges", result["crime"]),
            "wanted_level": result["wanted_level"],
            "wanted_stars": result["wanted_stars"],
            "bail": result["bail"],
            "bail_amount": result.get("bail_amount", result["bail"]),
            "bail_formatted": result["bail_formatted"],
            "sentence": result["sentence"],
            "pose": result["pose"],
        }
        for key in ("record", "record_url"):
            if result.get(key):
                view[key] = result[key]
        return view


# Re-exporting the content here keeps the assigned module convenient to use.
__all__ = ["BustedMode", "CRIMES", "POSES", "SENTENCES"]
