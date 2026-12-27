"""Pillow artwork for Busted! criminal records.

Only the derived card is written here.  The source photograph is opened
read-only and is never saved or modified.
"""

from __future__ import annotations

import os
import random
import re
import tempfile
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

CARD_SIZE = (1600, 1280)
NAVY = (8, 20, 38)
NAVY_LIGHT = (18, 39, 66)
PAPER = (239, 228, 205)
PAPER_LIGHT = (247, 238, 218)
INK = (25, 35, 48)
RED = (178, 35, 48)
BLUE = (35, 92, 164)
MUTED = (100, 96, 88)

_FONT_FILES = {
    False: (
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansMono-Regular.ttf",
        "DejaVuSansMono.ttf",
        "LiberationMono-Regular.ttf",
        "Courier New.ttf",
    ),
    True: (
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansMono-Bold.ttf",
        "DejaVuSansMono-Bold.ttf",
        "LiberationMono-Bold.ttf",
        "Courier New Bold.ttf",
    ),
}


@lru_cache(maxsize=64)
def _font(size: int, bold: bool = False):
    """Use a locally installed typewriter face, with a portable fallback."""
    for candidate in _FONT_FILES[bold]:
        try:
            return ImageFont.truetype(candidate, size=size)
        except (OSError, ValueError):
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow 10.0 compatibility
        return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    """Wrap text by rendered width rather than by a fixed character count."""
    lines: list[str] = []
    for paragraph in str(text).splitlines() or [""]:
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            if draw.textlength(candidate, font=font) <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


def _draw_wrapped(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    font,
    fill,
    max_width: int,
    spacing: int = 8,
) -> int:
    lines = _wrap_text(draw, text, font, max_width)
    draw.multiline_text(xy, "\n".join(lines), font=font, fill=fill, spacing=spacing)
    bbox = draw.multiline_textbbox(xy, "\n".join(lines), font=font, spacing=spacing)
    return bbox[3]


def _center_text(draw, y: int, text: str, font, fill, width: int = CARD_SIZE[0]):
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    draw.text(((width - text_width) / 2, y), text, font=font, fill=fill)


def _add_paper_texture(image: Image.Image) -> None:
    # A private fixed seed makes the artwork reproducible without consuming the
    # mode's crime/sentence random stream.
    rng = random.Random(2027)
    draw = ImageDraw.Draw(image)
    for _ in range(240):
        x = rng.randrange(35, CARD_SIZE[0] - 35)
        y = rng.randrange(195, CARD_SIZE[1] - 35)
        length = rng.randrange(8, 48)
        shade = rng.choice(((225, 213, 188), (248, 239, 219), (232, 220, 196)))
        draw.line((x, y, min(x + length, CARD_SIZE[0] - 35), y), fill=shade, width=1)


def _add_emergency_lighting(image: Image.Image) -> Image.Image:
    lighting = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(lighting)
    draw.ellipse((-260, -280, 500, 300), fill=(255, 35, 55, 90))
    draw.ellipse((1100, -300, 1900, 300), fill=(25, 105, 255, 100))
    draw.rectangle((0, 0, 22, image.height), fill=(255, 35, 55, 150))
    draw.rectangle((image.width - 22, 0, image.width, image.height), fill=(25, 105, 255, 150))
    draw.rectangle((28, 28, 785, 40), fill=(255, 45, 60, 220))
    draw.rectangle((815, 28, 1572, 40), fill=(35, 105, 255, 220))
    composited = Image.alpha_composite(image.convert("RGBA"), lighting)
    lighting.close()
    return composited.convert("RGB")


def _draw_height_lines(draw: ImageDraw.ImageDraw) -> None:
    # These are deliberately drawn before the photograph so the ruler remains
    # visible around its edges, like a real police height chart.
    for index, y in enumerate(range(275, 831, 55)):
        draw.line((82, y, 748, y), fill=(157, 151, 137), width=2)
        draw.line((82, y, 108, y), fill=INK, width=3)
        label = f'{6 - index * 0.5:.1f} ft'
        draw.text((88, y - 22), label, font=_font(16), fill=MUTED)
    draw.line((112, 260, 112, 835), fill=INK, width=3)
    draw.line((730, 260, 730, 835), fill=INK, width=3)


def _mugshot(photo_path: str | Path, size: tuple[int, int]) -> Image.Image:
    with Image.open(photo_path) as source:
        # exif_transpose and convert create derived images; source is only read.
        image = ImageOps.exif_transpose(source).convert("RGB")
    image = ImageOps.fit(
        image,
        size,
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.35),
    )
    image = ImageEnhance.Color(image).enhance(0.20)
    image = ImageEnhance.Contrast(image).enhance(1.08)
    # A very small cool tint keeps the photograph recognisable but forensic.
    tint = Image.new("RGB", image.size, (105, 130, 155))
    image = Image.blend(image, tint, 0.08)
    return image


def _stamp() -> Image.Image:
    stamp = Image.new("RGBA", (570, 190), (0, 0, 0, 0))
    draw = ImageDraw.Draw(stamp)
    draw.rounded_rectangle((10, 10, 560, 180), radius=12, outline=RED + (235,), width=10)
    draw.rounded_rectangle((24, 24, 546, 166), radius=8, outline=RED + (150,), width=3)
    font = _font(88, bold=True)
    bbox = draw.textbbox((0, 0), "BUSTED!", font=font)
    draw.text(
        ((570 - (bbox[2] - bbox[0])) / 2, 35),
        "BUSTED!",
        font=font,
        fill=RED + (245,),
        stroke_width=1,
        stroke_fill=RED + (245,),
    )
    # Deterministic scratches and ink gaps give the stamp a distressed texture.
    rng = random.Random(42)
    for _ in range(85):
        x = rng.randrange(18, 552)
        y = rng.randrange(18, 172)
        width = rng.randrange(2, 18)
        draw.line((x, y, min(x + width, 552), y), fill=(0, 0, 0, 0), width=rng.randrange(1, 4))
    return stamp.rotate(-11, resample=Image.Resampling.BICUBIC, expand=True)


def build_criminal_record(photo_path: str | Path, record: dict) -> Image.Image:
    """Build the complete record in memory; the caller owns the returned image."""
    canvas = Image.new("RGB", CARD_SIZE, NAVY)
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((28, 28, 1572, 1252), radius=8, fill=PAPER)
    _add_paper_texture(canvas)
    draw = ImageDraw.Draw(canvas)

    # Navy masthead and red/blue emergency lighting.
    draw.rectangle((28, 28, 1572, 190), fill=NAVY)
    canvas = _add_emergency_lighting(canvas)
    draw = ImageDraw.Draw(canvas)
    _center_text(draw, 62, "LIBERTY CITY POLICE DEPARTMENT", _font(38, True), PAPER_LIGHT)
    _center_text(draw, 119, "C R I M I N A L   R E C O R D", _font(27, True), (244, 194, 177))
    _center_text(draw, 157, "PARTY CRIMES DIVISION  •  NYE 2027", _font(17), (174, 198, 218))

    # Left: height chart and desaturated mugshot.
    draw.rounded_rectangle((70, 230, 760, 850), radius=4, fill=PAPER_LIGHT, outline=INK, width=3)
    _draw_height_lines(draw)
    mugshot = _mugshot(photo_path, (550, 460))
    canvas.paste(mugshot, (140, 285))
    mugshot.close()
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((140, 285, 690, 745), outline=NAVY, width=5)
    draw.text((140, 765), "MUGSHOT  /  KEEP THIS POSE", font=_font(22, True), fill=INK)
    draw.text((140, 803), "ORIGINAL PHOTO PRESERVED SEPARATELY", font=_font(15), fill=MUTED)

    # Right: case details on warm paper.
    draw.rounded_rectangle((800, 230, 1530, 850), radius=4, fill=PAPER_LIGHT, outline=INK, width=3)
    draw.text((840, 270), "CASE #" + str(record["case_number"]), font=_font(29, True), fill=INK)
    draw.line((840, 320, 1490, 320), fill=(170, 157, 135), width=2)
    draw.text((840, 350), "WANTED LEVEL", font=_font(23, True), fill=MUTED)
    draw.text((840, 392), str(record["wanted_stars"]), font=_font(50, True), fill=RED)
    draw.text((840, 475), "BAIL", font=_font(23, True), fill=MUTED)
    draw.text((840, 515), str(record["bail_formatted"]), font=_font(44, True), fill=INK)
    draw.text((840, 600), "POSE INSTRUCTION", font=_font(19, True), fill=MUTED)
    _draw_wrapped(
        draw,
        (840, 632),
        str(record.get("pose", "")),
        _font(20),
        INK,
        640,
        spacing=5,
    )

    # Large distressed stamp, kept clear of the charges and sentence below.
    stamp = _stamp()
    canvas.paste(stamp, (935, 690), stamp)
    stamp.close()
    draw = ImageDraw.Draw(canvas)

    # Charges and sentence are part of the JPEG, not just the web UI.
    draw.rounded_rectangle((70, 890, 1530, 1045), radius=4, fill=PAPER_LIGHT, outline=INK, width=3)
    draw.text((100, 912), "CHARGES", font=_font(23, True), fill=RED)
    _draw_wrapped(draw, (100, 955), str(record["crime"]), _font(31, True), INK, 1390, spacing=7)

    draw.rounded_rectangle((70, 1075, 1530, 1215), radius=4, fill=PAPER_LIGHT, outline=INK, width=3)
    draw.text((100, 1097), "SENTENCE", font=_font(23, True), fill=RED)
    _draw_wrapped(draw, (100, 1140), str(record["sentence"]), _font(29), INK, 1390, spacing=7)
    _center_text(draw, 1230, "LCPD  •  OFFLINE RECORD  •  CASE CLOSED (ALLEGEDLY)", _font(15), MUTED)
    return canvas


def _safe_case_slug(case_number: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", str(case_number)).strip("-")
    return slug[:48] or "case"


def save_criminal_record(
    photo_path: str | Path,
    record: dict,
    records_dir: str | Path,
    destination: str | Path | None = None,
) -> Path:
    """Atomically save a unique JPEG record and return its final path.

    The temporary file lives beside the destination, so os.replace is atomic
    even on filesystems where a cross-directory rename would not be.
    """
    directory = Path(records_dir)
    directory.mkdir(parents=True, exist_ok=True)
    if destination is None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        unique = uuid.uuid4().hex[:12]
        base = f"{stamp}_busted_{_safe_case_slug(record['case_number'])}_{unique}"
        destination = directory / f"{base}.jpg"
        suffix = 2
        # UUIDs are unique in normal operation.  The existence check also
        # protects uniqueness when a test or an unusual platform repeats one.
        while destination.exists() or destination.is_symlink():
            destination = directory / f"{base}_{suffix}.jpg"
            suffix += 1
    else:
        destination = Path(destination)
        if destination.parent != directory:
            raise ValueError("destination must be inside records_dir")
        destination.parent.mkdir(parents=True, exist_ok=True)

    image = build_criminal_record(photo_path, record)
    temporary = None
    try:
        fd, temporary_name = tempfile.mkstemp(
            prefix=f".{destination.stem}.", suffix=".tmp.jpg", dir=directory
        )
        temporary = Path(temporary_name)
        os.close(fd)
        image.save(temporary, format="JPEG", quality=93, subsampling=0)
        os.replace(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        image.close()
    return destination


# Short alias for callers that prefer the mode-oriented name.
save_record = save_criminal_record
