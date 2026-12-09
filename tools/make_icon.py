"""Generate the app icon (assets/icon.png) from the tower sprite."""

from __future__ import annotations

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

pygame.display.set_mode((8, 8))
pygame.init()

from magustd import pixel
from magustd.art import Art
from magustd.config import PAL

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
os.makedirs(OUT, exist_ok=True)

SIZE = 256


def main() -> None:
    art = Art()
    spr = art.towers[("arcane", 3)]
    icon = pixel.new(32, 32)
    g = pixel.glow(15, PAL["arcane0"], 0.55, 2.2)
    icon.blit(g, (16 - 15, 18 - 15), special_flags=pygame.BLEND_RGBA_ADD)
    mini = pygame.transform.scale(spr, (20, 29))
    icon.blit(mini, (6, 2))
    big = pygame.transform.scale(icon, (SIZE, SIZE))
    pygame.image.save(big, os.path.join(OUT, "icon.png"))
    pygame.image.save(pygame.transform.scale(icon, (32, 32)), os.path.join(OUT, "icon-32.png"))
    print("wrote", os.path.join(OUT, "icon.png"))


if __name__ == "__main__":
    main()
