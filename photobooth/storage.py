import json
import uuid
from datetime import datetime, timezone
from pathlib import Path


class Storage:
    def __init__(self, root):
        self.root = Path(root).expanduser().resolve()
        self.photos_dir = self.root / "photos"
        self.photos_dir.mkdir(parents=True, exist_ok=True)

    def new_photo_path(self, mode_id: str) -> Path:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        unique = uuid.uuid4().hex[:8]
        return self.photos_dir / f"{stamp}_{mode_id}_{unique}.jpg"

    def save_metadata(self, record: dict) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        with open(self.root / "sessions.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")
