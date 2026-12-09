"""Balance sweep: patches difficulty knobs and runs fast headless simulations."""

from __future__ import annotations

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

pygame.display.set_mode((640, 360))
pygame.init()

from magustd import config, waves
import tools.autoplay as ap


def sweep(settings, profiles, verbose=False):
    config.START_LIVES = settings.get("lives", config.START_LIVES)
    waves.HP_GROWTH = settings.get("hp", waves.HP_GROWTH)
    waves.BOSS_HP_GROWTH = settings.get("boss_hp", waves.BOSS_HP_GROWTH)
    waves.SPEED_GROWTH = settings.get("speed", waves.SPEED_GROWTH)
    waves.REWARD_GROWTH = settings.get("reward", waves.REWARD_GROWTH)
    for key, value in settings.get("enemies", {}).items():
        config.ENEMIES[key]["hp"] = value.get("hp", config.ENEMIES[key]["hp"])
        config.ENEMIES[key]["speed"] = value.get("speed", config.ENEMIES[key]["speed"])
        config.ENEMIES[key]["reward"] = value.get("reward", config.ENEMIES[key]["reward"])
        config.ENEMIES[key]["lives"] = value.get("lives", config.ENEMIES[key]["lives"])

    rows = []
    for name, kwargs in profiles.items():
        game, _ = ap.run(verbose=False, **kwargs)
        rows.append((name, game.state, game.wave, game.lives, game.kills, game.gold))
        if verbose:
            print(f"  {name:22s} {game.state:8s} wave={game.wave:2d} lives={game.lives:2d} kills={game.kills}")
    return rows
