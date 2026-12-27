import logging
import random
from pathlib import Path

from .base import Mode
from .face_match import FaceMatcher

log = logging.getLogger(__name__)


def _character(slug: str, name: str, quote: str) -> dict:
    return {
        "id": slug,
        "name": name,
        "game": "GTA VI",
        "quote": quote,
        "image_url": f"/static/img/gta-vi/{slug}.jpg",
    }


# Individual portraits from https://www.rockstargames.com/VI/media
CAST = {
    "women": [
        _character("lucia-caminos", "Lucia Caminos", "You came for the party. You left with the keys."),
        _character("bae-luxe", "Bae-Luxe", "You turned a voice note into the song of the summer."),
        _character("roxy", "Roxy", "You made the afterparty more famous than the party."),
    ],
    "men": [
        _character("jason-duval", "Jason Duval", "You know a shortcut. It involves a speedboat."),
        _character("cal-hampton", "Cal Hampton", "You know who started the rumor. It was you."),
        _character("boobie-ike", "Boobie Ike", "You walked past the line and bought the club."),
        _character("raul-bautista", "Raul Bautista", "You planned the perfect heist and forgot the snacks."),
    ],
}
CHARACTERS = CAST["women"] + CAST["men"]


class GTAMode(Mode):
    id = "gta"
    name = "Which GTA character are you?"

    def __init__(self):
        self.matcher = FaceMatcher()

    def instructions(self) -> dict:
        return {
            "tagline": "Strike a pose.",
            "details": (
                "Pose solo. The booth guesses your gender from the photo, "
                "then picks a character at random."
            ),
        }

    def on_capture(self, photo_path: str, context: dict | None = None) -> dict:
        cast = self.matcher.match(photo_path)
        character = random.choice(CAST.get(cast, CHARACTERS))
        log.debug(
            "GTA draw photo=%s pool=%s character=%s",
            Path(photo_path).name, cast or "all", character["name"],
        )
        return {"character": character, "photo_path": photo_path}

    def result_view(self, result: dict) -> dict:
        return {
            "theme": "gta",
            "headline": "You are...",
            "character": result["character"],
        }
