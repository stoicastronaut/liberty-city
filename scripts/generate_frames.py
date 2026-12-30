"""Regenerate the built-in frame overlays and selection thumbnails.

Run from the repository with:
    PYTHONPATH=. .venv/bin/python scripts/generate_frames.py
"""

import math
import random
import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from photobooth.frames import FRAMES, composite_frame

SIZE = (1920, 1080)
GOLD = (201, 176, 126, 255)
IVORY = (245, 237, 224, 255)
NAVY = (10, 15, 30, 255)
PINK = (233, 99, 155, 255)
TEAL = (143, 216, 207, 255)


@lru_cache(maxsize=None)
def _font(size, serif=False, regular=False):
    if serif:
        candidates = (
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSerifDisplay-Bold.ttf",
        )
    elif regular:
        candidates = (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        )
    else:
        candidates = (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansDisplay-Bold.ttf",
        )
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            pass
    return ImageFont.load_default()


def _center_text(draw, xy, text, font, fill, stroke_width=0, stroke_fill=None):
    draw.text(
        xy,
        text,
        font=font,
        fill=fill,
        anchor="mm",
        stroke_width=stroke_width,
        stroke_fill=stroke_fill,
    )


def _star(draw, cx, cy, radius, color, points=4):
    vertices = []
    for index in range(points * 2):
        angle = -math.pi / 2 + index * math.pi / points
        distance = radius if index % 2 == 0 else radius * 0.24
        vertices.append(
            (cx + math.cos(angle) * distance, cy + math.sin(angle) * distance)
        )
    draw.polygon(vertices, fill=color)


def _firework(draw, cx, cy, radius, color, rng):
    for index in range(24):
        angle = index * math.tau / 24 + rng.uniform(-0.035, 0.035)
        length = radius * rng.uniform(0.72, 1.0)
        end_x = cx + math.cos(angle) * length
        end_y = cy + math.sin(angle) * length
        draw.line((cx, cy, end_x, end_y), fill=color, width=4)
        dot = max(3, radius // 28)
        draw.ellipse((end_x - dot, end_y - dot, end_x + dot, end_y + dot), fill=color)
    draw.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=IVORY)


def _flower(draw, cx, cy, radius, petal_color):
    for index in range(6):
        angle = index * math.tau / 6
        petal_x = cx + math.cos(angle) * radius * 0.55
        petal_y = cy + math.sin(angle) * radius * 0.55
        petal_radius = radius * 0.46
        draw.ellipse(
            (
                petal_x - petal_radius,
                petal_y - petal_radius,
                petal_x + petal_radius,
                petal_y + petal_radius,
            ),
            fill=petal_color,
        )
    center = radius * 0.34
    draw.ellipse((cx - center, cy - center, cx + center, cy + center), fill=GOLD)


def _flower_cluster(draw, cx, cy, mirror_x=1, mirror_y=1):
    draw.line(
        (cx, cy + 20 * mirror_y, cx + 75 * mirror_x, cy + 130 * mirror_y),
        fill=(74, 125, 92, 230),
        width=7,
    )
    draw.ellipse(
        (cx + 25 * mirror_x - 30, cy + 65 * mirror_y - 15,
         cx + 25 * mirror_x + 30, cy + 65 * mirror_y + 15),
        fill=(104, 155, 112, 230),
    )
    _flower(draw, cx, cy, 62, (244, 178, 190, 245))
    _flower(draw, cx + 85 * mirror_x, cy + 65 * mirror_y, 48, (245, 237, 224, 245))
    _flower(draw, cx - 55 * mirror_x, cy + 90 * mirror_y, 40, (201, 176, 126, 245))


def _palm(draw, x, base_y, top_y, mirror=1):
    top_x = x + 35 * mirror
    draw.line((x, base_y, top_x, top_y), fill=(10, 35, 48, 235), width=18)
    for angle_degrees in (195, 225, 255, 285, 315, 345):
        angle = math.radians(angle_degrees)
        end_x = top_x + math.cos(angle) * 155 * mirror
        end_y = top_y + math.sin(angle) * 85
        draw.line((top_x, top_y, end_x, end_y), fill=(10, 45, 55, 235), width=13)
    for offset in (-12, 14):
        draw.ellipse((top_x + offset - 10, top_y + 8, top_x + offset + 10, top_y + 28), fill=GOLD)


def _draw_2027(overlay):
    draw = ImageDraw.Draw(overlay)
    width, height = overlay.size
    draw.rectangle((0, 740, width, height), fill=(8, 15, 35, 218))
    draw.rectangle((0, 0, width, height), outline=GOLD, width=24)
    draw.rectangle((38, 38, width - 38, height - 38), outline=(245, 237, 224, 175), width=3)
    for x, y, radius in ((180, 180, 46), (1740, 180, 46), (300, 620, 30), (1620, 620, 30)):
        _star(draw, x, y, radius, GOLD)
    _center_text(draw, (960, 815), "HAPPY NEW YEAR", _font(44), IVORY)
    _center_text(
        draw, (960, 965), "2027", _font(230, serif=True), GOLD,
        stroke_width=2, stroke_fill=(245, 237, 224, 180),
    )


def _draw_fireworks(overlay):
    draw = ImageDraw.Draw(overlay)
    width, height = overlay.size
    rng = random.Random(2027)
    for _ in range(45):
        x = rng.randint(50, width - 50)
        y = rng.randint(50, 750)
        radius = rng.choice((2, 3, 4))
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=(245, 237, 224, 130))
    for args in (
        (250, 260, 175, (233, 99, 155, 235)),
        (1670, 260, 175, (143, 216, 207, 235)),
        (300, 735, 135, (201, 176, 126, 235)),
        (1620, 735, 135, (165, 94, 234, 235)),
        (960, 175, 125, (254, 100, 119, 230)),
    ):
        _firework(draw, *args, rng)
    draw.rectangle((0, 0, width, height), outline=GOLD, width=10)
    draw.rounded_rectangle(
        (450, 875, 1470, 1030), radius=28,
        fill=(5, 12, 35, 205), outline=GOLD, width=3,
    )
    _center_text(draw, (960, 955), "HAPPY NEW YEAR", _font(64, serif=True), IVORY)


def _draw_vice_neon(overlay):
    draw = ImageDraw.Draw(overlay)
    width, height = overlay.size
    for index, y in enumerate(range(190, 540, 44)):
        alpha = 220 - index * 20
        draw.line((0, y, 390, y), fill=(233, 99, 155, alpha), width=5)
        draw.line((width - 390, y, width, y), fill=(233, 99, 155, alpha), width=5)
    for y in (760, 830, 910, 1000):
        draw.line((0, y, width, y), fill=(143, 216, 207, 115), width=3)
    for x in range(-400, 2401, 200):
        draw.line((960, 650, x, 1080), fill=(233, 99, 155, 90), width=3)
    _palm(draw, 145, 900, 500, mirror=1)
    _palm(draw, 1775, 900, 500, mirror=-1)
    draw.rectangle((0, 0, width, height), outline=PINK, width=14)
    draw.rectangle((28, 28, width - 28, height - 28), outline=TEAL, width=4)
    _center_text(
        draw, (960, 105), "VICE NEON", _font(70, serif=True), PINK,
        stroke_width=3, stroke_fill=TEAL,
    )


def _draw_gold_confetti(overlay):
    draw = ImageDraw.Draw(overlay)
    width, height = overlay.size
    draw.rectangle((0, 0, width, height), outline=IVORY, width=34)
    draw.rectangle((52, 52, width - 52, height - 52), outline=GOLD, width=4)
    for sign_x, sign_y in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        cx = 90 if sign_x == 1 else width - 90
        cy = 90 if sign_y == 1 else height - 90
        draw.line((cx, cy, cx + sign_x * 190, cy), fill=GOLD, width=6)
        draw.line((cx, cy, cx, cy + sign_y * 190), fill=GOLD, width=6)
        draw.line(
            (cx + sign_x * 35, cy + sign_y * 35,
             cx + sign_x * 135, cy + sign_y * 135),
            fill=GOLD, width=4,
        )
    rng = random.Random(77)
    colors = (GOLD, PINK, TEAL, (254, 196, 107, 235))
    for index in range(90):
        side = index % 4
        if side == 0:
            x, y = rng.randint(90, 1830), rng.randint(75, 280)
        elif side == 1:
            x, y = rng.randint(90, 1830), rng.randint(800, 1000)
        elif side == 2:
            x, y = rng.randint(75, 330), rng.randint(220, 860)
        else:
            x, y = rng.randint(1590, 1845), rng.randint(220, 860)
        length = rng.randint(10, 24)
        thickness = rng.randint(5, 11)
        angle = rng.uniform(0, math.tau)
        dx = math.cos(angle) * length / 2
        dy = math.sin(angle) * length / 2
        px = -math.sin(angle) * thickness / 2
        py = math.cos(angle) * thickness / 2
        draw.polygon(
            ((x - dx - px, y - dy - py), (x + dx - px, y + dy - py),
             (x + dx + px, y + dy + py), (x - dx + px, y - dy + py)),
            fill=rng.choice(colors),
        )
    _center_text(
        draw, (960, 965), "CELEBRATE", _font(54, serif=True), GOLD,
        stroke_width=2, stroke_fill=NAVY,
    )


def _draw_wildflower(overlay):
    draw = ImageDraw.Draw(overlay)
    width, height = overlay.size
    draw.rectangle((0, 0, width, height), outline=(255, 253, 248, 255), width=42)
    draw.rectangle((58, 58, width - 58, height - 58), outline=(201, 176, 126, 180), width=2)
    _flower_cluster(draw, 155, 155, 1, 1)
    _flower_cluster(draw, 1765, 155, -1, 1)
    _flower_cluster(draw, 155, 925, 1, -1)
    _flower_cluster(draw, 1765, 925, -1, -1)


def _draw_minimal_white(overlay):
    draw = ImageDraw.Draw(overlay)
    width, height = overlay.size
    white = (255, 253, 248, 255)
    draw.rectangle((0, 0, width, 50), fill=white)
    draw.rectangle((0, 0, 50, height), fill=white)
    draw.rectangle((width - 50, 0, width, height), fill=white)
    draw.rectangle((0, 860, width, height), fill=white)
    draw.rectangle((50, 50, width - 50, 860), outline=(220, 216, 210, 255), width=2)
    _center_text(draw, (960, 965), "LIBERTY CITY", _font(44, serif=True), (40, 43, 52, 255))
    _center_text(draw, (960, 1030), "PHOTO BOOTH", _font(24, regular=True), (120, 113, 105, 255))


DRAWERS = {
    "2027": _draw_2027,
    "fireworks": _draw_fireworks,
    "vice-neon": _draw_vice_neon,
    "gold-confetti": _draw_gold_confetti,
    "wildflower": _draw_wildflower,
    "minimal-white": _draw_minimal_white,
}


def _preview_base():
    width, height = 1280, 720
    image = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(image)
    for y in range(height):
        ratio = y / (height - 1)
        color = (
            int(14 + ratio * 55),
            int(21 + ratio * 15),
            int(38 + ratio * 55),
        )
        draw.line((0, y, width, y), fill=color)
    spotlight = Image.new("RGBA", image.size, (0, 0, 0, 0))
    spotlight_draw = ImageDraw.Draw(spotlight)
    spotlight_draw.ellipse((300, -220, 980, 620), fill=(221, 57, 184, 70))
    spotlight = spotlight.filter(ImageFilter.GaussianBlur(130))
    image = Image.alpha_composite(image.convert("RGBA"), spotlight)
    draw = ImageDraw.Draw(image)
    draw.ellipse((540, 155, 740, 355), fill=(20, 27, 45, 255), outline=TEAL, width=4)
    draw.rounded_rectangle((430, 355, 850, 780), radius=170, fill=(20, 27, 45, 255))
    draw.arc((430, 355, 850, 780), 195, 345, fill=PINK, width=5)
    return image.convert("RGB")


def main():
    preview_base = _preview_base()
    for frame in FRAMES.values():
        drawer = DRAWERS.get(frame.id)
        if drawer is None:
            print(f"Keeping checked-in assets for {frame.id}")
            continue
        frame.overlay_path.parent.mkdir(parents=True, exist_ok=True)
        overlay = Image.new("RGBA", SIZE, (0, 0, 0, 0))
        drawer(overlay)
        overlay.save(frame.overlay_path)
        overlay.close()

        preview = composite_frame(preview_base, frame.id)
        preview = preview.resize((640, 360), Image.Resampling.LANCZOS)
        preview.save(frame.preview_path, format="JPEG", quality=90)
        preview.close()
        print(f"Generated {frame.id}: {frame.overlay_path.name} + {frame.preview_path.name}")


if __name__ == "__main__":
    main()
