import importlib.util
import io
import threading
from pathlib import Path

PLACEHOLDER = (
    Path(__file__).resolve().parents[1] / "ui" / "static" / "img" / "placeholder.jpg"
)


class FakeCamera:
    def __init__(self, config: dict | None = None):
        self._frame = PLACEHOLDER.read_bytes()
        self.started = False

    def start(self):
        self.started = True

    def close(self):
        self.started = False

    def preview_frame(self) -> bytes:
        return self._frame

    def capture(self, dest) -> None:
        Path(dest).write_bytes(self._frame)


class Picamera2Camera:
    def __init__(self, config: dict | None = None):
        cfg = config or {}
        self.preview_size = tuple(cfg.get("preview_size", [640, 480]))
        self.capture_size = tuple(cfg.get("capture_size", [1920, 1080]))
        self._picam = None
        self._lock = threading.RLock()

    def start(self):
        with self._lock:
            try:
                from picamera2 import Picamera2
            except ImportError as exc:
                raise RuntimeError(
                    "Picamera2 is not available. On the Pi run: "
                    "sudo apt install python3-picamera2 python3-pil"
                ) from exc
            self._picam = Picamera2()
            self._configure("preview")
            self._picam.start()

    def _configure(self, kind: str):
        if kind == "preview":
            config = self._picam.create_preview_configuration(
                main={"size": self.preview_size, "format": "RGB888"}
            )
        else:
            config = self._picam.create_still_configuration(
                main={"size": self.capture_size, "format": "RGB888"}
            )
        self._picam.configure(config)

    def _encode_jpeg(self, frame, quality: int) -> bytes:
        from PIL import Image

        buffer = io.BytesIO()
        Image.fromarray(frame).save(buffer, format="JPEG", quality=quality)
        return buffer.getvalue()

    def _save_jpeg(self, frame, dest, quality: int) -> None:
        from PIL import Image

        Image.fromarray(frame).save(str(dest), format="JPEG", quality=quality)

    def preview_frame(self) -> bytes:
        with self._lock:
            if self._picam is None:
                raise RuntimeError("Camera is not started")
            frame = self._picam.capture_array("main")
            return self._encode_jpeg(frame, quality=85)

    def capture(self, dest) -> None:
        with self._lock:
            if self._picam is None:
                raise RuntimeError("Camera is not started")
            self._picam.stop()
            try:
                self._configure("still")
                self._picam.start()
                frame = self._picam.capture_array("main")
                self._save_jpeg(frame, dest, quality=95)
            finally:
                self._picam.stop()
                self._configure("preview")
                self._picam.start()

    def close(self):
        with self._lock:
            if self._picam is not None:
                self._picam.stop()
                self._picam = None


def create_camera(config: dict | None = None):
    cfg = config or {}
    backend = cfg.get("backend", "auto")
    if backend == "fake":
        return FakeCamera(cfg)
    if backend == "picamera2":
        return Picamera2Camera(cfg)
    if backend == "auto":
        available = (
            importlib.util.find_spec("picamera2") is not None
            and importlib.util.find_spec("PIL") is not None
        )
        return Picamera2Camera(cfg) if available else FakeCamera(cfg)
    raise ValueError(f"Unknown camera backend: {backend}")
