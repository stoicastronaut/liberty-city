import logging
import math
from pathlib import Path

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None


log = logging.getLogger(__name__)
MODEL_DIR = Path(__file__).resolve().parents[1] / "models"
MIN_CONFIDENCE = 0.75


class FaceMatcher:
    """Choose a character pool from one face, or leave the draw unrestricted."""

    def __init__(self):
        self.detector = None
        if cv2 is None:
            log.warning("GTA matching needs OpenCV. Using the full cast.")
            return
        try:
            self.classifier = cv2.dnn.readNetFromONNX(
                str(MODEL_DIR / "tinylens-gender-small.onnx")
            )
            self.detector = cv2.FaceDetectorYN.create(
                str(MODEL_DIR / "face_detection_yunet_2023mar.onnx"),
                "", (480, 270), score_threshold=0.8,
            )
        except (AttributeError, cv2.error):
            log.exception("Could not load GTA models. Using the full cast.")

    def match(self, photo_path: str) -> str | None:
        photo = Path(photo_path)
        log.debug("GTA analysis photo=%s", photo.name)
        if self.detector is None:
            log.debug("GTA fallback reason=models_unavailable")
            return None
        if not photo.is_file():
            log.debug("GTA fallback reason=missing_photo")
            return None
        try:
            # Half-resolution JPEG decoding keeps even large captures cheap on the Pi.
            image = cv2.imread(photo_path, cv2.IMREAD_REDUCED_COLOR_2)
            if image is None:
                log.debug("GTA fallback reason=unreadable_photo")
                return None
            crop = self._single_face(image)
            if crop is None:
                return None
            return self._classify(crop)
        except cv2.error:
            log.exception("GTA face analysis failed. Using the full cast.")
            return None

    def _single_face(self, image):
        height, width = image.shape[:2]
        scale = min(1.0, 480 / max(height, width))
        preview = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        self.detector.setInputSize(preview.shape[1::-1])
        _, faces = self.detector.detect(preview)
        count = 0 if faces is None else len(faces)
        if count != 1:
            log.debug(
                "GTA fallback faces=%d reason=%s",
                count, "no_face" if count == 0 else "multiple_faces",
            )
            return None

        # TinyLens expects a square face crop with a margin on all sides.
        x, y, w, h = faces[0, :4] / scale
        log.debug(
            "GTA faces=1 detector=%.1f%% decoded=%dx%d face=%.0fx%.0f",
            faces[0, -1] * 100, width, height, w, h,
        )
        if min(w, h) < 32:
            log.debug("GTA fallback reason=face_too_small")
            return None
        side = min(round(max(w, h) * 1.4), width, height)
        left = min(max(0, round(x + (w - side) / 2)), width - side)
        top = min(max(0, round(y + (h - side) / 2)), height - side)
        log.debug("GTA crop left=%d top=%d size=%dx%d", left, top, side, side)
        return image[top:top + side, left:left + side]

    def _classify(self, crop) -> str | None:
        blob = cv2.dnn.blobFromImage(crop, 1 / 255, (224, 224), swapRB=True)
        blob -= np.array([0.485, 0.456, 0.406], dtype=np.float32)[:, None, None]
        blob /= np.array([0.229, 0.224, 0.225], dtype=np.float32)[:, None, None]
        self.classifier.setInput(blob)
        female, male = self.classifier.forward().ravel()
        margin = float(female) - float(male)
        if not math.isfinite(margin):
            log.debug("GTA fallback reason=invalid_scores")
            return None
        # Binary softmax with a non-positive exponent to avoid overflow.
        confidence = 1 / (1 + math.exp(-abs(margin)))
        female_score = confidence if margin > 0 else 1 - confidence
        log.debug(
            "GTA estimate female=%.2f%% male=%.2f%% threshold=%.0f%%",
            100 * female_score, 100 * (1 - female_score), 100 * MIN_CONFIDENCE,
        )
        if confidence < MIN_CONFIDENCE:
            log.debug("GTA fallback reason=low_confidence")
            return None
        return "women" if margin > 0 else "men"
