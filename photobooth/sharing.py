from __future__ import annotations

import io
import json
import mimetypes
import re
import secrets
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

from .network import primary_ipv4

TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{32}")
MEDIA_SUFFIXES = {".gif", ".jpeg", ".jpg"}
RESULT_URL_KEYS = (
    "match_url",
    "collage_url",
    "record_url",
    "card_url",
    "gif_url",
    "photo_url",
)


@dataclass(frozen=True)
class Share:
    token: str
    mode: str
    media_path: Path
    media_reference: str
    created_at: str

    @property
    def content_type(self) -> str:
        guessed = mimetypes.guess_type(self.media_path.name)[0]
        return guessed or "application/octet-stream"


class ShareService:
    """Create persistent, unguessable links to final booth media."""

    def __init__(self, storage, base_url: str | None = None, port: int = 8080):
        self.storage = storage
        self.root = storage.root.resolve()
        self.shares_dir = self.root / "shares"
        self.port = int(port)
        self._base_url = self._normalize_base_url(base_url) if base_url else None
        self._detected_base_url = None
        self._lock = threading.Lock()
        self._tokens_by_media = None

    @staticmethod
    def _normalize_base_url(value: str) -> str:
        normalized = value.strip().rstrip("/")
        parsed = urlsplit(normalized)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.netloc
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("share.base_url must be an absolute HTTP(S) URL")
        return normalized

    @staticmethod
    def _validate_mode(mode: str) -> None:
        if (
            not mode
            or mode in {".", ".."}
            or Path(mode).name != mode
            or "\\" in mode
        ):
            raise ValueError("Invalid share mode")

    def public_url(self, token: str) -> str:
        base_url = self._base_url or self._detected_base_url
        if base_url is None:
            base_url = f"http://{primary_ipv4()}:{self.port}"
            self._detected_base_url = base_url
        return f"{base_url}/share/{token}"

    def share_for_result(self, mode: str, result: dict) -> Share | None:
        self._validate_mode(mode)
        media_path = self.media_path_for_result(result)
        if media_path is None:
            return None
        media_reference = media_path.relative_to(self.root).as_posix()
        key = (mode, media_reference)

        with self._lock:
            self._load_locked()
            token = self._tokens_by_media.get(key)
            if token is not None:
                try:
                    return self._read_share(token)
                except (OSError, ValueError):
                    self._tokens_by_media.pop(key, None)

            token = secrets.token_urlsafe(24)
            record = {
                "version": 1,
                "token": token,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "mode": mode,
                "media": media_reference,
            }
            self._write_record(token, record)
            self._tokens_by_media[key] = token
            return self._read_share(token)

    def get(self, token: str) -> Share | None:
        try:
            return self._read_share(token)
        except (OSError, ValueError):
            return None

    def qr_png(self, share: Share) -> bytes:
        import qrcode

        qr = qrcode.QRCode(
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=8,
            border=4,
        )
        qr.add_data(self.public_url(share.token))
        qr.make(fit=True)
        image = qr.make_image(fill_color="black", back_color="white")
        output = io.BytesIO()
        image.save(output, format="PNG")
        return output.getvalue()

    def media_path_for_result(self, result: dict) -> Path | None:
        for key in RESULT_URL_KEYS:
            url = result.get(key)
            if url:
                return self._media_path_from_url(str(url))
        return None

    def _media_path_from_url(self, url: str) -> Path:
        path = urlsplit(url).path
        if path.startswith("/api/gta/matches/"):
            return self._resolve_media(
                self.storage.mode_dir("gta", "matches"),
                path.removeprefix("/api/gta/matches/"),
            )
        if path.startswith("/api/photos/"):
            return self._resolve_media(
                self.storage.photos_dir, path.removeprefix("/api/photos/")
            )
        if path.startswith("/api/collage/"):
            mode, separator, reference = path.removeprefix(
                "/api/collage/"
            ).partition("/")
            if not separator:
                raise ValueError("Invalid collage share URL")
            return self._resolve_media(self.storage.collage_dir(mode), reference)
        if path.startswith("/api/busted/records/"):
            return self._resolve_media(
                self.storage.mode_dir("busted", "records"),
                path.removeprefix("/api/busted/records/"),
            )
        if path.startswith("/api/predictions/cards/"):
            return self._resolve_media(
                self.storage.mode_dir("predictions", "cards"),
                path.removeprefix("/api/predictions/cards/"),
            )
        if path.startswith("/api/gif-booth/gifs/"):
            return self._resolve_media(
                self.storage.mode_dir("gif-booth", "gifs"),
                path.removeprefix("/api/gif-booth/gifs/"),
            )
        raise ValueError("Unsupported share media URL")

    def _resolve_media(self, base: Path, reference: str) -> Path:
        if not reference or reference.startswith("/") or "\\" in reference:
            raise ValueError("Invalid share media path")
        base = base.resolve()
        candidate = (base / unquote(reference)).resolve()
        try:
            candidate.relative_to(base)
            candidate.relative_to(self.root)
        except ValueError as exc:
            raise ValueError("Share media escapes its storage directory") from exc
        if candidate.suffix.lower() not in MEDIA_SUFFIXES or not candidate.is_file():
            raise ValueError("Share media is not an available JPEG or GIF")
        return candidate

    def _load_locked(self) -> None:
        if self._tokens_by_media is not None:
            return
        self._tokens_by_media = {}
        if not self.shares_dir.exists():
            return
        for path in self.shares_dir.glob("*.json"):
            try:
                share = self._read_share(path.stem)
            except (OSError, ValueError):
                continue
            self._tokens_by_media[(share.mode, share.media_reference)] = share.token

    def _read_share(self, token: str) -> Share:
        if not TOKEN_PATTERN.fullmatch(token):
            raise ValueError("Invalid share token")
        path = self.shares_dir / f"{token}.json"
        record = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(record, dict):
            raise ValueError("Invalid share record")
        if (
            record.get("version") != 1
            or record.get("token") != token
            or not isinstance(record.get("created_at"), str)
        ):
            raise ValueError("Invalid share record")
        mode = record.get("mode")
        media = record.get("media")
        if not isinstance(mode, str) or not isinstance(media, str):
            raise ValueError("Invalid share record")
        self._validate_mode(mode)
        media_path = PurePosixPath(media)
        if (
            not media
            or media_path.is_absolute()
            or ".." in media_path.parts
            or "\\" in media
        ):
            raise ValueError("Invalid share media reference")
        candidate = (self.root / Path(*media_path.parts)).resolve()
        try:
            candidate.relative_to(self.root)
        except ValueError as exc:
            raise ValueError("Share media escapes storage") from exc
        if candidate.suffix.lower() not in MEDIA_SUFFIXES or not candidate.is_file():
            raise ValueError("Share media is unavailable")
        return Share(
            token=token,
            mode=mode,
            media_path=candidate,
            media_reference=media_path.as_posix(),
            created_at=record["created_at"],
        )

    def _write_record(self, token: str, record: dict) -> None:
        self.shares_dir.mkdir(parents=True, exist_ok=True)
        destination = self.shares_dir / f"{token}.json"
        temporary = self.shares_dir / f".{token}.{uuid.uuid4().hex}.tmp"
        try:
            with temporary.open("w", encoding="utf-8") as handle:
                json.dump(record, handle, sort_keys=True)
                handle.write("\n")
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
