"""Local MediaPipe person masks for Frames mode."""

import logging
import threading
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageOps

from . import ASSET_DIR, get_frame

log = logging.getLogger(__name__)
MODEL = Path(__file__).resolve().parents[1] / "models/selfie-landscape.onnx"


@lru_cache(maxsize=2)
def _scene(frame_id, size):
    path = ASSET_DIR.parent / "backgrounds" / (get_frame(frame_id).id + ".jpg")
    with Image.open(path) as source:
        return ImageOps.fit(source.convert("RGB"), size, method=Image.Resampling.BILINEAR)


class Background:
    def __init__(self):
        self._lock = threading.Lock()
        self._net = None
        try:
            import cv2
            import numpy as np
            self.cv = cv2
            self.np = np
            self._net = cv2.dnn.readNetFromONNX(str(MODEL))
        except (ImportError, AttributeError, OSError):
            log.warning("Virtual backgrounds unavailable", exc_info=True)
        except cv2.error:
            log.exception("Could not load background model")

    @property
    def available(self):
        return self._net is not None

    def _infer(self, rgb):
        blob = self.cv.dnn.blobFromImage(rgb, 1 / 255, (256, 144))
        # OpenCV DNN mutates its input and buffers on each pass.
        with self._lock:
            self._net.setInput(blob)
            return self._net.forward()[0, 0].copy()

    def _mask(self, rgb, final):
        cv = self.cv
        height, width = rgb.shape[:2]
        mask = self._infer(rgb)
        if final:
            flipped = self._infer(cv.flip(rgb, 1))
            mask = (mask + cv.flip(flipped, 1)) * 0.5
        if cv.countNonZero((mask > 0.65).astype("uint8")) < mask.size * 0.005:
            return None

        # Refine the saved matte against the actual photo's edges, including hair.
        if final and hasattr(getattr(cv, "ximgproc", None), "guidedFilter"):
            guide_size = (min(width, 960), min(height, 540))
            guide = cv.cvtColor(cv.resize(rgb, guide_size), cv.COLOR_RGB2GRAY)
            mask = cv.ximgproc.guidedFilter(guide, cv.resize(mask, guide_size), 5, 80)
        mask = self.np.clip((mask - 0.12) / 0.76, 0, 1)
        return cv.resize((mask * 255).astype("uint8"), (width, height))

    def preview(self, jpeg, frame_id):
        cv = self.cv
        try:
            bgr = cv.imdecode(self.np.frombuffer(jpeg, dtype="uint8"), cv.IMREAD_COLOR)
            rgb = cv.cvtColor(bgr, cv.COLOR_BGR2RGB)
            mask = self._mask(rgb, final=False)
            if mask is not None:
                scene = _scene(frame_id, (rgb.shape[1], rgb.shape[0]))
                composite = Image.composite(Image.fromarray(rgb), scene, Image.fromarray(mask))
                output = cv.cvtColor(self.np.asarray(composite), cv.COLOR_RGB2BGR)
                ok, data = cv.imencode(".jpg", output, [cv.IMWRITE_JPEG_QUALITY, 82])
                if ok:
                    return data.tobytes()
        except (cv.error, OSError, ValueError):
            log.warning("Background preview failed", exc_info=True)
        return jpeg

    def replace(self, photo, frame_id):
        try:
            image = ImageOps.exif_transpose(photo).convert("RGB")
            mask = self._mask(self.np.asarray(image), final=True)
            if mask is not None:
                return Image.composite(image, _scene(frame_id, image.size), Image.fromarray(mask))
        except (self.cv.error, OSError, ValueError):
            log.exception("Background replacement failed")
        return None
