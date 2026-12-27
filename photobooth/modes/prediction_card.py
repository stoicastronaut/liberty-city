"""Pillow rendering for the offline 2027 Predictions tarot card."""

import os
import random
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

WIDTH = 1200
HEIGHT = 1800
GOLD = "#d8b75a"
PALE_GOLD = "#f3dfa0"
IVORY = "#f7efdc"
MUTED = "#b9b4cb"
MIDNIGHT = "#090d27"
PURPLE = "#2b1048"

_FONT_PATHS = {
    False: (
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSerif-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSerif.ttf",
    ),
    True: (
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSerifBold.ttf",
    ),
}


@lru_cache(maxsize=64)
def _font(size: int, bold: bool = False):
    for candidate in _FONT_PATHS[bold]:
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    lines = []
    for paragraph in str(text).splitlines() or [""]:
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        line = words[0]
        for word in words[1:]:
            candidate = f"{line} {word}"
            if draw.textlength(candidate, font=font) <= max_width:
                line = candidate
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


def _fitted_lines(draw, text, max_width, max_lines, start_size, minimum_size, bold=False):
    for size in range(start_size, minimum_size - 1, -2):
        font = _font(size, bold)
        lines = _wrap(draw, text, font, max_width)
        if len(lines) <= max_lines:
            return font, lines
    font = _font(minimum_size, bold)
    return font, _wrap(draw, text, font, max_width)[:max_lines]


def _center(draw, y, text, font, fill=IVORY):
    draw.text((WIDTH // 2, y), text, font=font, fill=fill, anchor="mt")


def _center_lines(draw, y, lines, font, fill=IVORY, line_height=None):
    line_height = line_height or font.size + 10
    for index, line in enumerate(lines):
        _center(draw, y + index * line_height, line, font, fill)


def _celestial_divider(draw, y):
    """Draw symbols directly so saved cards never depend on symbol fonts."""
    center = WIDTH // 2
    for x in (center - 75, center + 75):
        draw.polygon(
            [
                (x, y - 14),
                (x + 4, y - 4),
                (x + 14, y),
                (x + 4, y + 4),
                (x, y + 14),
                (x - 4, y + 4),
                (x - 14, y),
                (x - 4, y - 4),
            ],
            fill=GOLD,
        )
    draw.arc(
        (center - 18, y - 18, center + 18, y + 18),
        50,
        310,
        fill=GOLD,
        width=4,
    )
    draw.arc(
        (center - 7, y - 15, center + 19, y + 15),
        70,
        290,
        fill=PALE_GOLD,
        width=2,
    )


@lru_cache(maxsize=1)
def _base_card() -> Image.Image:
    gradient = Image.linear_gradient("L").resize((WIDTH, HEIGHT))
    card = ImageOps.colorize(gradient, black=MIDNIGHT, white=PURPLE).convert("RGBA")

    glow = Image.new("RGBA", card.size, (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    glow_draw.ellipse((-280, -330, 760, 650), fill=(112, 45, 165, 90))
    glow_draw.ellipse((700, 1050, 1500, 1950), fill=(78, 38, 145, 65))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    card = Image.alpha_composite(card, glow)

    draw = ImageDraw.Draw(card)
    rng = random.Random(2027)
    for _ in range(115):
        x = rng.randint(55, WIDTH - 55)
        y = rng.randint(45, HEIGHT - 45)
        radius = rng.choice((1, 1, 2, 2, 3))
        colour = rng.choice((GOLD, PALE_GOLD, "#8f80b8", "#6f638f"))
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=colour)

    # Fine constellations and celestial corners remain subordinate to the reading.
    constellations = [
        [(85, 300), (145, 250), (205, 292), (250, 210)],
        [(950, 250), (1010, 195), (1070, 245), (1120, 170)],
        [(75, 1320), (120, 1270), (175, 1305)],
        [(1025, 1390), (1080, 1325), (1130, 1370)],
    ]
    for points in constellations:
        draw.line(points, fill="#75638e", width=2)
        for x, y in points:
            draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill=GOLD)

    draw.arc((65, 65, 215, 215), 35, 305, fill=GOLD, width=3)
    draw.arc((98, 82, 205, 190), 40, 300, fill=PALE_GOLD, width=2)
    draw.arc((985, 65, 1135, 215), 235, 145, fill=GOLD, width=3)
    draw.ellipse((1080, 92, 1100, 112), fill=PALE_GOLD)

    draw.rounded_rectangle((32, 32, WIDTH - 32, HEIGHT - 32), 24, outline=GOLD, width=3)
    draw.rounded_rectangle((48, 48, WIDTH - 48, HEIGHT - 48), 18, outline="#75638e", width=1)
    for x, y in ((32, 32), (WIDTH - 32, 32), (32, HEIGHT - 32), (WIDTH - 32, HEIGHT - 32)):
        draw.polygon(
            [(x, y - 13), (x + 13, y), (x, y + 13), (x - 13, y)],
            fill=GOLD,
        )
    return card


def render_fortune_card(photo_path, fortune: dict) -> Image.Image:
    """Return a new RGBA card; the source photograph is only ever read."""
    card = _base_card().copy()
    draw = ImageDraw.Draw(card)

    _center(draw, 78, "LIBERTY CITY  •  NYE", _font(25, True), GOLD)
    _center(draw, 122, "YOUR 2027 FORECAST", _font(52, True), PALE_GOLD)
    _celestial_divider(draw, 198)

    title_font, title_lines = _fitted_lines(
        draw,
        str(fortune["personality_title"]).upper(),
        1000,
        2,
        41,
        29,
        True,
    )
    _center_lines(draw, 250, title_lines, title_font, IVORY, 49)

    photo_box = (140, 370, 1060, 870)
    draw.rounded_rectangle(
        (photo_box[0] - 10, photo_box[1] - 10, photo_box[2] + 10, photo_box[3] + 10),
        12,
        fill="#11132f",
        outline=GOLD,
        width=3,
    )
    with Image.open(photo_path) as source:
        photo = ImageOps.exif_transpose(source).convert("RGB")
    try:
        fitted = ImageOps.fit(
            photo, (photo_box[2] - photo_box[0], photo_box[3] - photo_box[1]),
            method=Image.Resampling.LANCZOS,
        )
        card.paste(fitted, (photo_box[0], photo_box[1]))
        fitted.close()
    finally:
        photo.close()
    draw = ImageDraw.Draw(card)
    draw.rectangle(photo_box, outline=PALE_GOLD, width=2)

    scores = fortune["scores"]
    for index, name in enumerate(("love", "money", "luck", "drama")):
        y = 920 + index * 65
        value = max(0, min(100, int(scores[name])))
        draw.text((140, y), name.upper(), font=_font(23, True), fill=IVORY)
        draw.rounded_rectangle((355, y + 3, 965, y + 24), 10, fill="#17152f", outline="#75638e", width=2)
        fill_width = round(606 * value / 100)
        if fill_width:
            draw.rounded_rectangle(
                (358, y + 6, 358 + fill_width, y + 21),
                7,
                fill=GOLD if name != "drama" else "#c983b8",
            )
        draw.text((1060, y - 2), f"{value}%", font=_font(25, True), fill=PALE_GOLD, anchor="rt")

    _center(draw, 1180, "THE STARS FORESEE", _font(22, True), GOLD)
    prediction_font, prediction_lines = _fitted_lines(
        draw, fortune["prediction"], 930, 4, 34, 26
    )
    _center_lines(draw, 1225, prediction_lines, prediction_font, IVORY, 43)

    _center(draw, 1415, "YOUR CELESTIAL DETAILS", _font(22, True), GOLD)
    selected = fortune["selected_attributes"]
    for index, attribute in enumerate(selected[:4]):
        column = index % 2
        row = index // 2
        x = 140 + column * 480
        y = 1460 + row * 125
        draw.rounded_rectangle((x, y, x + 440, y + 108), 10, fill="#11132f", outline="#75638e", width=2)
        draw.text((x + 18, y + 12), str(attribute["label"]).upper(), font=_font(17, True), fill=GOLD)
        value_font, value_lines = _fitted_lines(
            draw, str(attribute["value"]), 404, 2, 25, 19
        )
        for line_index, line in enumerate(value_lines):
            draw.text(
                (x + 18, y + 43 + line_index * 29),
                line,
                font=value_font,
                fill=IVORY,
            )

    _center(draw, 1730, "THE UNIVERSE IS ONLY PLAYING", _font(19), MUTED)
    return card


def save_fortune_card(photo_path, fortune: dict, cards_dir) -> Path:
    """Atomically save a uniquely named JPEG beside other runtime cards."""
    cards_dir = Path(cards_dir)
    cards_dir.mkdir(parents=True, exist_ok=True)
    card = render_fortune_card(photo_path, fortune)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    destination = cards_dir / f"{stamp}_predictions_{uuid.uuid4().hex}.jpg"
    temporary = destination.with_name(f".{destination.stem}.{uuid.uuid4().hex}.tmp.jpg")
    try:
        card.convert("RGB").save(
            temporary, format="JPEG", quality=94, optimize=True
        )
        with temporary.open("rb") as handle:
            os.fsync(handle.fileno())
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
        card.close()
    return destination
