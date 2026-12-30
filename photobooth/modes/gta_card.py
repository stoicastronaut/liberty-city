"""Render a neon Liberty City character-match card for GTA captures."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageFont, ImageOps

WIDTH, HEIGHT = 1920, 1080
CARD_SIZE = (832, 468)
CARD_Y = 270
USER_CARD_X = 64
CHARACTER_CARD_X = 1024
PINK = "#fd479c"
CYAN = "#63daff"
ORANGE = "#ffb35c"
IVORY = "#f7eedb"
INK = "#070b1b"


def _load_font(size, *, bold=False, italic=False, display=False):
    if display:
        candidates = (
            "/usr/share/fonts/truetype/noto/NotoSansDisplay-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        )
    elif bold:
        candidates = (
            "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        )
    elif italic:
        candidates = (
            "/usr/share/fonts/truetype/noto/NotoSans-Italic.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf",
        )
    else:
        candidates = (
            "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        )
    for candidate in candidates:
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size=size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _fit_font(text, max_width, *, start, minimum=36, display=True):
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    for size in range(start, minimum - 1, -2):
        font = _load_font(size, bold=True, display=display)
        if draw.textlength(text, font=font) <= max_width:
            return font
    return _load_font(minimum, bold=True, display=display)


def _wrap_text(draw, text, font, max_width):
    lines = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if current and draw.textlength(candidate, font=font) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _gradient(size, colors=(PINK, ORANGE, CYAN)):
    strip = Image.new("RGB", (len(colors), 1))
    strip.putdata([ImageColor.getrgb(color) for color in colors])
    return strip.resize(size, Image.Resampling.BICUBIC)


def _gradient_text(canvas, xy, text, font, *, anchor):
    shadow = ImageDraw.Draw(canvas)
    shadow.text(
        (xy[0] + 4, xy[1] + 5),
        text,
        font=font,
        anchor=anchor,
        fill=INK,
    )
    mask = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(mask).text(xy, text, font=font, anchor=anchor, fill=255)
    canvas.paste(_gradient(canvas.size), (0, 0), mask)


def _load_rgb(path):
    with Image.open(path) as source:
        return ImageOps.exif_transpose(source).convert("RGB")


def _background(user, character):
    user_blur = ImageOps.fit(
        user, (WIDTH, HEIGHT), method=Image.Resampling.LANCZOS
    ).filter(ImageFilter.GaussianBlur(42))
    character_blur = ImageOps.fit(
        character, (WIDTH, HEIGHT), method=Image.Resampling.LANCZOS
    ).filter(ImageFilter.GaussianBlur(42))
    mask = Image.new("L", (WIDTH, 1))
    values = []
    for x in range(WIDTH):
        amount = max(0.0, min(1.0, (x / WIDTH - 0.25) / 0.5))
        values.append(round(255 * amount * amount * (3 - 2 * amount)))
    mask.putdata(values)
    mask = mask.resize((WIDTH, HEIGHT))
    background = Image.composite(character_blur, user_blur, mask)
    background = Image.blend(background, Image.new("RGB", background.size, INK), 0.52)

    overlay = Image.new("RGBA", background.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.polygon(
        [(0, 940), (680, 0), (840, 0), (160, HEIGHT)],
        fill=(253, 71, 156, 30),
    )
    draw.polygon(
        [(1120, HEIGHT), (1920, 180), (1920, 340), (1280, HEIGHT)],
        fill=(99, 218, 255, 25),
    )
    for y in range(0, HEIGHT, 6):
        draw.line((0, y, WIDTH, y), fill=(255, 255, 255, 5), width=1)
    return Image.alpha_composite(background.convert("RGBA"), overlay).convert("RGB")


def _paste_card(canvas, image, x, *, border, label):
    fitted = ImageOps.fit(
        image, CARD_SIZE, method=Image.Resampling.LANCZOS
    )
    mask = Image.new("L", CARD_SIZE, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, CARD_SIZE[0] - 1, CARD_SIZE[1] - 1),
        radius=24,
        fill=255,
    )
    canvas.paste(fitted, (x, CARD_Y), mask)

    draw = ImageDraw.Draw(canvas, "RGBA")
    box = (x, CARD_Y, x + CARD_SIZE[0], CARD_Y + CARD_SIZE[1])
    draw.rounded_rectangle(box, radius=24, outline=border, width=5)
    draw.rounded_rectangle(
        (box[0] - 7, box[1] - 7, box[2] + 7, box[3] + 7),
        radius=30,
        outline=(255, 255, 255, 45),
        width=2,
    )

    font = _load_font(23, bold=True)
    label_box = draw.textbbox((0, 0), label, font=font)
    label_width = label_box[2] - label_box[0]
    label_height = label_box[3] - label_box[1]
    left = x + 20
    top = CARD_Y + 20
    draw.rounded_rectangle(
        (left, top, left + label_width + 28, top + label_height + 22),
        radius=10,
        fill=(7, 11, 27, 205),
        outline=border,
        width=2,
    )
    draw.text((left + 14, top + 9), label, font=font, fill=IVORY)


def _match_badge(canvas):
    center_x = WIDTH // 2
    center_y = CARD_Y + CARD_SIZE[1] // 2
    draw = ImageDraw.Draw(canvas, "RGBA")
    draw.ellipse(
        (center_x - 65, center_y - 65, center_x + 65, center_y + 65),
        fill=PINK,
    )
    draw.ellipse(
        (center_x - 57, center_y - 57, center_x + 57, center_y + 57),
        fill=CYAN,
    )
    draw.ellipse(
        (center_x - 50, center_y - 50, center_x + 50, center_y + 50),
        fill=INK,
    )
    draw.polygon(
        [
            (center_x, center_y - 31),
            (center_x + 9, center_y - 22),
            (center_x, center_y - 13),
            (center_x - 9, center_y - 22),
        ],
        fill=ORANGE,
    )
    draw.text(
        (center_x, center_y + 10),
        "MATCH",
        font=_load_font(20, bold=True),
        anchor="mm",
        fill=IVORY,
    )


def render_match_card(photo_path, character_image_path, character):
    """Return a 1920×1080 RGB image containing both widescreen artworks."""
    user = _load_rgb(photo_path)
    character_image = _load_rgb(character_image_path)
    try:
        canvas = _background(user, character_image)

        shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        shadow_draw = ImageDraw.Draw(shadow)
        for x in (USER_CARD_X, CHARACTER_CARD_X):
            shadow_draw.rounded_rectangle(
                (
                    x + 10,
                    CARD_Y + 16,
                    x + CARD_SIZE[0] + 10,
                    CARD_Y + CARD_SIZE[1] + 16,
                ),
                radius=28,
                fill=(0, 0, 0, 175),
            )
        shadow = shadow.filter(ImageFilter.GaussianBlur(18))
        canvas = Image.alpha_composite(canvas.convert("RGBA"), shadow).convert("RGB")

        _paste_card(canvas, user, USER_CARD_X, border=CYAN, label="YOU")
        _paste_card(
            canvas,
            character_image,
            CHARACTER_CARD_X,
            border=PINK,
            label="GTA VI CHARACTER",
        )
        _match_badge(canvas)

        draw = ImageDraw.Draw(canvas, "RGBA")
        draw.text(
            (USER_CARD_X, 46),
            "LIBERTY CITY  //  CHARACTER MATCH",
            font=_load_font(26, bold=True),
            anchor="lt",
            fill=CYAN,
        )
        _gradient_text(
            canvas,
            (USER_CARD_X, 92),
            "YOU ARE...",
            _load_font(86, bold=True, display=True),
            anchor="lt",
        )
        draw = ImageDraw.Draw(canvas, "RGBA")
        draw.text(
            (WIDTH - USER_CARD_X, 60),
            character.get("game", "GTA VI").upper(),
            font=_load_font(64, bold=True, display=True),
            anchor="rt",
            fill=IVORY,
        )
        draw.text(
            (WIDTH - USER_CARD_X, 142),
            "NYE 2027 EDITION",
            font=_load_font(22, bold=True),
            anchor="rt",
            fill=ORANGE,
        )

        name = character["name"].upper()
        name_font = _fit_font(name, 1760, start=76, minimum=44)
        _gradient_text(canvas, (WIDTH // 2, 790), name, name_font, anchor="mt")

        draw = ImageDraw.Draw(canvas, "RGBA")
        quote_font = _load_font(32, italic=True)
        quote_lines = _wrap_text(
            draw, f"“{character['quote']}”", quote_font, 1600
        )
        for index, line in enumerate(quote_lines[:2]):
            draw.text(
                (WIDTH // 2, 902 + index * 42),
                line,
                font=quote_font,
                anchor="mt",
                fill=(247, 238, 223, 235),
            )

        draw.line((64, 1008, WIDTH - 64, 1008), fill=(99, 218, 255, 75), width=2)
        draw.text(
            (WIDTH // 2, 1040),
            "LIBERTY CITY PHOTO BOOTH  //  NYE 2027",
            font=_load_font(20, bold=True),
            anchor="mm",
            fill=(199, 210, 232, 220),
        )
        return canvas
    finally:
        user.close()
        character_image.close()


def _character_image(static_root, character):
    slug = character.get("id", "")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise ValueError("Invalid GTA character id")
    assets = (Path(static_root) / "img" / "gta-vi").resolve()
    candidate = (assets / f"{slug}.jpg").resolve()
    if candidate.parent != assets or not candidate.is_file():
        raise ValueError("GTA character artwork is unavailable")
    return candidate


def save_match_card(photo_path, character, storage, static_root):
    """Atomically save a match card beneath data/photos/gta/matches/."""
    artwork = _character_image(static_root, character)
    card = render_match_card(photo_path, artwork, character)
    directory = storage.mode_dir("gta", "matches")
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    destination = directory / f"{stamp}_gta_match_{uuid.uuid4().hex[:8]}.jpg"
    temporary = destination.with_name(f".{destination.stem}.{uuid.uuid4().hex}.tmp.jpg")
    try:
        card.save(temporary, format="JPEG", quality=95, optimize=True)
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
        card.close()
    return destination
