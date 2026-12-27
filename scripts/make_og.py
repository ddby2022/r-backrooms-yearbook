#!/usr/bin/env python3
"""Generate the 1200x630 Open Graph card for the yearbook.

This is a one-off design asset script. It uses Windows system fonts because the
site's Chinese typefaces are variable WOFF2 files that Pillow cannot load.
Run on Windows after the data build: python scripts/make_og.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "src" / "data" / "yearbook.json").read_text(encoding="utf-8"))
OUT = ROOT / "public" / "og.png"
W, H = 1200, 630

BG = "#171a15"
PAPER = "#fbf9f3"
MUTED = "#8f9387"
LIME = "#d8f24f"
ORANGE = "#e8753b"
FONT_DIR = Path("C:/Windows/Fonts")


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    for candidate in FONT_DIR.glob(name):
        try:
            return ImageFont.truetype(str(candidate), size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def main() -> None:
    image = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(image)

    # Small editorial labels
    mono = font("consola.ttf", 16)
    mono_small = font("consola.ttf", 12)
    sans = font("msyh.ttc", 24)
    sans_bold = font("msyhbd.ttc", 60)
    sans_big = font("msyhbd.ttc", 112)
    serif = font("georgia.ttf", 76)
    serif_italic = font("georgiai.ttf", 84)

    draw.text((68, 54), "R-THE BACKROOMS  /  DATA YEARBOOK", font=mono, fill=LIME)
    draw.text((68, 538), "2022.10.07 — 2026.12.18   ·   DATA THROUGH 2026.12.18", font=mono_small, fill=MUTED)

    # Headline
    draw.text((64, 128), "一座站点的", font=sans_bold, fill=PAPER)
    # Full-height lime block behind the final three characters
    draw.rectangle((286, 214, 642, 370), fill=LIME)
    draw.text((64, 222), "五年", font=sans_big, fill=PAPER)
    draw.text((292, 222), "生长史", font=sans_big, fill=BG)

    draw.text((68, 422), "1,498 个页面  /  21,301 次修订  /  609 位创作者", font=sans, fill="#c9c8bd")

    # Right: miniature revision skyline from the verified monthly series.
    months = DATA["timeline"]["months"]
    values = [m["revisions"] for m in months]
    chart_left, chart_top, chart_w, chart_h = 760, 258, 360, 196
    max_value = max(values)
    step = chart_w / len(values)
    bar_w = max(3, step * 0.56)
    # baseline
    draw.line((chart_left, chart_top + chart_h, chart_left + chart_w, chart_top + chart_h), fill="#3b4037", width=2)
    for i, value in enumerate(values):
        h = max(4, value / max_value * chart_h)
        x = chart_left + i * step + (step - bar_w) / 2
        color = ORANGE if value == max_value else (LIME if i >= len(values) - 12 else "#4a4f43")
        draw.rounded_rectangle((x, chart_top + chart_h - h, x + bar_w, chart_top + chart_h), radius=3, fill=color)
    # Right-hand label
    draw.text((744, 116), "REVISION SKYLINE", font=mono_small, fill=MUTED)
    draw.text((741, 140), f"{DATA['overview']['headline']['revisions']:,}", font=serif, fill=PAPER)
    draw.text((994, 190), "revisions", font=mono_small, fill=MUTED)

    # Bottom rule
    draw.line((68, 500, 1132, 500), fill="#353a32", width=1)

    # Decorative circle and year mark
    draw.ellipse((1040, 46, 1152, 158), outline="#393e35", width=2)
    draw.text((1063, 82), "2026", font=mono, fill=MUTED)

    image.save(OUT, "PNG", optimize=True)
    print(f"Wrote {OUT} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
