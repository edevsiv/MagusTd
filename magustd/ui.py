"""Small immediate-mode UI helpers (buttons, panels, tooltips)."""

from __future__ import annotations

import pygame

from . import pixel
from .config import PAL
from .font import font

P = PAL


def point_in(rect: pygame.Rect, pos) -> bool:
    return rect.collidepoint(pos)


def draw_button(surf: pygame.Surface, rect: pygame.Rect, label: str, hovered: bool,
                style: str = "ghost", enabled: bool = True, scale: int = 1,
                icon: pygame.Surface | None = None) -> None:
    if not enabled:
        # still readable: disabled buttons carry live status (wave countdown)
        fill, border, text = (30, 26, 44), (64, 56, 88), (178, 170, 204)
    elif style == "primary":
        fill = (250, 206, 96) if hovered else (224, 172, 62)
        border = (255, 238, 178) if hovered else (255, 214, 120)
        text = (38, 26, 14)
    elif style == "green":
        fill = (52, 104, 70) if hovered else (40, 82, 58)
        border = (140, 226, 150) if hovered else (92, 170, 110)
        text = (224, 255, 226)
    elif style == "danger":
        fill = (96, 40, 50) if hovered else (76, 32, 42)
        border = (240, 110, 120) if hovered else (180, 78, 88)
        text = (255, 206, 210)
    else:
        fill = (52, 44, 76) if hovered else (34, 29, 50)
        border = (132, 114, 176) if hovered else (66, 56, 96)
        text = (238, 233, 250)

    panel = pixel.panel(rect.w, rect.h, fill, border, cut=2)
    surf.blit(panel, rect.topleft)
    if hovered and enabled:
        pixel.rect(surf, pixel.alpha((255, 255, 255), 30), rect.x + 2, rect.y + 2, rect.w - 4, 1)

    cx = rect.centerx
    if icon is not None:
        iw = icon.get_width()
        total = iw + 4 + font.measure(label, scale)[0]
        ix = rect.centerx - total // 2
        surf.blit(icon, (ix, rect.centery - icon.get_height() // 2))
        font.draw(surf, label, (ix + iw + 4, rect.centery), text, scale, valign="middle")
    else:
        font.draw(surf, label, (cx, rect.centery + 1), text, scale, align="center", valign="middle")


def stat_chip(surf: pygame.Surface, pos, icon: pygame.Surface, value: str, color=None) -> pygame.Rect:
    x, y = pos
    surf.blit(icon, (x, y))
    r = font.draw(surf, value, (x + icon.get_width() + 3, y + icon.get_height() // 2),
                  color or P["text"], 1, valign="middle")
    return r


def tooltip(surf: pygame.Surface, pos, title: str, lines: list[str], width: int = 168) -> None:
    """Draw a tooltip anchored to the mouse, kept inside the canvas."""
    pad = 6
    line_h = 11
    h = pad * 2 + 10 + len(lines) * line_h
    x = min(pos[0] + 12, surf.get_width() - width - 4)
    y = min(pos[1] + 10, surf.get_height() - h - 4)
    x = max(4, x)
    y = max(4, y)
    panel = pixel.panel(width, h, (22, 18, 34), (92, 78, 128), cut=2)
    surf.blit(panel, (x, y))
    font.draw(surf, title, (x + pad, y + pad), P["gold1"], 1)
    pixel.rect(surf, (60, 50, 88), x + pad, y + pad + 10, width - pad * 2, 1)
    for i, line in enumerate(lines):
        font.draw(surf, line, (x + pad, y + pad + 15 + i * line_h), P["text_soft"], 1)


def key_hint(surf: pygame.Surface, pos, key: str, label: str = "", color=None) -> None:
    """Little key cap followed by an optional label."""
    x, y = pos
    w = max(10, font.measure(key)[0] + 6)
    panel = pixel.panel(w, 11, (40, 34, 58), (80, 68, 112), cut=1)
    surf.blit(panel, (x, y))
    font.draw(surf, key, (x + w // 2, y + 6), color or P["text"], 1, align="center", valign="middle")
    if label:
        font.draw(surf, label, (x + w + 4, y + 6), P["text_dim"], 1, valign="middle")
