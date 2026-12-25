import importlib.util
import io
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

    def start(self):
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

    def preview_frame(self) -> bytes:
        from PIL import Image

        frame = self._picam.capture_array("main")
        buffer = io.BytesIO()
        Image.fromarray(frame).save(buffer, format="JPEG", quality=85)
        return buffer.getvalue()

    def capture(self, dest) -> None:
        from PIL import Image

        self._picam.stop()
        try:
            self._configure("still")
            self._picam.start()
            frame = self._picam.capture_array("main")
            Image.fromarray(frame).save(str(dest), format="JPEG", quality=95)
        finally:
            self._picam.stop()
            self._configure("preview")
            self._picam.start()

    def close(self):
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
