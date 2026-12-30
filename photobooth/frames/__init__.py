import uuid
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps

ASSET_DIR = Path(__file__).resolve().parents[1] / "ui" / "static" / "frames"
DEFAULT_FRAME_ID = "2027"


@dataclass(frozen=True)
class Frame:
    id: str
    name: str

    @property
    def overlay_path(self) -> Path:
        return ASSET_DIR / f"{self.id}.png"

    @property
    def preview_path(self) -> Path:
        return ASSET_DIR / f"{self.id}.jpg"


FRAMES = {
    frame.id: frame
    for frame in (
        Frame("2027", "2027"),
        Frame("midnight", "Midnight"),
        Frame("fireworks", "Fireworks"),
        Frame("vice-neon", "Vice Neon"),
        Frame("gold-confetti", "Gold Confetti"),
        Frame("wildflower", "Wildflower"),
    )
}


def get_frame(frame_id: str) -> Frame:
    return FRAMES[frame_id]


def composite_frame(image: Image.Image, frame_id: str) -> Image.Image:
    frame = get_frame(frame_id)
    base = ImageOps.exif_transpose(image).convert("RGBA")
    with Image.open(frame.overlay_path) as source_overlay:
        overlay = source_overlay.convert("RGBA").resize(
            base.size, Image.Resampling.LANCZOS
        )
        return Image.alpha_composite(base, overlay).convert("RGB")


def apply_frame(photo_path: str, frame_id: str, *, source_image=None) -> Path:
    destination = Path(photo_path)
    if source_image is None:
        with Image.open(destination) as source:
            framed = composite_frame(source, frame_id)
    else:
        framed = composite_frame(source_image, frame_id)

    temporary = destination.with_name(
        f".{destination.stem}.{uuid.uuid4().hex[:8]}.tmp.jpg"
    )
    try:
        framed.save(temporary, format="JPEG", quality=95)
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
        framed.close()
    return destination
