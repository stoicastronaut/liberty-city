import importlib
import io
import logging
import threading
from pathlib import Path

from .ov5647 import OV5647Camera

logger = logging.getLogger(__name__)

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


class OpenCVCamera:
    def __init__(self, config: dict | None = None):
        cfg = config or {}
        self.index = int(cfg.get("index", 0))
        self.preview_size = tuple(cfg.get("preview_size", [640, 480]))
        self.capture_size = tuple(cfg.get("capture_size", [1920, 1080]))
        self._cap = None
        self._cv2 = None
        self._lock = threading.RLock()

    def start(self):
        with self._lock:
            try:
                import cv2
            except ImportError as exc:
                raise RuntimeError(
                    f"OpenCV could not be imported: {exc}. Install it with: "
                    "uv sync --group opencv"
                ) from exc
            cap = cv2.VideoCapture(self.index)
            if not cap.isOpened():
                raise RuntimeError(
                    f"Could not open camera {self.index}. Check that a camera is "
                    "connected, that no other app is using it, and that camera "
                    "permission is granted (on macOS: System Settings > "
                    "Privacy & Security > Camera)."
                )
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.capture_size[0])
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.capture_size[1])
            self._cv2 = cv2
            self._cap = cap

    def _read(self):
        if self._cap is None:
            raise RuntimeError("Camera is not started")
        ok, frame = self._cap.read()
        if not ok:
            raise RuntimeError("Failed to read a frame from the camera")
        return frame

    def preview_frame(self) -> bytes:
        with self._lock:
            frame = self._read()
            resized = self._cv2.resize(frame, self.preview_size)
            ok, encoded = self._cv2.imencode(
                ".jpg", resized, [self._cv2.IMWRITE_JPEG_QUALITY, 85]
            )
            if not ok:
                raise RuntimeError("Failed to encode the preview frame")
            return encoded.tobytes()

    def capture(self, dest) -> None:
        with self._lock:
            frame = self._read()
            self._cv2.imwrite(
                str(dest), frame, [self._cv2.IMWRITE_JPEG_QUALITY, 95]
            )

    def close(self):
        with self._lock:
            if self._cap is not None:
                self._cap.release()
                self._cap = None
                self._cv2 = None


def _available(module: str) -> bool:
    try:
        importlib.import_module(module)
        return True
    except Exception:
        return False


def create_camera(config: dict | None = None):
    cfg = config or {}
    backend = cfg.get("backend", "auto")
    if backend == "auto":
        if _available("picamera2") and _available("PIL"):
            backend = "picamera2"
        elif _available("cv2"):
            backend = "opencv"
        else:
            logger.warning(
                "camera.backend=auto: neither picamera2 nor OpenCV is importable, "
                "using the fake camera (placeholder image). On a Mac run "
                "'uv sync --group opencv'; on the Pi install python3-picamera2."
            )
            backend = "fake"
    logger.info("Camera backend selected: %s", backend)
    if backend == "fake":
        return FakeCamera(cfg)
    if backend == "ov5647":
        return OV5647Camera(cfg)
    if backend == "picamera2":
        return Picamera2Camera(cfg)
    if backend == "opencv":
        return OpenCVCamera(cfg)
    raise ValueError(f"Unknown camera backend: {backend}")
