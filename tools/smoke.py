"""Targeted logic checks (no test framework needed): python tools/smoke.py"""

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
from magustd.config import MAX_WAVES, SELL_RATIO, SPELLS, START_GOLD, START_LIVES, TOWERS
from magustd.game import Game
from magustd.mapdata import BUILDABLE, PATH_CELLS

failures: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    if cond:
        print(f"ok   {name}")
    else:
        print(f"FAIL {name} {detail}")
        failures.append(name)


def fresh(save=None):
    saved = {}
    canvas = pygame.Surface((640, 360))
    game = Game(canvas, Art(), Audio(), save or {}, lambda d: saved.update(d))
    return game, saved


def main() -> int:
    game, saved = fresh({"best_score": 1234})
    check("start gold", game.gold == START_GOLD, str(game.gold))
    check("start lives", game.lives == START_LIVES, str(game.lives))
    check("best score loaded", game.best_score == 1234)

    # --- build, upgrade, sell
    game.state = "playing"
    cell = sorted(BUILDABLE)[0]
    game.selected = None
    game.build_kind = "arcane"
    gold = game.gold
    game.on_click((cell[0] * 30 + 15, cell[1] * 30 + 15), 1)
    check("build spends gold", game.gold == gold - TOWERS["arcane"]["cost"], str(game.gold))
    check("tower registered", cell in game.tower_grid and game.selected is not None)
    tower = game.selected
    gold, spent = game.gold, tower.spent
    game._upgrade_selected()
    check("upgrade level", tower.level == 2, str(tower.level))
    check("upgrade spends gold", game.gold == gold - TOWERS["arcane"]["upgrade"][0], str(game.gold))
    refund = int(tower.spent * SELL_RATIO)
    gold = game.gold
    game._sell_selected()
    check("sell refunds", game.gold == gold + refund, f"{game.gold} vs {gold + refund}")
    check("cell freed", cell not in game.tower_grid)

    # --- cannot build on the path or the pond
    check("path not buildable", PATH_CELLS[0] not in BUILDABLE)

    # --- waves
    game.reset_run()
    game.state = "playing"
    game._start_wave()
    check("wave 1 starts", game.wave == 1 and game.wave_active)
    game.wave_time = 999
    for _ in range(30):
        game.update(1 / 60)
    check("wave 1 spawned enemies", len(game.enemies) > 0, str(len(game.enemies)))

    # every enemy kind can walk the path without exploding
    from magustd.entities import Enemy
    from magustd.mapdata import WAYPOINTS
    for kind in ("slime", "wisp", "golem", "wraith", "boss"):
        e = Enemy(kind, 1, WAYPOINTS)
        for _ in range(60 * 120):
            e.update(1 / 60, game)
            if e.dead:
                break
        check(f"{kind} reaches the exit", e.leaked, f"dead={e.dead} leaked={e.leaked}")

    # --- spells
    game.reset_run()
    game.state = "playing"
    game._start_wave()
    game.wave_time = 999
    for _ in range(60):
        game.update(1 / 60)
    assert game.enemies, "setup: meteor test needs spawned enemies"
    count = len(game.enemies)
    total_hp = sum(e.hp for e in game.enemies)
    meteor_target = next((e for e in game.enemies if not e.dead), game.enemies[0]).pos
    game._cast_spell("meteor", meteor_target)
    for _ in range(120):
        game.update(1 / 60)
    check(
        "meteor deals damage",
        sum(e.hp for e in game.enemies) < total_hp or len(game.enemies) < count,
        f"before={total_hp}/{count} after={sum(e.hp for e in game.enemies)}/{len(game.enemies)}",
    )
    check("meteor on cooldown", game.spell_cd["meteor"] > 0, str(game.spell_cd["meteor"]))

    game.lives = 10
    game._cast_spell("bless", None)
    check("bless heals", game.lives == 13, str(game.lives))

    # Nova: estado próprio para não depender do meteoro ter deixado inimigos vivos.
    game.reset_run()
    game.state = "playing"
    game._start_wave()
    game.wave_time = 999
    for _ in range(60):
        game.update(1 / 60)
    targets = [e for e in game.enemies if not e.dead and not e.slow_immune]
    if not targets:
        game.enemies.append(Enemy("slime", 1, WAYPOINTS))
        targets = [e for e in game.enemies if not e.dead and not e.slow_immune]
    hp_before = {id(e): e.hp for e in targets}
    game._cast_spell("nova", None)
    check("nova slows", any(e.slow_timer > 0 for e in targets), str([(e.kind, e.slow_timer) for e in targets]))
    check("nova deals damage", any(e.hp < hp_before[id(e)] for e in targets), str([(e.hp, hp_before[id(e)]) for e in targets]))
    check("nova on cooldown", game.spell_cd["nova"] > 0, str(game.spell_cd["nova"]))

    # --- defeat and record persistence
    game.reset_run()
    game._start_wave()
    game.lives = 0
    game.best_score = 0
    game._end_run(False)
    check("defeat state", game.state == "defeat")
    check("score saved", saved.get("best_score") == game.score and game.score > 0, str(saved))

    # --- victory
    game.reset_run()
    game.wave = MAX_WAVES
    game._end_run(True)
    check("victory state", game.state == "victory")

    # --- pause and menu transitions via keys
    game.reset_run()
    game.state = "playing"
    game.on_key(pygame.K_p)
    check("pause", game.state == "paused")
    game.on_key(pygame.K_ESCAPE)
    check("resume", game.state == "playing")
    game.on_key(pygame.K_TAB)
    check("speed toggle", game.speed == 2.0)
    game.on_key(pygame.K_1)
    check("hotkey selects build", game.build_kind == "arcane")
    game.on_key(pygame.K_ESCAPE)
    check("escape cancels build", game.build_kind is None)

    # --- menu buttons
    game.state = "title"
    game.on_click((320, 185), 1)
    check("play button starts game", game.state == "playing")
    game.state = "title"
    game.on_click((320, 217), 1)
    check("help button", game.state == "howto")
    game.on_click((320, 321), 1)
    check("help back", game.state == "title")

    print()
    if failures:
        print(f"{len(failures)} falha(s): {', '.join(failures)}")
        return 1
    print("todos os testes passaram")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
