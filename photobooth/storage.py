import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageOps


class Storage:
    def __init__(self, root):
        self.root = Path(root).expanduser().resolve()
        self.photos_dir = self.root / "photos"
        self.photos_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _validate_mode_id(mode_id: str) -> None:
        if not mode_id or mode_id in {".", ".."} or Path(mode_id).name != mode_id:
            raise ValueError("mode_id must be a single path component")

    def mode_dir(self, mode_id: str, *subfolders: str) -> Path:
        """Return a mode's directory, always rooted at data/photos/<mode-id>."""
        self._validate_mode_id(mode_id)
        if any(
            not folder
            or folder in {".", ".."}
            or Path(folder).name != folder
            or "\\" in folder
            for folder in subfolders
        ):
            raise ValueError("subfolders must be single path components")
        return self.photos_dir.joinpath(mode_id, *subfolders)

    def new_photo_path(self, mode_id: str) -> Path:
        mode_dir = self.mode_dir(mode_id)
        mode_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        unique = uuid.uuid4().hex[:8]
        return mode_dir / f"{stamp}_{mode_id}_{unique}.jpg"

    def collage_dir(self, mode_id: str) -> Path:
        return self.mode_dir(mode_id, "collage")

    def new_collage_path(self, mode_id: str) -> Path:
        collage_dir = self.collage_dir(mode_id)
        collage_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        unique = uuid.uuid4().hex[:8]
        return collage_dir / f"{stamp}_{mode_id}_collage_{unique}.jpg"

    def save_collage(self, mode_id: str, photo_paths) -> Path:
        paths = [Path(path) for path in photo_paths]
        if not paths:
            raise ValueError("at least one photo is required to build a collage")

        images = []
        for path in paths:
            with Image.open(path) as source:
                images.append(ImageOps.exif_transpose(source).convert("RGB"))

        tile_size = images[0].size
        tile_width, tile_height = tile_size
        border = max(16, tile_width // 40)
        gap = max(8, tile_width // 80)
        canvas = Image.new(
            "RGB",
            (
                tile_width + 2 * border,
                tile_height * len(images) + gap * (len(images) - 1) + 2 * border,
            ),
            (245, 237, 224),
        )

        for index, image in enumerate(images):
            tile = ImageOps.fit(
                image, tile_size, method=Image.Resampling.LANCZOS
            )
            canvas.paste(tile, (border, border + index * (tile_height + gap)))
            tile.close()
        for image in images:
            image.close()

        destination = self.new_collage_path(mode_id)
        temporary = destination.with_name(
            f".{destination.stem}.{uuid.uuid4().hex[:8]}.tmp.jpg"
        )
        try:
            canvas.save(temporary, format="JPEG", quality=95)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
            canvas.close()
        return destination

    def save_metadata(self, record: dict) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        with open(self.root / "sessions.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")
