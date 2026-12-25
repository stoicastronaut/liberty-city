import random

from .base import Mode

CHARACTERS = [
    {"id": "niko", "name": "Niko Bellic", "game": "GTA IV", "quote": "Fresh start. Same baggage."},
    {"id": "roman", "name": "Roman Bellic", "game": "GTA IV", "quote": "Cousin, we're gonna be rich!"},
    {"id": "jacob", "name": "Little Jacob", "game": "GTA IV", "quote": "My friend, my garden."},
    {"id": "johnny", "name": "Johnny Klebitz", "game": "GTA IV", "quote": "Live free, ride hard."},
    {"id": "michael", "name": "Michael De Santa", "game": "GTA V", "quote": "Retired. Allegedly."},
    {"id": "franklin", "name": "Franklin Clinton", "game": "GTA V", "quote": "Rep your neighborhood."},
    {"id": "trevor", "name": "Trevor Philips", "game": "GTA V", "quote": "Certified industry professional."},
    {"id": "lamar", "name": "Lamar Davis", "game": "GTA V", "quote": "Chambers! Wrong house, though."},
    {"id": "tommy", "name": "Tommy Vercetti", "game": "Vice City", "quote": "Welcome to the family."},
    {"id": "cj", "name": "CJ", "game": "San Andreas", "quote": "Yo, let's ride."},
]


class GTAMode(Mode):
    id = "gta"
    name = "Which GTA character are you?"

    def instructions(self) -> dict:
        return {
            "tagline": "Smile like you mean it!",
            "details": "One photo. One random Liberty City legend. No takebacks.",
        }

    def on_capture(self, photo_path: str) -> dict:
        return {"character": random.choice(CHARACTERS), "photo_path": photo_path}

    def result_view(self, result: dict) -> dict:
        return {
            "theme": "gta",
            "headline": "You are...",
            "character": result["character"],
        }
