from ..frames import DEFAULT_FRAME_ID, FRAMES, apply_frame, get_frame
from .base import Mode


class FramesMode(Mode):
    id = "frames"
    name = "Frames"
    capture_count = 1
    default_frame_id = DEFAULT_FRAME_ID
    frames = FRAMES

    def instructions(self) -> dict:
        return {
            "tagline": "Choose your frame. Strike a pose.",
            "details": "One photo. Your selected frame is saved with the picture.",
        }

    def on_capture(self, photo_path: str, context: dict | None = None) -> dict:
        frame_id = (context or {}).get("frame_id") or self.default_frame_id
        frame = get_frame(frame_id)
        apply_frame(photo_path, frame_id)
        return {
            "photo_path": photo_path,
            "frame_id": frame.id,
            "frame_name": frame.name,
        }

    def result_view(self, result: dict) -> dict:
        return {
            "theme": self.id,
            "headline": "Your framed photo",
            "frame_id": result["frame_id"],
            "frame_name": result["frame_name"],
        }
