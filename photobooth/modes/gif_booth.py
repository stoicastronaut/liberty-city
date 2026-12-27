"""Record a short burst from the running preview and encode it off the request thread."""

import io
import logging
import random
import threading
import time
import uuid
from datetime import datetime, timezone

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .base import Mode

log = logging.getLogger(__name__)
FPS = 12
SECONDS = 3
SIZE = (640, 360)
STYLES = {
    "boomerang": ("Boomerang", "Forward and back"),
    "classic": ("Classic GIF", "Continuous loop"),
    "fast-forward": ("Fast Forward", "Double speed"),
}
CHALLENGES = (
    "Celebrate like you just won the lottery!",
    "Throw an imaginary stack of money!",
    "Dance like nobody’s watching!",
    "Act out a dramatic soap opera scene!",
    "React to an explosion in slow motion!",
    "Blow a kiss to your future self!",
    "Pretend the floor is lava!",
    "Celebrate the arrival of 2027!",
    "Show us your most embarrassing dance move!",
)


class GifBoothMode(Mode):
    id = "gif-booth"
    name = "GIF Booth"
    recording_styles = STYLES
    default_style = "boomerang"

    def __init__(self):
        self._last_challenge = None

    def instructions(self):
        choices = [item for item in CHALLENGES if item != self._last_challenge]
        self._last_challenge = random.choice(choices)
        return {
            "challenge": self._last_challenge,
            "styles": [
                {"id": key, "name": name, "description": description}
                for key, (name, description) in STYLES.items()
            ],
            "duration": SECONDS,
        }


def _new_year_stamp():
    stamp = Image.new("RGBA", (126, 35))
    draw = ImageDraw.Draw(stamp)
    draw.rounded_rectangle((0, 0, 125, 34), radius=5, fill="#120f2b")
    draw.rectangle((9, 8, 12, 26), fill="#fd479c")
    draw.rectangle((15, 8, 18, 26), fill="#63daff")
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 16)
    except OSError:
        font = ImageFont.load_default()
    draw.text((72, 17), "NYE 2027", anchor="mm", fill="white", font=font)
    return stamp


def _decode(jpeg, stamp):
    with Image.open(io.BytesIO(jpeg)) as source:
        frame = ImageOps.fit(source.convert("RGB"), SIZE, method=Image.Resampling.BILINEAR)
    if stamp is not None:
        frame.paste(stamp, (500, 311), stamp)
    return frame


def _encode(frames, style, destination):
    # A shared palette keeps colours stable and avoids 36 full-size palette searches.
    samples = Image.new("RGB", (80, 45 * len(frames)))
    for index, frame in enumerate(frames):
        samples.paste(frame.resize((80, 45)), (0, 45 * index))
    palette = samples.quantize(colors=256)
    sequence = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    if style == "boomerang":
        sequence.extend(sequence[-2:0:-1])  # Don't pause at either turnaround.

    # GIF stores centiseconds. Round timestamps, so the rounding errors don't add up.
    rate = FPS * 2 if style == "fast-forward" else FPS
    ticks = [round(i * 100 / rate) for i in range(len(sequence) + 1)]
    delays = [(end - start) * 10 for start, end in zip(ticks, ticks[1:])]
    sequence[0].save(
        destination, format="GIF", save_all=True, append_images=sequence[1:],
        loop=0, duration=delays, optimize=False,
    )


class GifRecording:
    """One cancellable take. Only this worker owns the captured frames."""

    def __init__(self, camera, storage, style, stamp):
        self.camera = camera
        self.storage = storage
        self.style = style
        self.stamp = stamp
        self._cancelled = threading.Event()
        self._publish_lock = threading.Lock()
        self.encoding = threading.Event()
        self.done = threading.Event()
        self.result = None
        self.started = time.monotonic()
        threading.Thread(target=self._run, name="gif-booth", daemon=True).start()

    def cancel(self):
        with self._publish_lock:
            self._cancelled.set()

    def progress(self):
        return {
            "duration": SECONDS,
            "elapsed": min(SECONDS, time.monotonic() - self.started),
        }

    def _run(self):
        try:
            samples = []
            for index in range(FPS * SECONDS):
                deadline = self.started + index / FPS
                if self._cancelled.wait(max(0, deadline - time.monotonic())):
                    return
                samples.append(self.camera.preview_frame())
            if self._cancelled.wait(max(0, self.started + SECONDS - time.monotonic())):
                return
            self.encoding.set()
            stamp = _new_year_stamp() if self.stamp else None
            frames = [_decode(sample, stamp) for sample in samples]
            if not self._cancelled.is_set():
                self.result = self._save(frames)
        except Exception:
            log.exception("GIF recording failed")
            self.result = {"error": "Couldn’t save this GIF. Please try again."}
        finally:
            self.done.set()

    def _save(self, frames):
        now = datetime.now(timezone.utc)
        stem = f"{now:%Y%m%d-%H%M%S}_{uuid.uuid4().hex[:12]}"
        root = self.storage.mode_dir(GifBoothMode.id)
        gif = root / "gifs" / f"{stem}.gif"
        thumb = root / "thumbnails" / f"{stem}.jpg"
        gif.parent.mkdir(parents=True, exist_ok=True)
        thumb.parent.mkdir(parents=True, exist_ok=True)
        pending_gif = gif.with_suffix(".tmp")
        pending_thumb = thumb.with_suffix(".tmp")
        result = {
            "style": self.style,
            "style_name": STYLES[self.style][0],
            "stamp": self.stamp,
            "gif_url": f"/api/gif-booth/gifs/{gif.name}",
            "thumbnail_url": f"/api/gif-booth/thumbnails/{thumb.name}",
        }
        try:
            _encode(frames, self.style, pending_gif)
            frames[0].resize((320, 180)).save(pending_thumb, format="JPEG", quality=88)
            with self._publish_lock:
                if self._cancelled.is_set():
                    return None
                pending_thumb.replace(thumb)
                pending_gif.replace(gif)
                self.storage.save_metadata({
                    "timestamp": now.isoformat(),
                    "mode": GifBoothMode.id,
                    "record_type": "gif",
                    "gif": gif.relative_to(self.storage.root).as_posix(),
                    "thumbnail": thumb.relative_to(self.storage.root).as_posix(),
                    "result": result,
                })
            return result
        except Exception:
            gif.unlink(missing_ok=True)
            thumb.unlink(missing_ok=True)
            raise
        finally:
            pending_gif.unlink(missing_ok=True)
            pending_thumb.unlink(missing_ok=True)
