"""Tiny pixel-art drawing toolkit.

Everything here works on small SRCALPHA surfaces with hard edges: no
anti-aliasing anywhere, so the result stays crunchy when scaled up.
"""

from __future__ import annotations

import math
from typing import Iterable, Sequence

import pygame

Color = tuple

_glow_cache: dict = {}
_panel_cache: dict = {}


def new(w: int, h: int) -> pygame.Surface:
    return pygame.Surface((max(1, int(w)), max(1, int(h))), pygame.SRCALPHA)


def shade(color: Sequence[int], factor: float) -> tuple:
    r = min(255, max(0, int(color[0] * factor)))
    g = min(255, max(0, int(color[1] * factor)))
    b = min(255, max(0, int(color[2] * factor)))
    if len(color) > 3:
        return (r, g, b, color[3])
    return (r, g, b)


def mix(a: Sequence[int], b: Sequence[int], t: float) -> tuple:
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


def alpha(color: Sequence[int], a: int) -> tuple:
    return (color[0], color[1], color[2], a)


# --- primitives ----------------------------------------------------------

def rect(s: pygame.Surface, color, x, y, w, h) -> None:
    if w <= 0 or h <= 0:
        return
    pygame.draw.rect(s, color, (int(x), int(y), int(w), int(h)))


def px(s: pygame.Surface, color, x, y) -> None:
    x, y = int(x), int(y)
    if 0 <= x < s.get_width() and 0 <= y < s.get_height():
        s.set_at((x, y), color)


def line(s: pygame.Surface, color, x1, y1, x2, y2, width=1) -> None:
    pygame.draw.line(s, color, (int(x1), int(y1)), (int(x2), int(y2)), int(width))


def circle(s: pygame.Surface, color, cx, cy, r) -> None:
    if r <= 0:
        return
    pygame.draw.circle(s, color, (int(cx), int(cy)), int(r))


def ellipse(s: pygame.Surface, color, cx, cy, rx, ry) -> None:
    if rx <= 0 or ry <= 0:
        return
    pygame.draw.ellipse(s, color, (int(cx - rx), int(cy - ry), int(rx * 2), int(ry * 2)))


def poly(s: pygame.Surface, color, points: Iterable[Sequence[float]]) -> None:
    pts = [(int(x), int(y)) for x, y in points]
    if len(pts) >= 3:
        pygame.draw.polygon(s, color, pts)


def vgrad(w: int, h: int, top, bottom) -> pygame.Surface:
    s = new(w, h)
    for y in range(h):
        t = y / max(1, h - 1)
        pygame.draw.line(s, mix(top, bottom, t), (0, y), (w, y))
    return s


def dither(s: pygame.Surface, color, step: int = 2, offset: int = 0) -> None:
    """Sprinkle single pixels in a regular pattern (cheap texture)."""
    w, h = s.get_size()
    for y in range(offset % step, h, step):
        for x in range(((y // step) % 2) + offset, w, step):
            px(s, color, x, y)


def from_map(rows: Sequence[str], palette: dict, scale: int = 1) -> pygame.Surface:
    """Build a sprite from an ASCII map ('#' -> palette entry, '.' -> empty)."""
    w = max(len(r) for r in rows)
    h = len(rows)
    s = new(w * scale, h * scale)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == "." or ch == " ":
                continue
            col = palette.get(ch)
            if col is None:
                continue
            if scale == 1:
                s.set_at((x, y), col)
            else:
                rect(s, col, x * scale, y * scale, scale, scale)
    return s


def outline(surface: pygame.Surface, color=(13, 11, 20, 255), pad: int = 1, threshold: int = 24) -> pygame.Surface:
    """Return a copy with a hard 1px outline (works for any sprite)."""
    w, h = surface.get_size()
    out = new(w + pad * 2, h + pad * 2)
    mask = pygame.mask.from_surface(surface, threshold)
    silhouette = mask.to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0))
    for dx in range(-pad, pad + 1):
        for dy in range(-pad, pad + 1):
            if dx == 0 and dy == 0:
                continue
            out.blit(silhouette, (pad + dx, pad + dy))
    out.blit(surface, (pad, pad))
    return out


def glow(radius: int, color, strength: float = 1.0, power: float = 2.4) -> pygame.Surface:
    """Premultiplied radial glow for additive blits (RGB carries the falloff)."""
    radius = max(2, int(radius))
    key = (radius, tuple(color[:3]), round(strength, 2), round(power, 1))
    cached = _glow_cache.get(key)
    if cached is not None:
        return cached
    s = new(radius * 2, radius * 2)
    for r in range(radius, 0, -1):
        t = 1.0 - (r / radius)
        f = (t ** power) * strength
        c = (int(color[0] * f), int(color[1] * f), int(color[2] * f))
        if max(c) <= 0:
            continue
        pygame.draw.circle(s, (*c, 255), (radius, radius), r)
    _glow_cache[key] = s
    return s


def panel(w: int, h: int, fill, border, cut: int = 2, inner: bool = True) -> pygame.Surface:
    """Pixel-art panel with chamfered corners and a subtle inner rim."""
    key = (w, h, tuple(fill), tuple(border), cut, inner)
    cached = _panel_cache.get(key)
    if cached is not None:
        return cached
    s = new(w, h)
    s.fill(fill)
    if inner:
        rect(s, shade(fill, 1.18), 1, 1, w - 2, 1)
        rect(s, shade(fill, 0.72), 1, h - 2, w - 2, 1)
    rect(s, border, 0, 0, w, h)
    # chamfer the corners
    for i in range(cut):
        # top-left / top-right
        rect(s, (0, 0, 0, 0), 0, i, cut - i, 1)
        rect(s, (0, 0, 0, 0), w - (cut - i), i, cut - i, 1)
        # bottom-left / bottom-right
        rect(s, (0, 0, 0, 0), 0, h - 1 - i, cut - i, 1)
        rect(s, (0, 0, 0, 0), w - (cut - i), h - 1 - i, cut - i, 1)
    _panel_cache[key] = s
    return s


def bar(surface: pygame.Surface, x, y, w, h, ratio: float, back, fore, border=None, shine=None) -> None:
    ratio = max(0.0, min(1.0, ratio))
    rect(surface, back, x, y, w, h)
    fw = int(round(w * ratio))
    if fw > 0:
        rect(surface, fore, x, y, fw, h)
        if shine and fw > 2:
            rect(surface, shine, x, y, fw, 1)
    if border:
        rect(surface, border, x - 1, y - 1, w + 2, h + 2)


def cooldown_wheel(surface: pygame.Surface, center, radius: int, ratio: float, color, dark=(0, 0, 0, 140)) -> None:
    """Draw a radial cooldown mask over a spell icon."""
    if ratio <= 0.001:
        return
    cx, cy = center
    steps = 28
    pts = [(cx, cy)]
    start = -math.pi / 2
    for i in range(steps + 1):
        a = start + (i / steps) * math.tau * ratio
        pts.append((cx + math.cos(a) * radius, cy + math.sin(a) * radius))
    if len(pts) >= 3:
        poly(surface, dark, pts)
    pygame.draw.circle(surface, color, (int(cx), int(cy)), int(radius), 1)
