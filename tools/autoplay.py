"""Headless autoplay used for balancing and smoke-testing.

Run with:  SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy .venv/bin/python tools/autoplay.py
"""

from __future__ import annotations

import math
import os
import sys
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

pygame.display.set_mode((640, 360))
pygame.init()

from magustd.art import Art
from magustd.audio import Audio
from magustd.config import MAX_WAVES, TILE, TOWERS, TOWER_ORDER
from magustd.game import Game
from magustd.mapdata import BUILDABLE, PATH_CELLS, cell_center


def score_cell(cell, towers):
    """Pick buildable cells that cover the most path."""
    cx, cy = cell_center(cell)
    score = 0.0
    for path in PATH_CELLS:
        px = path[0] * TILE + TILE / 2
        py = path[1] * TILE + TILE / 2
        d = math.hypot(px - cx, py - cy)
        if d <= 110:
            score += 1.0 - d / 110
    for t in towers:
        d = math.hypot(t.pos.x - cx, t.pos.y - cy)
        if d < 34:
            score -= 4.0
        elif d < 60:
            score -= 0.6
    return score


def build_order():
    """A sane human-ish plan: mix of towers, rune in the middle."""
    order = ["arcane", "arcane", "frost", "arcane", "flame", "storm", "rune"]
    while len(order) < 26:
        order += ["arcane", "frost", "flame", "storm", "arcane", "rune"]
    return order


def run(verbose: bool = True, max_towers: int = 31, call_early: bool = True,
        upgrade_cushion: int = 40, draw_every: int = 1):
    canvas = pygame.Surface((640, 360))
    art = Art()
    audio = Audio()
    game = Game(canvas, art, audio, {}, lambda d: None)
    game.state = "playing"
    plan = build_order()
    plan_i = 0
    frame = 0
    draw_times = []
    wall = time.time()
    log = []

    while game.state == "playing" and frame < 60 * 60 * 40:
        frame += 1
        dt = 1.0 / 60.0

        # -- economy: build then upgrade
        while plan_i < len(plan) and len(game.towers) < max_towers:
            kind = plan[plan_i]
            cost = TOWERS[kind]["cost"]
            if game.gold < cost:
                break
            choices = []
            for cell in BUILDABLE:
                if cell in game.tower_grid:
                    continue
                choices.append((score_cell(cell, game.towers), cell))
            if not choices:
                break
            choices.sort(reverse=True)
            cell = choices[0][1]
            game.build_kind = kind
            game._place_tower(kind, cell)
            game.build_kind = None
            plan_i += 1

        if frame % 30 == 0:
            for tower in sorted(game.towers, key=lambda t: t.level):
                cost = tower.upgrade_cost()
                if cost is not None and game.gold >= cost + upgrade_cushion:
                    game.selected = tower
                    game._upgrade_selected()
                    break

        # -- spells when the crowd is big
        if frame % 20 == 0 and game.enemies:
            if game.spell_cd["meteor"] <= 0:
                best = max(game.enemies, key=lambda e: sum(
                    1 for o in game.enemies if (o.pos - e.pos).length() < 46))
                crowd = sum(1 for o in game.enemies if (o.pos - best.pos).length() < 46)
                if crowd >= 4:
                    game._cast_spell("meteor", best.pos)
            if game.spell_cd["nova"] <= 0 and len(game.enemies) >= 8:
                game._cast_spell("nova", None)
            if game.spell_cd["bless"] <= 0 and game.lives <= 12:
                game._cast_spell("bless", None)

        # -- call waves early once the board is calm
        if call_early and not game.wave_active and game.prep_timer > 2.0 \
                and game.wave < MAX_WAVES and frame > 120:
            game._call_wave()

        game.update(dt)
        if frame % draw_every == 0:
            t0 = time.perf_counter()
            game.draw()
            draw_times.append(time.perf_counter() - t0)

        if frame % 600 == 0:
            log.append(f"t={frame / 60:6.1f}s wave={game.wave:2d} lives={game.lives:2d} "
                       f"gold={game.gold:4d} towers={len(game.towers):2d} "
                       f"enemies={len(game.enemies):2d} state={game.state}")

    wall = time.time() - wall
    draw_avg = sum(draw_times) / max(1, len(draw_times))
    if verbose:
        for line in log:
            print(line)
        print(f"final: state={game.state} wave={game.wave} lives={game.lives} "
              f"kills={game.kills} score={game.score} gold={game.gold} "
              f"towers={len(game.towers)}")
        print(f"frames={frame} wall={wall:.1f}s draw_avg={draw_avg * 1000:.2f}ms")
    return game, draw_avg


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--max-towers", type=int, default=31)
    ap.add_argument("--no-early", action="store_true")
    ap.add_argument("--cushion", type=int, default=40)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--draw-every", type=int, default=1)
    args = ap.parse_args()
    run(verbose=not args.quiet, max_towers=args.max_towers,
        call_early=not args.no_early, upgrade_cushion=args.cushion,
        draw_every=args.draw_every)
