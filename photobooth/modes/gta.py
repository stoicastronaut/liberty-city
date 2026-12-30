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


# Rockstar artwork and screenshots: https://www.rockstargames.com/VI/media
# Supporting cast screenshots: https://www.gtabase.com/gta-6/characters/
CAST = {
    "women": [
        _character("lucia-caminos", "Lucia Caminos", "You came for the party. You left with the keys."),
        _character("bae-luxe", "Bae-Luxe", "You turned a voice note into the song of the summer."),
        _character("roxy", "Roxy", "You made the afterparty more famous than the party."),
        _character("kat-rosselli", "Kat Rosselli", "You came for a drink and left on a yacht."),
        _character("lori-heder", "Lori Heder", "You know who spiked the punch. You have the recipe."),
        _character("mandy", "Mandy", "You invited one neighbour. The whole block showed up."),
        _character("stefanie-gates", "Stefanie Gates", "You heard every confession before midnight."),
        _character("valentina", "Valentina", "You split the bill and somehow turned a profit."),
    ],
    "men": [
        _character("jason-duval", "Jason Duval", "You know a shortcut. It involves a speedboat."),
        _character("cal-hampton", "Cal Hampton", "You know who started the rumor. It was you."),
        _character("boobie-ike", "Boobie Ike", "You walked past the line and bought the club."),
        _character("raul-bautista", "Raul Bautista", "You planned the perfect heist and forgot the snacks."),
        _character("dre-quan-priest", "Dre'Quan Priest", "You signed the karaoke winner to a record deal."),
        _character("brian-heder", "Brian Heder", "Your quiet night in ended with a boat parade."),
        _character("donnie-carter", "Donnie Carter", "You booked a seaplane to beat the taxi queue."),
        _character("kenton-rees", "Kenton Rees", "You found buried treasure in the ice bucket."),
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
        view = {
            "theme": "gta",
            "headline": "You are...",
            "character": result["character"],
        }
        if result.get("match_url"):
            view["match_url"] = result["match_url"]
        return view
