from .base import Mode


class PhotobootClassicMode(Mode):
    id = "photoboot-classic"
    name = "Classic Photo Booth"
    capture_count = 3

    def instructions(self) -> dict:
        return {
            "tagline": "Three photos. Three seconds each.",
            "details": (
                "Get ready for three separate countdowns. "
                "Your photos will appear together at the end."
            ),
        }

    def on_capture(self, photo_path: str, context: dict | None = None) -> dict:
        return {"photo_path": photo_path}

    def result_view(self, result: dict) -> dict:
        captures = result["captures"]
        return {
            "theme": self.id,
            "headline": "Your photo collage",
            "photo_urls": [capture["photo_url"] for capture in captures],
        }
