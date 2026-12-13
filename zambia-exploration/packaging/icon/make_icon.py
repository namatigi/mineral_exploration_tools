"""Draw the zamex Desktop app icon and write zamex.png, zamex.ico and zamex.icns.

Original artwork, drawn here with Pillow: a copper map pin holding a faceted
mineral crystal, on a dark teal rounded square with faint topographic contours.

    python packaging/icon/make_icon.py            # writes next to this script

The .icns is made with macOS ``iconutil`` (Pillow's ICNS writer is the
fallback elsewhere); the .ico works on any platform. Small sizes (<= 48 px)
use a simplified drawing without contours and facets so they stay legible.
"""

from __future__ import annotations

import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
SS = 4  # supersampling factor: draw at 4096 px, downsample to 1024 px
N = 1024 * SS

# Palette
TEAL_TOP = (22, 84, 82)
TEAL_BOTTOM = (8, 36, 40)
CONTOUR = (120, 200, 185)
COPPER_LIGHT = (240, 160, 95)
COPPER_DARK = (165, 74, 34)
CREAM = (255, 246, 232)
FACETS = [(46, 139, 122), (29, 104, 94), (70, 170, 150), (20, 80, 74), (55, 150, 132), (36, 118, 106)]


def s(v: float) -> int:
    """Scale a coordinate given on the 1024 grid to the supersampled canvas."""
    return int(round(v * SS))


def vertical_gradient(size: tuple[int, int], top, bottom) -> Image.Image:
    w, h = size
    col = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / max(h - 1, 1)
        col.putpixel((0, y), tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return col.resize((w, h))


def diagonal_gradient(size: tuple[int, int], a, b) -> Image.Image:
    """Gradient from colour a (top-left) to b (bottom-right)."""
    w, h = size
    small = Image.new("RGB", (64, 64))
    for y in range(64):
        for x in range(64):
            t = (x + y) / 126
            small.putpixel((x, y), tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)))
    return small.resize((w, h), Image.BILINEAR)


def pin_polygon(cx: float, cy: float, r: float, tip_y: float, steps: int = 240) -> list[tuple[float, float]]:
    """Teardrop: a circle (centre cx, cy, radius r) joined by tangents to a tip below it."""
    d = tip_y - cy
    alpha = math.acos(r / d)  # angle (from straight down) of the tangent points
    pts = []
    for i in range(steps + 1):
        th = alpha + (2 * math.pi - 2 * alpha) * i / steps
        pts.append((cx + r * math.sin(th), cy + r * math.cos(th)))
    pts.append((cx, tip_y))
    return pts


def render(detail: bool) -> Image.Image:
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))

    # Background: macOS-style rounded square (824 px body on the 1024 grid).
    x0, y0, x1, y1, rad = 100, 100, 924, 924, 186
    bg_mask = Image.new("L", (N, N), 0)
    ImageDraw.Draw(bg_mask).rounded_rectangle((s(x0), s(y0), s(x1), s(y1)), radius=s(rad), fill=255)

    # soft drop shadow under the tile
    shadow = Image.new("L", (N, N), 0)
    ImageDraw.Draw(shadow).rounded_rectangle((s(x0), s(y0 + 14), s(x1), s(y1 + 14)), radius=s(rad), fill=110)
    shadow = shadow.filter(ImageFilter.GaussianBlur(s(14)))
    img.paste((0, 0, 0, 255), (0, 0), shadow)

    tile = vertical_gradient((N, N), TEAL_TOP, TEAL_BOTTOM).convert("RGBA")
    if detail:
        # faint topographic contours, centred a little off the pin
        layer = Image.new("RGBA", (N, N), (0, 0, 0, 0))
        dl = ImageDraw.Draw(layer)
        cx, cy = 560, 600
        for k in range(1, 9):
            rx, ry = 70 * k, 52 * k
            wob = []
            for i in range(181):
                th = 2 * math.pi * i / 180
                f = 1 + 0.06 * math.sin(3 * th + k) + 0.04 * math.cos(5 * th - 0.7 * k)
                wob.append((s(cx + rx * f * math.cos(th)), s(cy + ry * f * math.sin(th))))
            dl.line(wob, fill=CONTOUR + (40 if k % 2 else 26,), width=s(5), joint="curve")
        tile = Image.alpha_composite(tile, layer)
    img.paste(tile, (0, 0), bg_mask)

    # Map pin geometry (1024 grid)
    pcx, pcy, pr, tip = 512, 418, 230, 840

    # ground shadow at the tip
    gs = Image.new("L", (N, N), 0)
    ImageDraw.Draw(gs).ellipse((s(pcx - 120), s(tip - 26), s(pcx + 120), s(tip + 26)), fill=150)
    gs = ImageChops.multiply(gs.filter(ImageFilter.GaussianBlur(s(16))), bg_mask)
    img.paste((0, 0, 0, 255), (0, 0), gs)

    # pin body with copper gradient
    pin_mask = Image.new("L", (N, N), 0)
    ImageDraw.Draw(pin_mask).polygon([(s(x), s(y)) for x, y in pin_polygon(pcx, pcy, pr, tip)], fill=255)
    copper = diagonal_gradient((N, N), COPPER_LIGHT, COPPER_DARK).convert("RGBA")
    img.paste(copper, (0, 0), pin_mask)

    if detail:
        # glossy highlight on the upper-left of the pin head
        hl = Image.new("L", (N, N), 0)
        ImageDraw.Draw(hl).ellipse((s(pcx - 185), s(pcy - 200), s(pcx + 40), s(pcy - 20)), fill=70)
        hl = ImageChops.multiply(hl.filter(ImageFilter.GaussianBlur(s(30))), pin_mask)
        img.paste((255, 255, 255, 255), (0, 0), hl)

    # cream disc inside the pin head
    dr = 138
    d = ImageDraw.Draw(img)
    d.ellipse((s(pcx - dr), s(pcy - dr), s(pcx + dr), s(pcy + dr)), fill=CREAM + (255,))

    # faceted hexagonal crystal (pointy top and bottom) in the disc
    hr = 96 if detail else 104
    hexagon = [(pcx + hr * math.sin(math.pi / 3 * i), pcy - hr * math.cos(math.pi / 3 * i)) for i in range(6)]
    if detail:
        centre = (pcx, pcy)
        for i in range(6):
            tri = [centre, hexagon[i], hexagon[(i + 1) % 6]]
            d.polygon([(s(x), s(y)) for x, y in tri], fill=FACETS[i] + (255,))
        # facet edges
        for x, y in hexagon:
            d.line([(s(pcx), s(pcy)), (s(x), s(y))], fill=(230, 250, 240, 120), width=s(3))
        d.polygon([(s(x), s(y)) for x, y in hexagon], outline=(12, 60, 55, 255), width=s(5))
    else:
        d.polygon([(s(x), s(y)) for x, y in hexagon], fill=FACETS[1] + (255,))

    return img.resize((1024, 1024), Image.LANCZOS)


def write_icns(master: Image.Image, simple: Image.Image, out: Path) -> None:
    specs = [(16, 1), (16, 2), (32, 1), (32, 2), (128, 1), (128, 2), (256, 1), (256, 2), (512, 1), (512, 2)]
    if shutil.which("iconutil"):
        with tempfile.TemporaryDirectory() as tmp:
            iconset = Path(tmp) / "zamex.iconset"
            iconset.mkdir()
            for base, scale in specs:
                px = base * scale
                src = simple if px <= 48 else master
                name = f"icon_{base}x{base}{'@2x' if scale == 2 else ''}.png"
                src.resize((px, px), Image.LANCZOS).save(iconset / name)
            subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(out)], check=True)
    else:  # not macOS: Pillow's writer is good enough (only the macOS build needs the .icns)
        try:
            master.save(out, format="ICNS")
        except Exception as exc:  # noqa: BLE001
            print(f"note: could not write {out.name} without iconutil ({exc}); the .ico is unaffected")


def write_ico(master: Image.Image, simple: Image.Image, out: Path) -> None:
    sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    imgs = [(simple if px <= 48 else master).resize((px, px), Image.LANCZOS) for px in sizes]
    imgs[-1].save(out, format="ICO", sizes=[(px, px) for px in sizes], append_images=imgs[:-1])


def main() -> int:
    master = render(detail=True)
    simple = render(detail=False)
    master.save(HERE / "zamex.png")
    write_ico(master, simple, HERE / "zamex.ico")
    write_icns(master, simple, HERE / "zamex.icns")
    for name in ("zamex.png", "zamex.ico", "zamex.icns"):
        if (HERE / name).exists():
            print(f"wrote {HERE / name} ({(HERE / name).stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
