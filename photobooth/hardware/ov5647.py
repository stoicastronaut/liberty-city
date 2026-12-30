"""OV5647 RAW10 capture for the Raspberry Pi 5 rp1-cfe driver."""

from __future__ import annotations

import logging
import os
import re
import select
import shutil
import subprocess
import threading
import time
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path

RAW_MBUS_FORMAT = "SGBRG10_1X10"
RAW_PIXEL_FORMAT = "pGAA"

logger = logging.getLogger(__name__)


def _size(value) -> tuple[int, int]:
    dimensions = tuple(int(item) for item in value)
    if len(dimensions) != 2:
        raise ValueError("Camera sizes must contain width and height")
    return dimensions


@dataclass(frozen=True)
class RawConfig:
    preview_size: tuple[int, int] = (640, 360)
    capture_size: tuple[int, int] = (1920, 1080)
    framerate: int = 30
    preview_quality: int = 65
    capture_quality: int = 95
    hflip: bool = True
    gamma: float = 1.95
    contrast: float = 1.05
    saturation: float = 1.35
    bgr_gains: tuple[float, float, float] = (1.08, 1.02, 0.98)
    warmup: float = 1.0
    media_device: str = "/dev/media0"
    video_device: str = "/dev/video0"
    sensor_entity: str = "ov5647 11-0036"
    sensor_device: str = "/dev/v4l-subdev2"
    media_ctl: str | None = None
    v4l2_ctl: str | None = None

    @classmethod
    def from_dict(cls, config: dict) -> "RawConfig":
        return cls(
            preview_size=_size(config.get("preview_size", [640, 360])),
            capture_size=_size(config.get("capture_size", [1920, 1080])),
            framerate=int(config.get("framerate", 30)),
            preview_quality=int(config.get("preview_quality", 65)),
            capture_quality=int(config.get("capture_quality", 95)),
            hflip=bool(config.get("hflip", True)),
            gamma=float(config.get("gamma", 1.95)),
            contrast=float(config.get("contrast", 1.05)),
            saturation=float(config.get("saturation", 1.35)),
            bgr_gains=tuple(
                float(gain) for gain in config.get("bgr_gains", [1.08, 1.02, 0.98])
            ),
            warmup=float(config.get("warmup", 1.0)),
            media_device=config.get("media_device", "/dev/media0"),
            video_device=config.get("video_device", "/dev/video0"),
            sensor_entity=config.get("sensor_entity", "ov5647 11-0036"),
            sensor_device=config.get("sensor_device", "/dev/v4l-subdev2"),
            media_ctl=config.get("media_ctl"),
            v4l2_ctl=config.get("v4l2_ctl"),
        )

    def __post_init__(self) -> None:
        if min(self.preview_size) <= 0 or min(self.capture_size) <= 0:
            raise ValueError("Camera dimensions must be positive")
        if self.width % 4:
            raise ValueError("RAW10 capture width must be divisible by four")
        if self.framerate <= 0:
            raise ValueError("Camera framerate must be positive")
        if not 1 <= self.preview_quality <= 100:
            raise ValueError("preview_quality must be between 1 and 100")
        if not 1 <= self.capture_quality <= 100:
            raise ValueError("capture_quality must be between 1 and 100")
        if self.gamma <= 0:
            raise ValueError("Camera gamma must be positive")
        if self.contrast <= 0:
            raise ValueError("Camera contrast must be positive")
        if self.saturation < 0:
            raise ValueError("Camera saturation cannot be negative")
        if len(self.bgr_gains) != 3 or any(gain < 0 for gain in self.bgr_gains):
            raise ValueError("bgr_gains must contain three non-negative BGR gains")
        if self.warmup < 0:
            raise ValueError("Camera warmup cannot be negative")

    @property
    def width(self) -> int:
        return self.capture_size[0]

    @property
    def height(self) -> int:
        return self.capture_size[1]


def resolve_tool(explicit_path: str | None, name: str) -> str:
    path = explicit_path or shutil.which(name)
    if not path:
        raise RuntimeError(
            f"{name} was not found. Install it on the Pi with: "
            "sudo apt install v4l-utils"
        )
    return path


def run_checked(command: list[str]) -> str:
    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(
            f"Command failed ({result.returncode}): {' '.join(command)}\n"
            f"{result.stdout}"
        )
    return result.stdout


def discover_media_device(
    media_ctl: str,
    sensor_entity: str,
    devices: Iterable[str] | None = None,
) -> str:
    """Find the rp1-cfe media device that exposes the configured sensor."""
    candidates = (
        list(devices)
        if devices is not None
        else [
            str(path)
            for path in sorted(Path("/dev").glob("media*"))
            if re.fullmatch(r"media\d+", path.name)
        ]
    )
    last_error = None

    for device in candidates:
        try:
            topology = run_checked([media_ctl, "-d", device, "-p"])
        except RuntimeError as exc:
            last_error = exc
            continue

        driver = re.search(r"^driver\s+(\S+)", topology, re.MULTILINE)
        if (
            driver is not None
            and driver.group(1) == "rp1-cfe"
            and f'"{sensor_entity}"' in topology
        ):
            return device

    searched = ", ".join(candidates) or "no /dev/media* devices"
    detail = f"; last error: {last_error}" if last_error else ""
    raise RuntimeError(
        f"Could not find an rp1-cfe media device containing {sensor_entity!r}; "
        f"searched {searched}{detail}"
    )


def resolve_media_device(config: RawConfig, media_ctl: str) -> RawConfig:
    """Resolve ``media_device: auto`` while preserving explicit devices."""
    if config.media_device != "auto":
        return config
    return replace(
        config,
        media_device=discover_media_device(media_ctl, config.sensor_entity),
    )


def configure_pipeline(config: RawConfig, media_ctl: str, v4l2_ctl: str) -> None:
    """Route the OV5647 through CSI-2 to video0, bypassing the FE."""
    run_checked([media_ctl, "-d", config.media_device, "-r"])
    run_checked(
        [
            media_ctl,
            "-d",
            config.media_device,
            "-l",
            '"csi2":4 -> "rp1-cfe-csi2_ch0":0 [1], "csi2":4 -> "pisp-fe":0 [0]',
        ]
    )
    bus_format = f"{RAW_MBUS_FORMAT}/{config.width}x{config.height}"
    formats = ", ".join(
        f'"{entity}":{pad} [fmt:{bus_format} field:none colorspace:raw]'
        for entity, pad in (
            (config.sensor_entity, 0),
            ("csi2", 0),
            ("csi2", 4),
        )
    )
    run_checked([media_ctl, "-d", config.media_device, "-V", formats])
    run_checked(
        [
            v4l2_ctl,
            "-d",
            config.sensor_device,
            "--set-ctrl=auto_exposure=0,gain_automatic=1,white_balance_automatic=1",
        ]
    )


def read_frame_layout(config: RawConfig, v4l2_ctl: str) -> tuple[int, int]:
    """Return (bytes per line, frame bytes) for the negotiated RAW10 format."""
    output = run_checked(
        [
            v4l2_ctl,
            "-d",
            config.video_device,
            f"--set-fmt-video=width={config.width},height={config.height},"
            f"pixelformat={RAW_PIXEL_FORMAT}",
            "--get-fmt-video",
        ]
    )
    layout_match = re.search(r"Width/Height\s*:\s*(\d+)/(\d+)", output)
    format_match = re.search(r"Pixel Format\s*:\s*'([^']+)'", output)
    row_match = re.search(r"Bytes per Line\s*:\s*(\d+)", output)
    size_match = re.search(r"Size Image\s*:\s*(\d+)", output)
    if not all((layout_match, format_match, row_match, size_match)):
        raise RuntimeError(f"Could not parse the RAW10 frame layout:\n{output}")
    negotiated_size = (int(layout_match.group(1)), int(layout_match.group(2)))
    pixel_format = format_match.group(1)
    if negotiated_size != config.capture_size or pixel_format != RAW_PIXEL_FORMAT:
        raise RuntimeError(
            "Camera negotiated an unexpected format: "
            f"{negotiated_size[0]}x{negotiated_size[1]} {pixel_format}; "
            f"expected {config.width}x{config.height} {RAW_PIXEL_FORMAT}\n{output}"
        )
    return int(row_match.group(1)), int(size_match.group(1))


def build_capture_command(config: RawConfig, executable: str) -> list[str]:
    return [
        executable,
        "-d",
        config.video_device,
        f"--set-fmt-video=width={config.width},height={config.height},"
        f"pixelformat={RAW_PIXEL_FORMAT}",
        "--stream-mmap",
        "--stream-to=-",
    ]


def unpack_raw10(frame: bytes, width: int, height: int, row_bytes: int):
    """Convert packed 10-bit GBRG Bayer data to an 8-bit numpy array."""
    import numpy as np

    if width % 4:
        raise ValueError("RAW10 capture width must be divisible by four")
    packed_row_bytes = width * 5 // 4
    if row_bytes < packed_row_bytes:
        raise ValueError("RAW10 row is shorter than the packed image data")
    raw = np.frombuffer(frame, dtype=np.uint8, count=height * row_bytes)
    raw = raw.reshape(height, row_bytes)[:, :packed_row_bytes]
    groups = raw.reshape(height, width // 4, 5)
    # Keep the owner's verified conversion: the first four bytes are the
    # eight high bits of each pixel in this rp1-cfe packed format.
    return groups[:, :, :4].reshape(height, width)


def build_color_lut(gamma: float, contrast: float):
    """Build a combined gamma/contrast lookup table."""
    import numpy as np

    values = np.arange(256, dtype=np.float32)
    curve = 255 * np.power(values / 255, 1 / gamma)
    curve = (curve - 128) * contrast + 128
    return np.clip(curve, 0, 255).astype(np.uint8)


def apply_bgr_gains(color, gains: tuple[float, float, float]):
    """Apply subtle blue/green/red balance without changing the demosaic."""
    if tuple(gains) == (1.0, 1.0, 1.0):
        return color
    import numpy as np

    gain_array = np.asarray(gains, dtype=np.float32).reshape(1, 1, 3)
    adjusted = color.astype(np.float32) * gain_array
    return np.clip(adjusted, 0, 255).astype(np.uint8)


def apply_saturation(color, saturation: float, cv2_module=None):
    """Adjust chroma while approximately preserving luminance."""
    if saturation == 1:
        return color
    if cv2_module is None:
        import cv2 as cv2_module
    gray = cv2_module.cvtColor(color, cv2_module.COLOR_BGR2GRAY)
    gray = cv2_module.cvtColor(gray, cv2_module.COLOR_GRAY2BGR)
    return cv2_module.addWeighted(color, saturation, gray, 1 - saturation, 0)


def stop_process(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


class OV5647Camera:
    """Continuously capture raw frames and retain only the newest one."""

    def __init__(self, config: dict | None = None):
        self.config = RawConfig.from_dict(config or {})
        self._cv2 = None
        self._color_lut = None
        self._process: subprocess.Popen[bytes] | None = None
        self._thread: threading.Thread | None = None
        self._running = False
        self._error: Exception | None = None
        self._condition = threading.Condition()
        self._lifecycle_lock = threading.RLock()
        self._capture_lock = threading.Lock()
        self._preview_jpeg: bytes | None = None
        self._latest_frame = None
        self._sequence = 0
        self._row_bytes = 0
        self._frame_bytes = 0

    def start(self) -> None:
        with self._lifecycle_lock:
            if self._running:
                return
            if self._process is not None or self._thread is not None:
                self.close()
            try:
                import cv2

                color_lut = build_color_lut(self.config.gamma, self.config.contrast)
            except ImportError as exc:
                raise RuntimeError(
                    "The OV5647 backend needs OpenCV and numpy on the Pi. "
                    "Run: sudo apt install python3-opencv python3-numpy"
                ) from exc

            self._cv2 = cv2
            self._color_lut = color_lut
            with self._condition:
                self._error = None
                self._preview_jpeg = None
                self._latest_frame = None
                self._sequence = 0

            try:
                media_ctl = resolve_tool(self.config.media_ctl, "media-ctl")
                v4l2_ctl = resolve_tool(self.config.v4l2_ctl, "v4l2-ctl")
                self.config = resolve_media_device(self.config, media_ctl)
                logger.info(
                    "OV5647 media device selected: %s", self.config.media_device
                )
                configure_pipeline(self.config, media_ctl, v4l2_ctl)
                self._row_bytes, self._frame_bytes = read_frame_layout(
                    self.config, v4l2_ctl
                )
                self._process = subprocess.Popen(
                    build_capture_command(self.config, v4l2_ctl),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    bufsize=0,
                )
                assert self._process.stdout is not None
                os.set_blocking(self._process.stdout.fileno(), False)
                with self._condition:
                    self._running = True
                self._thread = threading.Thread(
                    target=self._capture_loop,
                    name="ov5647-capture",
                    daemon=True,
                )
                self._thread.start()

                with self._condition:
                    self._condition.wait_for(
                        lambda: (
                            self._preview_jpeg is not None
                            or self._error is not None
                            or not self._running
                        ),
                        timeout=max(10, self.config.warmup + 5),
                    )
                    error = self._error
                    started = self._preview_jpeg is not None
                if error is not None:
                    raise RuntimeError(f"OV5647 capture failed: {error}") from error
                if not started:
                    raise RuntimeError("Timed out waiting for the OV5647 camera")
            except Exception:
                self.close()
                raise

    def _capture_loop(self) -> None:
        process = self._process
        assert process is not None and process.stdout is not None
        descriptor = process.stdout.fileno()
        buffered = bytearray()
        next_send = time.monotonic() + self.config.warmup
        read_size = min(max(self._frame_bytes, 65536), 1024 * 1024)

        try:
            while True:
                with self._condition:
                    if not self._running:
                        break
                ready, _, _ = select.select([descriptor], [], [], 0.5)
                if not ready:
                    if process.poll() is not None:
                        break
                    continue
                chunk = os.read(descriptor, read_size)
                if not chunk:
                    break
                buffered.extend(chunk)

                complete_frames = len(buffered) // self._frame_bytes
                if not complete_frames:
                    continue
                # Drop older complete frames instead of building a latent backlog.
                latest_start = (complete_frames - 1) * self._frame_bytes
                frame = bytes(buffered[latest_start : latest_start + self._frame_bytes])
                del buffered[: complete_frames * self._frame_bytes]

                now = time.monotonic()
                if now < next_send:
                    continue
                color = self._decode_frame(frame)
                preview = self._cv2.resize(
                    color, self.config.preview_size, interpolation=self._cv2.INTER_AREA
                )
                ok, encoded = self._cv2.imencode(
                    ".jpg",
                    preview,
                    [self._cv2.IMWRITE_JPEG_QUALITY, self.config.preview_quality],
                )
                if not ok:
                    raise RuntimeError("OpenCV could not encode the preview frame")
                with self._condition:
                    if not self._running:
                        break
                    self._latest_frame = color
                    self._preview_jpeg = encoded.tobytes()
                    self._sequence += 1
                    self._condition.notify_all()
                next_send = time.monotonic() + 1 / self.config.framerate

            with self._condition:
                if self._running:
                    raise RuntimeError(
                        "OV5647 capture stream ended unexpectedly "
                        f"(exit code {process.poll()})"
                    )
        except Exception as exc:
            with self._condition:
                if self._running:
                    self._error = exc
                    self._running = False
                self._condition.notify_all()
        finally:
            with self._condition:
                self._condition.notify_all()

    def _decode_frame(self, frame: bytes):
        bayer = unpack_raw10(
            frame, self.config.width, self.config.height, self._row_bytes
        )
        # This is the owner's verified 1080p demosaic; do not substitute RGGB.
        color = self._cv2.cvtColor(bayer, self._cv2.COLOR_BayerGBRG2BGR)
        if self.config.hflip:
            color = self._cv2.flip(color, 1)
        if self.config.gamma != 1 or self.config.contrast != 1:
            color = self._cv2.LUT(color, self._color_lut)
        color = apply_bgr_gains(color, self.config.bgr_gains)
        return apply_saturation(color, self.config.saturation, self._cv2)

    def _raise_if_failed(self) -> None:
        if self._error is not None:
            raise RuntimeError(f"OV5647 capture failed: {self._error}") from self._error

    def preview_frame(self) -> bytes:
        with self._condition:
            self._raise_if_failed()
            if not self._running or self._preview_jpeg is None:
                raise RuntimeError("Camera is not started")
            return self._preview_jpeg

    def capture(self, dest) -> None:
        with self._capture_lock:
            with self._condition:
                self._raise_if_failed()
                if not self._running or self._latest_frame is None:
                    raise RuntimeError("Camera is not started")
                target_sequence = self._sequence + 1
                fresh = self._condition.wait_for(
                    lambda: (
                        self._sequence >= target_sequence
                        or self._error is not None
                        or not self._running
                    ),
                    timeout=5,
                )
                self._raise_if_failed()
                if not fresh or not self._running:
                    raise RuntimeError("Timed out waiting for a fresh camera frame")
                frame = self._latest_frame

            ok, encoded = self._cv2.imencode(
                ".jpg",
                frame,
                [self._cv2.IMWRITE_JPEG_QUALITY, self.config.capture_quality],
            )
            if not ok:
                raise RuntimeError("OpenCV could not encode the captured frame")
            path = Path(dest)
            temporary = path.with_name(f".{path.name}.tmp")
            try:
                temporary.write_bytes(encoded.tobytes())
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)

    def close(self) -> None:
        with self._lifecycle_lock:
            with self._condition:
                self._running = False
                process = self._process
                thread = self._thread
                self._condition.notify_all()
            if process is not None:
                stop_process(process)
            if thread is not None and thread is not threading.current_thread():
                thread.join(timeout=3)
            if process is not None:
                if process.stdout is not None:
                    process.stdout.close()
                if process.stderr is not None:
                    process.stderr.close()
            with self._condition:
                self._process = None
                self._thread = None
                self._preview_jpeg = None
                self._latest_frame = None
                self._sequence = 0
                self._error = None
                self._cv2 = None
                self._color_lut = None
                self._condition.notify_all()
