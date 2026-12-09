"""All pixel art in MagusTD is generated at startup from code.

No external image files are shipped, which keeps the executable tiny and the
art style consistent: hard 1px outlines, dithered shading and a limited
palette. Everything is drawn on small surfaces and later blitted scaled up.
"""

from __future__ import annotations

import math
import random

import pygame

from . import pixel
from .config import GRID_H, GRID_W, MAP_H, MAP_W, PAL, TILE
from .mapdata import (
    PATH_CELLS,
    PATH_INDEX,
    POND,
    PROP_BUSHES,
    PROP_FLOWERS,
    PROP_MUSHROOMS,
    PROP_ROCKS,
    PROP_TREES,
    TORCH_CELLS,
)

P = PAL
DARK = (11, 9, 18, 255)
TREE_COLORS = [
    ((28, 58, 48), (38, 82, 62), (54, 108, 74), (18, 38, 34)),
    ((34, 54, 66), (44, 74, 88), (62, 100, 104), (20, 34, 44)),
]


def _fin(s: pygame.Surface, pad: int = 1) -> pygame.Surface:
    return pixel.outline(s, DARK, pad).convert_alpha()


def _ellipse_shadow(w: int, h: int) -> pygame.Surface:
    s = pixel.new(w, h)
    pixel.ellipse(s, (0, 0, 0, 90), w // 2, h // 2, w // 2, h // 2)
    return s


# ---------------------------------------------------------------------------
# Terrain
# ---------------------------------------------------------------------------

def _draw_grass_tile(s: pygame.Surface, tx: int, ty: int, rng: random.Random, bright: float) -> None:
    x, y = tx * TILE, ty * TILE
    base = pixel.mix(P["grass0"], P["grass1"], bright)
    pixel.rect(s, base, x, y, TILE, TILE)
    # subtle checker patches
    if (tx + ty) % 2 == 0:
        pixel.rect(s, pixel.mix(base, P["grass2"], 0.18), x, y, TILE, TILE)
    # blades
    for _ in range(8):
        bx = x + rng.randrange(2, TILE - 2)
        by = y + rng.randrange(2, TILE - 2)
        c = P["grass2"] if rng.random() < 0.55 else P["grass1"]
        pixel.px(s, c, bx, by)
        if rng.random() < 0.35:
            pixel.px(s, c, bx, by - 1)
            pixel.px(s, c, bx + 1, by)
    # dark specks
    for _ in range(5):
        pixel.px(s, P["grass3"], x + rng.randrange(TILE), y + rng.randrange(TILE))


def _draw_path_tile(s: pygame.Surface, tx: int, ty: int, rng: random.Random, edges: dict) -> None:
    x, y = tx * TILE, ty * TILE
    base = P["dirt0"] if (tx + ty) % 3 else P["dirt1"]
    pixel.rect(s, base, x, y, TILE, TILE)
    # gravel
    for _ in range(12):
        gx, gy = x + rng.randrange(TILE), y + rng.randrange(TILE)
        c = rng.choice([P["dirt1"], P["dirt2"], P["dirt3"]])
        pixel.px(s, c, gx, gy)
        if rng.random() < 0.4:
            pixel.px(s, c, gx + 1, gy)
    # flat stones
    for _ in range(2):
        sx = x + rng.randrange(3, TILE - 9)
        sy = y + rng.randrange(3, TILE - 9)
        w = rng.choice((5, 6, 7))
        pixel.rect(s, P["stone2"], sx, sy, w, 3)
        pixel.rect(s, P["stone0"], sx, sy, w, 2)
        pixel.px(s, P["stone1"], sx + 1, sy)
    # borders against grass
    if edges.get("n"):
        pixel.rect(s, P["dirt2"], x, y, TILE, 2)
        pixel.rect(s, pixel.shade(P["dirt1"], 1.1), x, y + 2, TILE, 1)
        for i in range(0, TILE, 5):
            pixel.px(s, P["stone0"], x + i + rng.randrange(2), y)
    if edges.get("s"):
        pixel.rect(s, P["dirt2"], x, y + TILE - 2, TILE, 2)
        for i in range(0, TILE, 6):
            pixel.px(s, P["stone0"], x + i + rng.randrange(2), y + TILE - 2)
    if edges.get("w"):
        pixel.rect(s, P["dirt2"], x, y, 2, TILE)
        for i in range(2, TILE, 6):
            pixel.px(s, P["stone0"], x, y + i)
    if edges.get("e"):
        pixel.rect(s, P["dirt2"], x + TILE - 2, y, 2, TILE)
        for i in range(4, TILE, 6):
            pixel.px(s, P["stone0"], x + TILE - 2, y + i)


def _draw_water_tile(s: pygame.Surface, tx: int, ty: int, rng: random.Random, edges: dict) -> None:
    x, y = tx * TILE, ty * TILE
    base = P["water0"]
    pixel.rect(s, base, x, y, TILE, TILE)
    for _ in range(4):
        wy = y + rng.randrange(4, TILE - 4)
        wx = x + rng.randrange(2, TILE - 8)
        pixel.rect(s, P["water1"], wx, wy, rng.randrange(4, 9), 1)
    if edges.get("n"):
        pixel.rect(s, P["water2"], x, y, TILE, 1)
        pixel.rect(s, pixel.mix(P["water2"], P["grass4"], 0.5), x, y - 1, TILE, 1)
    if edges.get("s"):
        pixel.rect(s, P["water2"], x, y + TILE - 1, TILE, 1)
    if edges.get("w"):
        pixel.rect(s, P["water2"], x, y, 1, TILE)
    if edges.get("e"):
        pixel.rect(s, P["water2"], x + TILE - 1, y, 1, TILE)


def _build_ground() -> pygame.Surface:
    rng = random.Random(1337)
    s = pixel.new(MAP_W, MAP_H)
    # value noise so the meadow is not uniform
    noise = [[rng.random() for _ in range(GRID_W)] for _ in range(GRID_H)]
    for ty in range(GRID_H):
        for tx in range(GRID_W):
            b = noise[ty][tx] * 0.55
            if 2 <= tx <= 6 and 2 <= ty <= 5:
                b += 0.12
            _draw_grass_tile(s, tx, ty, rng, b)

    # path
    for (tx, ty) in PATH_CELLS:
        edges = {
            "n": (tx, ty - 1) not in PATH_INDEX,
            "s": (tx, ty + 1) not in PATH_INDEX,
            "w": (tx - 1, ty) not in PATH_INDEX,
            "e": (tx + 1, ty) not in PATH_INDEX,
        }
        _draw_path_tile(s, tx, ty, rng, edges)

    # pond
    for (tx, ty) in POND:
        edges = {
            "n": (tx, ty - 1) not in POND,
            "s": (tx, ty + 1) not in POND,
            "w": (tx - 1, ty) not in POND,
            "e": (tx + 1, ty) not in POND,
        }
        _draw_water_tile(s, tx, ty, rng, edges)

    # reeds + lily pads on the pond shore
    for (tx, ty) in sorted(POND):
        if (tx + 1, ty) not in POND:
            for i in range(2):
                rx = tx * TILE + TILE - 3 + rng.randrange(2)
                ry = ty * TILE + rng.randrange(4, TILE - 4)
                pixel.rect(s, P["grass3"], rx, ry - rng.randrange(3, 7), 1, 6)
                pixel.px(s, P["grass4"], rx, ry - 6)
        if rng.random() < 0.4:
            lx = tx * TILE + rng.randrange(6, 22)
            ly = ty * TILE + rng.randrange(6, 22)
            pixel.ellipse(s, (48, 96, 72), lx, ly, 3, 2)
            pixel.px(s, (96, 150, 100), lx - 1, ly - 1)

    # little rune tiles next to the road, purely decorative
    for (tx, ty) in [(2, 0), (14, 2), (0, 6), (15, 8), (7, 6), (10, 10)]:
        if (tx, ty) in PATH_INDEX:
            continue
        cx, cy = tx * TILE + TILE // 2, ty * TILE + TILE // 2
        pixel.circle(s, P["grass3"], cx, cy, 7)
        pixel.circle(s, (44, 70, 78), cx, cy, 5)
        pixel.px(s, P["arcane2"], cx, cy - 2)
        pixel.px(s, P["arcane2"], cx - 2, cy + 1)
        pixel.px(s, P["arcane2"], cx + 2, cy + 1)
    return s.convert_alpha()


# ---------------------------------------------------------------------------
# Props
# ---------------------------------------------------------------------------

def _tree(rng: random.Random, dark, mid, light, deep, sway: int) -> pygame.Surface:
    s = pixel.new(36, 48)
    cx = 18 + sway
    # trunk
    pixel.rect(s, (46, 34, 30), 16, 30, 4, 16)
    pixel.rect(s, (62, 46, 38), 16, 30, 1, 15)
    pixel.px(s, (36, 26, 24), 19, 34)
    pixel.rect(s, (36, 26, 24), 14, 44, 3, 2)
    pixel.rect(s, (36, 26, 24), 20, 44, 3, 2)
    # canopy blobs
    blobs = [(cx, 20, 13, 11), (cx - 9, 24, 8, 7), (cx + 9, 24, 8, 7), (cx - 3, 11, 9, 8), (cx + 7, 12, 7, 7)]
    for bx, by, rx, ry in blobs:
        pixel.ellipse(s, dark, bx, by, rx, ry)
    for bx, by, rx, ry in blobs:
        pixel.ellipse(s, mid, bx - 1, by - 2, rx - 1, ry - 1)
    for bx, by, rx, ry in [(cx - 2, 15, 8, 6), (cx - 8, 21, 4, 3), (cx + 6, 17, 5, 4)]:
        pixel.ellipse(s, light, bx, by, rx, ry)
    # dither + deep shadow at the bottom of the canopy
    for _ in range(26):
        px_ = rng.randrange(6, 31)
        py_ = rng.randrange(8, 34)
        if s.get_at((px_, py_))[3] > 0:
            pixel.px(s, deep, px_, py_)
    for _ in range(14):
        px_ = rng.randrange(8, 28)
        py_ = rng.randrange(10, 26)
        if s.get_at((px_, py_))[3] > 0:
            pixel.px(s, light, px_, py_)
    return _fin(s)


def _rock(rng: random.Random, size: int = 1) -> pygame.Surface:
    w, h = (26, 16) if size == 1 else (34, 20)
    s = pixel.new(w, h)
    pixel.ellipse(s, (0, 0, 0, 70), w // 2, h - 3, w // 2 - 1, 3)
    pixel.ellipse(s, P["stone2"], w // 2, h - 6, w // 2 - 2, h // 2 - 2)
    pixel.ellipse(s, P["stone0"], w // 2, h - 7, w // 2 - 3, h // 2 - 3)
    pixel.ellipse(s, P["stone1"], w // 2 - 3, h - 9, w // 4, h // 5)
    for _ in range(10):
        pixel.px(s, P["stone2"], rng.randrange(3, w - 3), rng.randrange(h // 2, h - 2))
    for _ in range(5):
        x = rng.randrange(4, w - 4)
        pixel.rect(s, P["grass3"], x, h - 3, rng.randrange(2, 5), 2)
    return _fin(s)


def _bush(rng: random.Random) -> pygame.Surface:
    s = pixel.new(22, 16)
    pixel.ellipse(s, (0, 0, 0, 60), 11, 13, 8, 2)
    pixel.ellipse(s, (30, 62, 48), 11, 9, 9, 6)
    pixel.ellipse(s, (42, 84, 62), 9, 7, 6, 4)
    pixel.ellipse(s, (56, 104, 74), 8, 6, 3, 2)
    for _ in range(3):
        pixel.px(s, (196, 90, 120), rng.randrange(5, 18), rng.randrange(6, 12))
    return _fin(s)


def _flowers(rng: random.Random, color) -> pygame.Surface:
    s = pixel.new(12, 10)
    for _ in range(3):
        x = rng.randrange(1, 10)
        y = rng.randrange(3, 9)
        pixel.rect(s, P["grass3"], x, y, 1, 2)
        pixel.px(s, color, x, y - 1)
        pixel.px(s, pixel.mix(color, (255, 255, 255), 0.5), x + 1, y - 1)
    return s


def _mushroom(rng: random.Random) -> pygame.Surface:
    s = pixel.new(10, 9)
    pixel.rect(s, (200, 190, 170), 4, 5, 2, 3)
    pixel.ellipse(s, (60, 150, 130), 5, 4, 4, 3)
    pixel.ellipse(s, (110, 230, 200), 4, 3, 2, 1)
    pixel.px(s, (200, 255, 235), 6, 3)
    return _fin(s, 0)


def _torch_frames() -> list[pygame.Surface]:
    frames = []
    for i in range(3):
        s = pixel.new(12, 26)
        pixel.rect(s, (58, 40, 32), 5, 12, 2, 13)
        pixel.rect(s, (86, 62, 44), 5, 12, 1, 13)
        pixel.rect(s, (40, 30, 26), 3, 10, 6, 2)
        pixel.rect(s, (90, 74, 54), 4, 24, 4, 2)
        # flame
        h = 7 + (i == 1) - (i == 2)
        pixel.ellipse(s, P["flame2"], 6, 8, 3, max(2, h - 2))
        pixel.ellipse(s, P["flame0"], 6, 7, 2, max(2, h - 3))
        pixel.ellipse(s, P["flame1"], 6, 7, 1, 2)
        frames.append(s.convert_alpha())
    return frames


def _portal_frames(color, core, w=30, h=32) -> list[pygame.Surface]:
    frames = []
    for f in range(4):
        s = pixel.new(w, h)
        cx, cy = w // 2, h // 2
        pixel.ellipse(s, pixel.alpha(core, 50), cx, h - 4, w // 2 - 1, 3)
        pixel.ellipse(s, pixel.shade(color, 0.4), cx, cy, 13, 14)
        pixel.ellipse(s, pixel.shade(color, 0.65), cx, cy, 10, 11)
        pixel.ellipse(s, pixel.alpha((10, 8, 20), 230), cx, cy, 8, 9)
        # swirl
        for a in range(4):
            ang = a * (math.tau / 4) + f * 0.4
            px_ = cx + int(math.cos(ang) * 6)
            py_ = cy + int(math.sin(ang) * 6)
            pixel.rect(s, color, px_, py_, 2, 2)
        pixel.ellipse(s, pixel.alpha(core, 180), cx, cy, 2, 3)
        # runes around the ring
        for a in range(6):
            ang = a * (math.tau / 6) - f * 0.2
            px_ = cx + int(math.cos(ang) * 13)
            py_ = cy + int(math.sin(ang) * 14)
            pixel.px(s, pixel.mix(color, (255, 255, 255), 0.3), px_, py_)
        frames.append(s.convert_alpha())
    return frames


# ---------------------------------------------------------------------------
# Towers
# ---------------------------------------------------------------------------

def _pedestal(s: pygame.Surface, cx: int, base_y: int, w: int, body, top, dark) -> None:
    pixel.ellipse(s, (0, 0, 0, 80), cx, base_y, w // 2 + 1, 3)
    pixel.rect(s, dark, cx - w // 2, base_y - 7, w, 6)
    pixel.rect(s, body, cx - w // 2 + 1, base_y - 8, w - 2, 5)
    pixel.rect(s, top, cx - w // 2 + 1, base_y - 8, w - 2, 1)
    for i in range(0, w - 2, 5):
        pixel.px(s, dark, cx - w // 2 + 2 + i, base_y - 4)
    pixel.rect(s, dark, cx - w // 2, base_y - 9, 2, 2)
    pixel.rect(s, dark, cx + w // 2 - 2, base_y - 9, 2, 2)


def _diamond(s: pygame.Surface, cx: int, cy: int, w: int, h: int, light, mid, dark, core) -> None:
    pixel.poly(s, dark, [(cx, cy - h), (cx + w, cy), (cx, cy + h), (cx - w, cy)])
    pixel.poly(s, mid, [(cx, cy - h + 1), (cx + w - 2, cy), (cx, cy + h - 1), (cx - 1, cy)])
    pixel.poly(s, light, [(cx, cy - h + 1), (cx + w // 2, cy - 1), (cx, cy), (cx - w // 2, cy - 2)])
    pixel.line(s, core, cx - w // 2 + 1, cy + 1, cx, cy + h - 2)
    pixel.px(s, (255, 255, 255), cx - 1, cy - h + 3)


def _tower_arcane(level: int) -> pygame.Surface:
    s = pixel.new(30, 44)
    cx = 15
    base_y = 42
    _pedestal(s, cx, base_y, 22, (74, 76, 96), (104, 106, 128), (40, 40, 54))
    # small stone pillar
    pixel.rect(s, (58, 60, 78), cx - 5, base_y - 20, 10, 12)
    pixel.rect(s, (78, 80, 100), cx - 4, base_y - 20, 8, 11)
    pixel.rect(s, (100, 102, 124), cx - 4, base_y - 20, 1, 11)
    for i in range(3):
        pixel.px(s, P["arcane2"], cx - 2 + i * 2, base_y - 15)
    # crystal
    size = 5 + level
    _diamond(s, cx, base_y - 25 - level, size - 1, 8 + level, P["arcane1"], P["arcane0"], P["arcane2"], P["arcane1"])
    if level >= 2:
        _diamond(s, cx - 10, base_y - 24, 2, 4, P["arcane1"], P["arcane0"], P["arcane2"], P["arcane1"])
        _diamond(s, cx + 10, base_y - 28, 2, 4, P["arcane1"], P["arcane0"], P["arcane2"], P["arcane1"])
    if level >= 3:
        _diamond(s, cx - 7, base_y - 34, 2, 3, P["arcane1"], P["arcane0"], P["arcane2"], P["arcane1"])
        _diamond(s, cx + 8, base_y - 36, 2, 3, P["arcane1"], P["arcane0"], P["arcane2"], P["arcane1"])
    return _fin(s)


def _tower_frost(level: int) -> pygame.Surface:
    s = pixel.new(30, 44)
    cx, base_y = 15, 42
    _pedestal(s, cx, base_y, 22, (84, 104, 126), (128, 158, 184), (44, 58, 74))
    # ice spikes around the base
    for dx in (-10, -6, 6, 10):
        h = 6 if dx in (-10, 10) else 9
        pixel.poly(s, P["frost2"], [(cx + dx, base_y - 8), (cx + dx + 2, base_y - 8 - h), (cx + dx + 4, base_y - 8)])
        pixel.px(s, P["frost1"], cx + dx + 2, base_y - 9 - h // 2)
    # obelisk
    top = base_y - 26 - level * 3
    pixel.poly(s, P["frost2"], [(cx - 5, base_y - 8), (cx - 3, top), (cx + 3, top), (cx + 5, base_y - 8)])
    pixel.poly(s, (110, 168, 224), [(cx - 4, base_y - 8), (cx - 2, top + 1), (cx + 1, top + 1), (cx + 2, base_y - 8)])
    pixel.line(s, P["frost1"], cx - 2, top + 3, cx - 2, base_y - 10)
    for i in range(2):
        pixel.px(s, P["frost1"], cx + 1, top + 6 + i * 6)
    # snowflake crown
    cy = top - 3
    r = 3 + level
    for ang in (0, 1, 2, 3, 4, 5):
        a = ang * math.pi / 3
        pixel.line(s, P["frost1"], cx, cy, cx + math.cos(a) * r, cy + math.sin(a) * r)
    pixel.circle(s, P["frost1"], cx, cy, 1)
    return _fin(s)


def _tower_flame(level: int) -> pygame.Surface:
    s = pixel.new(30, 46)
    cx, base_y = 15, 44
    _pedestal(s, cx, base_y, 24, (66, 48, 46), (98, 70, 60), (38, 26, 26))
    # obsidian altar
    pixel.poly(s, (52, 36, 38), [(cx - 8, base_y - 8), (cx - 10, base_y - 16), (cx + 10, base_y - 16), (cx + 8, base_y - 8)])
    pixel.rect(s, (74, 50, 48), cx - 9, base_y - 17, 18, 3)
    pixel.rect(s, (100, 66, 54), cx - 9, base_y - 17, 18, 1)
    for i in range(3):
        pixel.px(s, P["flame2"], cx - 5 + i * 5, base_y - 12)
        pixel.px(s, P["flame0"], cx - 4 + i * 5, base_y - 12)
    # bowl
    pixel.poly(s, (60, 44, 44), [(cx - 6, base_y - 18), (cx + 6, base_y - 18), (cx + 4, base_y - 21), (cx - 4, base_y - 21)])
    pixel.rect(s, (120, 80, 60), cx - 6, base_y - 18, 12, 1)
    if level >= 2:
        for dx in (-11, 11):
            pixel.rect(s, (70, 50, 48), cx + dx - 1, base_y - 12, 3, 5)
            pixel.rect(s, P["flame2"], cx + dx - 1, base_y - 14, 3, 3)
    if level >= 3:
        pixel.rect(s, (96, 62, 54), cx - 1, base_y - 26, 2, 6)
    return _fin(s)


def _tower_storm(level: int) -> pygame.Surface:
    s = pixel.new(30, 46)
    cx, base_y = 15, 44
    _pedestal(s, cx, base_y, 22, (66, 62, 88), (98, 92, 126), (38, 36, 54))
    # metal pillar
    pixel.rect(s, (70, 66, 92), cx - 3, base_y - 24, 6, 16)
    pixel.rect(s, (110, 104, 140), cx - 2, base_y - 24, 2, 15)
    for i in range(2 + level):
        y = base_y - 9 - i * (12 // max(1, level))
        color = P["storm2"] if i % 2 else P["storm0"]
        pixel.rect(s, color, cx - 6, y, 12, 2)
        pixel.px(s, P["storm1"], cx - 5, y)
        pixel.px(s, P["storm1"], cx + 4, y + 1)
    # orb
    top = base_y - 28 - level * 2
    pixel.circle(s, P["storm2"], cx, top, 4)
    pixel.circle(s, P["storm0"], cx, top, 3)
    pixel.circle(s, P["storm1"], cx - 1, top - 1, 1)
    if level >= 2:
        pixel.px(s, P["storm1"], cx - 6, top + 2)
        pixel.px(s, P["storm1"], cx + 6, top - 2)
    if level >= 3:
        pixel.rect(s, P["storm0"], cx - 1, top - 9, 2, 2)
        pixel.rect(s, P["storm0"], cx - 10, top + 4, 2, 2)
        pixel.rect(s, P["storm0"], cx + 8, top + 6, 2, 2)
    return _fin(s)


def _tower_rune(level: int) -> pygame.Surface:
    s = pixel.new(30, 46)
    cx, base_y = 15, 44
    _pedestal(s, cx, base_y, 22, (64, 72, 62), (94, 104, 84), (36, 42, 36))
    h = 18 + level * 3
    top = base_y - 8 - h
    pixel.poly(s, (48, 56, 48), [(cx - 5, base_y - 8), (cx - 3, top), (cx + 3, top), (cx + 5, base_y - 8)])
    pixel.poly(s, (70, 82, 66), [(cx - 4, base_y - 9), (cx - 2, top + 1), (cx + 1, top + 1), (cx + 2, base_y - 9)])
    pixel.line(s, (94, 108, 84), cx - 2, top + 2, cx - 2, base_y - 10)
    for i in range(2 + level):
        y = top + 5 + i * 5
        pixel.px(s, P["rune0"], cx + 1, y)
        pixel.px(s, P["rune1"], cx + 2, y)
        if i % 2:
            pixel.px(s, P["rune0"], cx - 1, y + 2)
    # floating rune
    ry = top - 5
    pixel.rect(s, P["rune1"], cx, ry, 1, 5)
    pixel.rect(s, P["rune1"], cx - 2, ry + 1, 5, 1)
    pixel.px(s, P["rune0"], cx, ry + 6)
    return _fin(s)


TOWER_BUILDERS = {
    "arcane": _tower_arcane,
    "frost": _tower_frost,
    "flame": _tower_flame,
    "storm": _tower_storm,
    "rune": _tower_rune,
}


# ---------------------------------------------------------------------------
# Enemies
# ---------------------------------------------------------------------------

def _enemy_slime(frame: int) -> pygame.Surface:
    s = pixel.new(26, 24)
    cx, cy = 13, 17
    squash = 1 if frame else 0
    pixel.ellipse(s, (0, 0, 0, 70), cx, 22, 9, 2)
    rx, ry = 9 + squash, 7 - squash
    pixel.ellipse(s, (44, 110, 72), cx, cy, rx, ry)
    pixel.ellipse(s, (68, 148, 84), cx, cy - 1, rx - 1, ry - 1)
    pixel.ellipse(s, (100, 184, 104), cx - 3, cy - 3, 4, 2)
    pixel.px(s, (196, 240, 190), cx - 4, cy - 4)
    # eyes
    for dx in (-3, 3):
        pixel.rect(s, (18, 40, 30), cx + dx - 1, cy - 2, 2, 3)
        pixel.px(s, (240, 255, 240), cx + dx - 1, cy - 2)
    pixel.rect(s, (18, 40, 30), cx, cy + 3, 3, 1)
    return _fin(s, 1)


def _enemy_wisp(frame: int) -> pygame.Surface:
    s = pixel.new(22, 24)
    cx, cy = 11, 11
    bob = 1 if frame else -1
    pixel.ellipse(s, (0, 0, 0, 50), cx, 21, 5, 2)
    # trailing sparks
    for i in range(3):
        pixel.px(s, pixel.alpha(P["storm0"], 160), cx - 2 + i, cy + 7 - i * 2 - bob)
    pixel.circle(s, pixel.alpha(P["storm2"], 120), cx, cy, 7)
    pixel.circle(s, pixel.alpha(P["storm2"], 180), cx, cy, 5)
    pixel.circle(s, (190, 160, 255), cx, cy + bob, 3)
    pixel.circle(s, (240, 232, 255), cx, cy + bob, 1)
    # eyes
    pixel.px(s, (30, 16, 50), cx - 2, cy + bob)
    pixel.px(s, (30, 16, 50), cx + 2, cy + bob)
    return s.convert_alpha()


def _enemy_golem(frame: int) -> pygame.Surface:
    s = pixel.new(30, 30)
    cx, cy = 15, 18
    step = frame
    pixel.ellipse(s, (0, 0, 0, 80), cx, 27, 10, 3)
    # legs
    pixel.rect(s, (58, 60, 72), cx - 8, 22, 6, 5 + step)
    pixel.rect(s, (58, 60, 72), cx + 2, 22, 6, 6 - step)
    # torso
    pixel.rect(s, (76, 78, 92), cx - 9, 9, 18, 14)
    pixel.rect(s, (98, 100, 114), cx - 9, 9, 18, 2)
    pixel.rect(s, (54, 56, 68), cx - 9, 20, 18, 3)
    # arms
    pixel.rect(s, (70, 72, 84), cx - 13, 12 + step, 5, 9)
    pixel.rect(s, (70, 72, 84), cx + 8, 12 - step, 5, 9)
    # head
    pixel.rect(s, (86, 88, 104), cx - 5, 3, 10, 8)
    pixel.rect(s, (110, 112, 128), cx - 5, 3, 10, 2)
    pixel.rect(s, P["flame0"], cx - 3, 7, 2, 2)
    pixel.rect(s, P["flame0"], cx + 2, 7, 2, 2)
    # moss / cracks
    for _ in range(4):
        pixel.px(s, P["grass4"], cx - 7 + (_ * 5) % 14, 12 + (_ * 3) % 8)
    pixel.px(s, P["stone2"], cx + 4, 18)
    pixel.px(s, P["stone2"], cx - 2, 15)
    return _fin(s)


def _enemy_wraith(frame: int) -> pygame.Surface:
    s = pixel.new(26, 30)
    cx = 13
    float_y = 1 if frame else 0
    pixel.ellipse(s, (0, 0, 0, 55), cx, 27, 7, 2)
    # cloak
    pixel.poly(s, (44, 38, 74), [(cx, 3 + float_y), (cx + 9, 14 + float_y), (cx + 7, 24), (cx + 3, 21), (cx, 26), (cx - 3, 21), (cx - 7, 24), (cx - 9, 14 + float_y)])
    pixel.poly(s, (62, 54, 98), [(cx, 6 + float_y), (cx + 6, 15 + float_y), (cx + 4, 21), (cx, 23), (cx - 4, 21), (cx - 6, 15 + float_y)])
    pixel.poly(s, (30, 24, 52), [(cx, 7 + float_y), (cx + 4, 13 + float_y), (cx, 15 + float_y), (cx - 4, 13 + float_y)])
    # glowing eyes
    pixel.rect(s, P["storm1"], cx - 3, 11 + float_y, 2, 2)
    pixel.rect(s, P["storm1"], cx + 2, 11 + float_y, 2, 2)
    pixel.px(s, (255, 255, 255), cx - 3, 11 + float_y)
    pixel.px(s, (255, 255, 255), cx + 2, 11 + float_y)
    return _fin(s, 1)


def _enemy_boss(frame: int) -> pygame.Surface:
    s = pixel.new(44, 44)
    cx, cy = 22, 24
    bob = 1 if frame else 0
    pixel.ellipse(s, (0, 0, 0, 90), cx, 41, 14, 3)
    # cape
    pixel.poly(s, (46, 26, 58), [(cx - 12, 14 + bob), (cx + 12, 14 + bob), (cx + 15, 38), (cx + 6, 34), (cx, 40), (cx - 6, 34), (cx - 15, 38)])
    pixel.poly(s, (66, 38, 82), [(cx - 9, 16 + bob), (cx + 9, 16 + bob), (cx + 10, 34), (cx, 37), (cx - 10, 34)])
    # legs
    pixel.rect(s, (40, 36, 54), cx - 8, 32, 6, 7)
    pixel.rect(s, (40, 36, 54), cx + 2, 32, 6, 7)
    # chest plate
    pixel.rect(s, (58, 52, 76), cx - 10, 16 + bob, 20, 13)
    pixel.rect(s, (84, 76, 106), cx - 10, 16 + bob, 20, 2)
    pixel.rect(s, (38, 32, 50), cx - 10, 27 + bob, 20, 3)
    # glowing core rune
    pixel.rect(s, P["storm2"], cx - 3, 21 + bob, 6, 5)
    pixel.rect(s, P["storm0"], cx - 2, 22 + bob, 4, 3)
    pixel.px(s, (255, 255, 255), cx - 1, 22 + bob)
    # shoulders
    pixel.ellipse(s, (72, 64, 90), cx - 11, 17 + bob, 5, 4)
    pixel.ellipse(s, (72, 64, 90), cx + 11, 17 + bob, 5, 4)
    # helmet
    pixel.rect(s, (54, 48, 70), cx - 6, 6 + bob, 12, 9)
    pixel.rect(s, (88, 80, 110), cx - 6, 6 + bob, 12, 2)
    pixel.rect(s, (34, 28, 44), cx - 4, 10 + bob, 8, 4)
    pixel.rect(s, P["storm1"], cx - 4, 11 + bob, 2, 2)
    pixel.rect(s, P["storm1"], cx + 2, 11 + bob, 2, 2)
    # horns
    pixel.poly(s, (120, 104, 90), [(cx - 6, 6 + bob), (cx - 11, 0 + bob), (cx - 8, 7 + bob)])
    pixel.poly(s, (120, 104, 90), [(cx + 6, 6 + bob), (cx + 11, 0 + bob), (cx + 8, 7 + bob)])
    return _fin(s, 1)


def _enemy_wraith_fast(frame: int) -> pygame.Surface:
    s = pixel.new(24, 28)
    cx = 12
    float_y = 1 if frame else 0
    pixel.ellipse(s, (0, 0, 0, 55), cx, 25, 6, 2)
    pixel.poly(s, (30, 24, 52), [(cx, 2 + float_y), (cx + 8, 13 + float_y), (cx + 6, 22), (cx + 2, 19), (cx, 24), (cx - 2, 19), (cx - 6, 22), (cx - 8, 13 + float_y)])
    pixel.poly(s, (44, 38, 74), [(cx, 5 + float_y), (cx + 5, 14 + float_y), (cx + 3, 19), (cx, 21), (cx - 3, 19), (cx - 5, 14 + float_y)])
    pixel.rect(s, P["flame1"], cx - 2, 10 + float_y, 2, 2)
    pixel.rect(s, P["flame1"], cx + 1, 10 + float_y, 2, 2)
    pixel.px(s, (255, 255, 255), cx - 2, 10 + float_y)
    pixel.px(s, (255, 255, 255), cx + 1, 10 + float_y)
    return _fin(s, 1)


def _enemy_golem_heavy(frame: int) -> pygame.Surface:
    s = pixel.new(34, 34)
    cx, cy = 17, 20
    step = frame
    pixel.ellipse(s, (0, 0, 0, 80), cx, 30, 12, 3)
    pixel.rect(s, (44, 46, 54), cx - 10, 24, 8, 7 + step)
    pixel.rect(s, (44, 46, 54), cx + 2, 24, 8, 8 - step)
    pixel.rect(s, (68, 70, 82), cx - 10, 10, 20, 16)
    pixel.rect(s, (92, 94, 106), cx - 10, 10, 20, 2)
    pixel.rect(s, (48, 50, 60), cx - 10, 23, 20, 3)
    pixel.rect(s, (62, 64, 76), cx - 14, 13 + step, 6, 10)
    pixel.rect(s, (62, 64, 76), cx + 8, 13 - step, 6, 10)
    pixel.rect(s, (82, 84, 98), cx - 5, 4, 10, 9)
    pixel.rect(s, (110, 112, 128), cx - 5, 4, 10, 2)
    pixel.rect(s, P["flame1"], cx - 3, 8, 2, 2)
    pixel.rect(s, P["flame1"], cx + 2, 8, 2, 2)
    return _fin(s)


def _enemy_slime_split(frame: int) -> pygame.Surface:
    s = pixel.new(24, 22)
    cx, cy = 12, 16
    squash = 1 if frame else 0
    pixel.ellipse(s, (0, 0, 0, 70), cx, 20, 8, 2)
    rx, ry = 8 + squash, 6 - squash
    pixel.ellipse(s, P["rune1"], cx, cy, rx, ry)
    pixel.ellipse(s, (196, 240, 190), cx, cy - 1, rx - 1, ry - 1)
    pixel.ellipse(s, P["rune0"], cx - 3, cy - 3, 4, 2)
    pixel.px(s, (255, 255, 255), cx - 4, cy - 4)
    for dx in (-3, 3):
        pixel.rect(s, (30, 16, 50), cx + dx - 1, cy - 2, 2, 3)
        pixel.px(s, (240, 255, 240), cx + dx - 1, cy - 2)
    pixel.rect(s, (30, 16, 50), cx, cy + 3, 3, 1)
    return _fin(s, 1)


def _enemy_wisp_burn(frame: int) -> pygame.Surface:
    s = pixel.new(22, 24)
    cx, cy = 11, 11
    bob = 1 if frame else -1
    pixel.ellipse(s, (0, 0, 0, 50), cx, 21, 5, 2)
    for i in range(3):
        pixel.px(s, pixel.alpha(P["flame2"], 160), cx - 2 + i, cy + 7 - i * 2 - bob)
    pixel.circle(s, pixel.alpha(P["flame2"], 120), cx, cy, 7)
    pixel.circle(s, pixel.alpha(P["flame2"], 180), cx, cy, 5)
    pixel.circle(s, P["flame0"], cx, cy + bob, 3)
    pixel.circle(s, P["flame1"], cx, cy + bob, 1)
    pixel.px(s, (30, 16, 10), cx - 2, cy + bob)
    pixel.px(s, (30, 16, 10), cx + 2, cy + bob)
    return s.convert_alpha()


def _enemy_wraith_drain(frame: int) -> pygame.Surface:
    s = pixel.new(28, 32)
    cx = 14
    float_y = 1 if frame else 0
    pixel.ellipse(s, (0, 0, 0, 55), cx, 29, 8, 2)
    pixel.poly(s, (30, 24, 52), [(cx, 4 + float_y), (cx + 10, 16 + float_y), (cx + 8, 26), (cx + 4, 23), (cx, 28), (cx - 4, 23), (cx - 8, 26), (cx - 10, 16 + float_y)])
    pixel.poly(s, (44, 38, 74), [(cx, 7 + float_y), (cx + 7, 17 + float_y), (cx + 5, 22), (cx, 25), (cx - 5, 22), (cx - 7, 17 + float_y)])
    pixel.rect(s, P["storm1"], cx - 3, 12 + float_y, 2, 2)
    pixel.rect(s, P["storm1"], cx + 2, 12 + float_y, 2, 2)
    pixel.px(s, (255, 255, 255), cx - 3, 12 + float_y)
    pixel.px(s, (255, 255, 255), cx + 2, 12 + float_y)
    return _fin(s, 1)


def _enemy_golem_crystal(frame: int) -> pygame.Surface:
    s = pixel.new(32, 32)
    cx, cy = 16, 19
    step = frame
    pixel.ellipse(s, (0, 0, 0, 80), cx, 28, 11, 3)
    pixel.rect(s, (50, 52, 66), cx - 9, 23, 7, 6 + step)
    pixel.rect(s, (50, 52, 66), cx + 2, 23, 7, 7 - step)
    pixel.rect(s, (76, 78, 92), cx - 9, 9, 18, 16)
    pixel.rect(s, (110, 112, 128), cx - 9, 9, 18, 2)
    pixel.rect(s, (54, 56, 68), cx - 9, 22, 18, 3)
    pixel.rect(s, (70, 72, 84), cx - 13, 12 + step, 5, 9)
    pixel.rect(s, (70, 72, 84), cx + 8, 12 - step, 5, 9)
    pixel.rect(s, (86, 88, 104), cx - 5, 3, 10, 8)
    pixel.rect(s, (110, 112, 128), cx - 5, 3, 10, 2)
    pixel.rect(s, P["arcane1"], cx - 3, 7, 2, 2)
    pixel.rect(s, P["arcane1"], cx + 2, 7, 2, 2)
    return _fin(s)


def _enemy_wisp_shock(frame: int) -> pygame.Surface:
    s = pixel.new(22, 24)
    cx, cy = 11, 11
    bob = 1 if frame else -1
    pixel.ellipse(s, (0, 0, 0, 50), cx, 21, 5, 2)
    for i in range(3):
        pixel.px(s, pixel.alpha(P["storm1"], 160), cx - 2 + i, cy + 7 - i * 2 - bob)
    pixel.circle(s, pixel.alpha(P["storm1"], 120), cx, cy, 7)
    pixel.circle(s, pixel.alpha(P["storm1"], 180), cx, cy, 5)
    pixel.circle(s, P["storm0"], cx, cy + bob, 3)
    pixel.circle(s, P["storm1"], cx, cy + bob, 1)
    pixel.px(s, (30, 16, 50), cx - 2, cy + bob)
    pixel.px(s, (30, 16, 50), cx + 2, cy + bob)
    return s.convert_alpha()


def _enemy_boss_void(frame: int) -> pygame.Surface:
    s = pixel.new(48, 48)
    cx, cy = 24, 26
    bob = 1 if frame else 0
    pixel.ellipse(s, (0, 0, 0, 90), cx, 45, 16, 3)
    pixel.poly(s, (46, 26, 58), [(cx - 14, 16 + bob), (cx + 14, 16 + bob), (cx + 17, 42), (cx + 8, 38), (cx, 44), (cx - 8, 38), (cx - 17, 42)])
    pixel.poly(s, (66, 38, 82), [(cx - 11, 18 + bob), (cx + 11, 18 + bob), (cx + 12, 38), (cx, 41), (cx - 12, 38)])
    pixel.rect(s, (40, 36, 54), cx - 9, 36, 8, 8)
    pixel.rect(s, (40, 36, 54), cx + 1, 36, 8, 8)
    pixel.rect(s, (58, 52, 76), cx - 12, 18 + bob, 24, 15)
    pixel.rect(s, (84, 76, 106), cx - 12, 18 + bob, 24, 2)
    pixel.rect(s, (38, 32, 50), cx - 12, 31 + bob, 24, 3)
    pixel.rect(s, P["flame3"], cx - 4, 23 + bob, 8, 6)
    pixel.rect(s, P["flame1"], cx - 3, 24 + bob, 6, 4)
    pixel.px(s, (255, 255, 255), cx - 1, 24 + bob)
    pixel.ellipse(s, (72, 64, 90), cx - 13, 19 + bob, 6, 5)
    pixel.ellipse(s, (72, 64, 90), cx + 13, 19 + bob, 6, 5)
    pixel.rect(s, (54, 48, 70), cx - 7, 8 + bob, 14, 10)
    pixel.rect(s, (88, 80, 110), cx - 7, 8 + bob, 14, 2)
    pixel.rect(s, (34, 28, 44), cx - 5, 12 + bob, 10, 5)
    pixel.rect(s, P["flame1"], cx - 5, 13 + bob, 2, 2)
    pixel.rect(s, P["flame1"], cx + 4, 13 + bob, 2, 2)
    pixel.poly(s, (120, 104, 90), [(cx - 7, 8 + bob), (cx - 13, 2 + bob), (cx - 10, 9 + bob)])
    pixel.poly(s, (120, 104, 90), [(cx + 7, 8 + bob), (cx + 13, 2 + bob), (cx + 10, 9 + bob)])
    return _fin(s, 1)


# ---------------------------------------------------------------------------
# Projectiles, icons, cursor
# ---------------------------------------------------------------------------

def _proj_arcane() -> pygame.Surface:
    s = pixel.new(10, 10)
    pixel.circle(s, pixel.alpha(P["arcane2"], 120), 5, 5, 4)
    pixel.circle(s, P["arcane0"], 5, 5, 2)
    pixel.rect(s, (255, 255, 255), 4, 4, 2, 2)
    return s.convert_alpha()


def _proj_frost() -> pygame.Surface:
    s = pixel.new(8, 11)
    pixel.poly(s, P["frost2"], [(4, 0), (7, 5), (4, 10), (1, 5)])
    pixel.poly(s, P["frost1"], [(4, 1), (5, 5), (4, 8)])
    pixel.px(s, (255, 255, 255), 4, 2)
    return s.convert_alpha()


def _proj_fire() -> pygame.Surface:
    s = pixel.new(12, 12)
    pixel.circle(s, pixel.alpha(P["flame3"], 120), 6, 6, 5)
    pixel.circle(s, P["flame2"], 6, 6, 4)
    pixel.circle(s, P["flame0"], 6, 6, 3)
    pixel.circle(s, P["flame1"], 6, 6, 1)
    return s.convert_alpha()


def _icon_coin() -> pygame.Surface:
    s = pixel.new(12, 12)
    pixel.circle(s, P["gold2"], 6, 6, 5)
    pixel.circle(s, P["gold"], 6, 6, 4)
    pixel.circle(s, P["gold1"], 5, 5, 2)
    pixel.px(s, P["gold2"], 6, 4)
    pixel.px(s, P["gold2"], 6, 7)
    pixel.px(s, P["gold2"], 5, 6)
    pixel.px(s, P["gold2"], 7, 6)
    return _fin(s, 0)


def _icon_heart() -> pygame.Surface:
    s = pixel.new(12, 11)
    pixel.rect(s, P["heart"], 2, 2, 3, 2)
    pixel.rect(s, P["heart"], 7, 2, 3, 2)
    pixel.rect(s, P["heart"], 1, 4, 10, 3)
    pixel.rect(s, P["heart"], 3, 7, 6, 2)
    pixel.px(s, P["heart"], 5, 9)
    pixel.px(s, P["heart1"], 2, 3)
    pixel.px(s, P["heart1"], 3, 3)
    pixel.px(s, P["heart1"], 4, 4)
    return _fin(s, 0)


def _icon_wave() -> pygame.Surface:
    s = pixel.new(12, 12)
    pixel.circle(s, P["storm2"], 6, 6, 5)
    pixel.circle(s, P["storm0"], 6, 6, 3)
    pixel.circle(s, P["panel"], 6, 6, 1)
    return _fin(s, 0)


def _spell_meteor() -> pygame.Surface:
    s = pixel.new(24, 24)
    pixel.poly(s, P["flame2"], [(3, 21), (11, 9), (14, 12), (6, 23)])
    pixel.circle(s, P["flame0"], 7, 20, 3)
    pixel.circle(s, P["flame1"], 8, 21, 1)
    pixel.circle(s, P["stone2"], 16, 8, 5)
    pixel.circle(s, P["stone0"], 16, 7, 5)
    pixel.circle(s, P["stone1"], 14, 5, 2)
    return s.convert_alpha()


def _spell_nova() -> pygame.Surface:
    s = pixel.new(24, 24)
    cx = cy = 12
    for ang in (0, 1, 2, 3, 4, 5):
        a = ang * math.pi / 3
        pixel.line(s, P["frost1"], cx, cy, cx + math.cos(a) * 8, cy + math.sin(a) * 8)
        pixel.px(s, P["frost0"], cx + math.cos(a) * 5, cy + math.sin(a) * 5)
    pixel.circle(s, P["frost1"], cx, cy, 2)
    return s.convert_alpha()


def _spell_bless() -> pygame.Surface:
    s = pixel.new(24, 24)
    pixel.rect(s, P["rune0"], 10, 5, 4, 14)
    pixel.rect(s, P["rune0"], 5, 10, 14, 4)
    pixel.rect(s, P["rune1"], 11, 6, 2, 12)
    pixel.px(s, (255, 255, 255), 11, 6)
    pixel.circle(s, pixel.alpha(P["rune1"], 60), 12, 12, 8)
    return s.convert_alpha()


def _spell_chain() -> pygame.Surface:
    s = pixel.new(24, 24)
    pixel.line(s, P["storm0"], 4, 4, 20, 20)
    pixel.line(s, P["storm0"], 20, 4, 4, 20)
    pixel.line(s, P["storm0"], 4, 12, 20, 12)
    pixel.line(s, P["storm0"], 12, 4, 12, 20)
    pixel.circle(s, P["storm1"], 12, 12, 3)
    pixel.px(s, (255, 255, 255), 12, 12)
    return s.convert_alpha()


def _spell_time() -> pygame.Surface:
    s = pixel.new(24, 24)
    pixel.circle(s, P["arcane0"], 12, 12, 8)
    pixel.circle(s, P["arcane1"], 12, 12, 4)
    pixel.line(s, P["arcane1"], 12, 4, 12, 8)
    pixel.line(s, P["arcane1"], 12, 16, 12, 20)
    pixel.line(s, P["arcane1"], 4, 12, 8, 12)
    pixel.line(s, P["arcane1"], 16, 12, 20, 12)
    pixel.px(s, (255, 255, 255), 12, 12)
    return s.convert_alpha()


def _cursor_wand() -> pygame.Surface:
    s = pixel.new(18, 18)
    pixel.line(s, (120, 92, 68), 2, 16, 11, 7)
    pixel.line(s, (160, 128, 96), 3, 15, 11, 7)
    pixel.circle(s, pixel.alpha(P["arcane0"], 120), 10, 1, 3)
    pixel.circle(s, P["arcane0"], 12, 5, 3)
    pixel.rect(s, (255, 255, 255), 11, 4, 2, 2)
    return _fin(s, 1)


def _cursor_arrow() -> pygame.Surface:
    rows = [
        "#........",
        "##.......",
        "###......",
        "####.....",
        "#####....",
        "######...",
        "#######..",
        "####.....",
        "#..#.....",
        "....#....",
        ".....#...",
    ]
    s = pixel.from_map(rows, {"#": (236, 232, 246)}, 1)
    return _fin(s, 1)


def _boss_aura() -> pygame.Surface:
    s = pixel.new(96, 96)
    for r in range(44, 34, -2):
        s.set_at((0, 0), (0, 0, 0, 0))
        pygame.draw.circle(s, pixel.alpha(P["storm2"], 22), (48, 48), r, 1)
    return s.convert_alpha()


# ---------------------------------------------------------------------------
# Pack
# ---------------------------------------------------------------------------

class Art:
    """Lazily-built collection of every sprite in the game."""

    def __init__(self) -> None:
        rng = random.Random(99)
        self.ground = _build_ground()
        self.soil_overlay = pixel.new(MAP_W, MAP_H)

        self.trees: list[list[pygame.Surface]] = []
        for i in range(len(PROP_TREES)):
            colors = TREE_COLORS[i % len(TREE_COLORS)]
            self.trees.append([
                _tree(rng, *colors, sway=0),
                _tree(rng, *colors, sway=1),
            ])
        self.rocks = [_rock(rng, 1), _rock(rng, 2)]
        self.bushes = [_bush(rng), _bush(rng)]
        self.flowers = [
            _flowers(rng, (206, 160, 255)),
            _flowers(rng, (255, 220, 140)),
            _flowers(rng, (140, 210, 255)),
        ]
        self.mushrooms = [_mushroom(rng), _mushroom(rng)]

        self.torches = _torch_frames()
        self.portal_in = _portal_frames(P["storm0"], P["storm1"])
        self.portal_out = _portal_frames(P["arcane0"], P["arcane1"])

        self.towers = {
            (kind, level): TOWER_BUILDERS[kind](level)
            for kind in TOWER_BUILDERS
            for level in (1, 2, 3, 4, 5)
        }
        self.tower_icons = {
            "arcane": _tower_arcane(1),
            "frost": _tower_frost(1),
            "flame": _tower_flame(1),
            "storm": _tower_storm(1),
            "rune": _tower_rune(1),
        }

        self.enemies = {
            "slime": [_enemy_slime(0), _enemy_slime(1)],
            "wisp": [_enemy_wisp(0), _enemy_wisp(1)],
            "golem": [_enemy_golem(0), _enemy_golem(1)],
            "wraith": [_enemy_wraith(0), _enemy_wraith(1)],
            "boss": [_enemy_boss(0), _enemy_boss(1)],
            "wraith_fast": [_enemy_wraith_fast(0), _enemy_wraith_fast(1)],
            "golem_heavy": [_enemy_golem_heavy(0), _enemy_golem_heavy(1)],
            "slime_split": [_enemy_slime_split(0), _enemy_slime_split(1)],
            "wisp_burn": [_enemy_wisp_burn(0), _enemy_wisp_burn(1)],
            "wraith_drain": [_enemy_wraith_drain(0), _enemy_wraith_drain(1)],
            "golem_crystal": [_enemy_golem_crystal(0), _enemy_golem_crystal(1)],
            "wisp_shock": [_enemy_wisp_shock(0), _enemy_wisp_shock(1)],
            "boss_void": [_enemy_boss_void(0), _enemy_boss_void(1)],
        }

        self.proj = {
            "arcane": _proj_arcane(),
            "frost": _proj_frost(),
            "flame": _proj_fire(),
            "storm": _proj_arcane(),
        }
        self.coin = _icon_coin()
        self.heart = _icon_heart()
        self.wave_icon = _icon_wave()
        self.spell_icons = {
            "meteor": _spell_meteor(),
            "nova": _spell_nova(),
            "bless": _spell_bless(),
            "chain": _spell_chain(),
            "time": _spell_time(),
        }
        self.cursor_wand = _cursor_wand()
        self.cursor_arrow = _cursor_arrow()
        self.boss_aura = _boss_aura()

        # flame frames for braziers / altar (drawn on top of the static sprite)
        self.flames = []
        for i in range(3):
            f = pixel.new(14, 20)
            h = 10 + i
            pixel.ellipse(f, P["flame3"], 7, 12, 4, 7)
            pixel.ellipse(f, P["flame2"], 7, 10, 3, max(3, h - 4))
            pixel.ellipse(f, P["flame0"], 7, 9, 2, max(2, h - 6))
            pixel.ellipse(f, P["flame1"], 7, 9, 1, 2)
            pixel.px(f, P["flame1"], 7, 12)
            self.flames.append(f.convert_alpha())
