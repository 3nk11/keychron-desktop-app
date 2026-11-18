"""The app icon: the "K" from Keychron's own wordmark, in the theme's colours.

The K is the first glyph of the official logo (launcher.keychron.com
/assets/logo/keychron.svg). It is a single straight-edged polygon, so it is
drawn here with PIL (supersampled for smooth edges) at any size and colour,
and the tray, taskbar and title-bar icons can follow the active theme.
"""

import re
from pathlib import Path

from PIL import Image, ImageDraw

# viewBox units; the glyph spans 0..47.01 x 0..47.57
K_POLYGON = [
    (21.06, 21.62), (21.6, 21.17), (46.83, 0), (35.01, 0), (8.67, 22.1), (7.6, 23),
    (7.6, 21.6), (7.6, 0), (0, 0), (0, 47.57), (7.6, 47.57), (7.6, 33.22),
    (7.6, 32.92), (7.83, 32.72), (14.76, 26.91), (15.22, 26.53), (15.64, 26.95),
    (36.26, 47.57), (47.01, 47.57), (21.56, 22.13), (21.06, 21.62),
]
K_W, K_H = 47.01, 47.57

# Keychron's own dark theme: near-black tile, white K, orange accent
DEFAULT_COLORS = {"bg": (17, 17, 17), "fg": (255, 255, 255), "accent": (229, 95, 46)}
ICO_SIZES = [16, 20, 24, 32, 40, 48, 64, 256]


def css_rgb(css, fallback):
    """'rgb(1, 2, 3)' / 'rgba(...)' / '#abc' / '#aabbcc' -> (r, g, b)."""
    css = (css or "").strip()
    m = re.match(r"rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)", css)
    if m:
        return tuple(min(255, int(float(x))) for x in m.groups())
    m = re.fullmatch(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})", css)
    if m:
        h = m.group(1)
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    return fallback


def _luma(rgb):
    r, g, b = rgb
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def colors_from_palette(palette: dict) -> dict:
    """Icon colours from the page palette the title bar also uses."""
    p = palette or {}
    return {
        "bg": css_rgb(p.get("bg"), DEFAULT_COLORS["bg"]),
        "fg": css_rgb(p.get("fg_strong"), DEFAULT_COLORS["fg"]),
        "accent": css_rgb(p.get("accent"), DEFAULT_COLORS["accent"]),
    }


def render(size: int, colors: dict | None = None) -> Image.Image:
    """An accent-coloured rounded tile with the K knocked out in the theme's
    background colour. The tile reads well on both the dark and the light
    taskbar, and its colour is what changes from theme to theme."""
    c = colors or DEFAULT_COLORS
    tile, glyph = c["accent"], c["bg"]
    # the K must contrast with the tile even for odd themes
    if abs(_luma(tile) - _luma(glyph)) < 70:
        glyph = (255, 255, 255) if _luma(tile) < 140 else (17, 17, 17)

    ss = 4 if size < 128 else 2  # supersample for anti-aliased edges
    s = size * ss
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = 0 if size <= 20 else s * 0.03  # small icons use every pixel
    d.rounded_rectangle((pad, pad, s - 1 - pad, s - 1 - pad), radius=s * 0.22, fill=tile + (255,))

    kh = s * (0.56 if size > 20 else 0.62)  # glyph height
    k = kh / K_H
    ox = (s - K_W * k) / 2 + s * 0.015  # optical centring: the K is heavy on the left
    oy = (s - kh) / 2
    d.polygon([(ox + x * k, oy + y * k) for x, y in K_POLYGON], fill=glyph + (255,))
    return img.resize((size, size), Image.LANCZOS)


def save_ico(path: Path, colors: dict | None = None) -> None:
    """Multi-resolution .ico, each size rendered on its own (not downscaled)."""
    imgs = [render(n, colors) for n in ICO_SIZES]
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    imgs[-1].save(tmp, format="ICO", sizes=[(n, n) for n in ICO_SIZES], append_images=imgs[:-1])
    tmp.replace(path)
