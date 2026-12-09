"""Render the main states to PNG for the README (headless)."""

from __future__ import annotations

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

pygame.display.set_mode((640, 360))
pygame.init()

from magustd.art import Art
from magustd.audio import Audio
from magustd.config import TILE, TOWERS
from magustd.game import Game
from magustd.mapdata import BUILDABLE, cell_center
from tools.autoplay import score_cell

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "screenshots")
os.makedirs(OUT, exist_ok=True)


def save(canvas, name):
    pygame.image.save(canvas, os.path.join(OUT, name))
    print("saved", name)


def main():
    canvas = pygame.Surface((640, 360))
    art = Art()
    audio = Audio()
    audio.muted = True
    game = Game(canvas, art, audio, {"best_score": 9421}, lambda d: None)

    game.set_mouse((320, 190))
    for _ in range(30):
        game.update(1 / 60)
    game.draw()
    save(canvas, "01-title.png")

    game.state = "howto"
    game.set_mouse((320, 321))
    game.draw()
    save(canvas, "02-howto.png")

    # --- play until wave 6 with a decent board
    game.state = "playing"
    game.reset_run()
    plan = ["arcane", "arcane", "frost", "arcane", "flame", "storm", "rune",
            "frost", "flame", "storm", "arcane", "rune"]
    plan_i = 0
    frame = 0
    shot_taken = False
    while frame < 60 * 240:
        frame += 1
        while plan_i < len(plan):
            kind = plan[plan_i]
            if game.gold < TOWERS[kind]["cost"]:
                break
            cells = [c for c in BUILDABLE if c not in game.tower_grid]
            cells.sort(key=lambda c: score_cell(c, game.towers), reverse=True)
            game.build_kind = kind
            game._place_tower(kind, cells[0])
            game.build_kind = None
            plan_i += 1
        if frame % 45 == 0:
            for tower in sorted(game.towers, key=lambda t: t.level):
                cost = tower.upgrade_cost()
                if cost is not None and game.gold >= cost + 60:
                    game.selected = tower
                    game._upgrade_selected()
                    break

        if not game.wave_active and game.prep_timer > 2.5 and game.wave < 19:
            game._call_wave()

        game.update(1 / 60)

        # a busy mid-wave moment
        if not shot_taken and game.wave >= 6 and len(game.enemies) >= 10:
            game.set_mouse((300, 200))
            game.tooltip = None
            game.draw()
            save(canvas, "03-battle.png")
            shot_taken = True
            # same frame but with a tower selected (panel + range)
            if game.towers:
                target = max(game.towers, key=lambda t: t.level)
                game.selected = target
                game.set_mouse((int(target.pos.x), int(target.pos.y)))
                game.draw()
                save(canvas, "04-tower.png")
                game.selected = None
            break

    # --- pause over a live board
    game.state = "paused"
    game.set_mouse((320, 148))
    game.draw()
    save(canvas, "05-pause.png")

    # --- defeat screen
    game.state = "playing"
    game.lives = 1
    game.wave = 13
    game._start_wave()
    for _ in range(60 * 40):
        game.update(1 / 60)
        if game.state != "playing":
            break
    if game.state == "playing":
        game.lives = 0
        game._end_run(False)
    game.draw()
    save(canvas, "06-defeat.png")

    # --- victory screen
    game.reset_run()
    game.state = "playing"
    game.wave = 20
    game.kills = 358
    game.gold_earned = 5210
    game.lives = 18
    game._end_run(True)
    game.draw()
    save(canvas, "07-victory.png")


if __name__ == "__main__":
    main()
