"""Wave table and difficulty scaling."""

from __future__ import annotations

from .config import ENEMIES

# Each wave is a list of groups: (enemy kind, count, seconds between spawns, delay before the group).
WAVES: list[list[tuple[str, int, float, float]]] = [
    [("slime", 6, 0.90, 0.0)],
    [("slime", 9, 0.80, 0.0)],
    [("slime", 6, 0.80, 0.0), ("wisp", 4, 0.55, 2.0)],
    [("wisp", 8, 0.45, 0.0), ("slime", 6, 0.70, 4.0)],
    [("slime", 10, 0.60, 0.0), ("golem", 1, 1.0, 3.0)],
    [("wisp", 10, 0.40, 0.0), ("slime", 8, 0.65, 3.0)],
    [("golem", 2, 2.0, 0.0), ("wisp", 8, 0.45, 2.0)],
    [("wraith", 5, 0.90, 0.0), ("slime", 8, 0.55, 2.0)],
    [("golem", 3, 1.8, 0.0), ("wisp", 10, 0.38, 2.0), ("slime", 6, 0.5, 4.0)],
    [("boss", 1, 1.0, 0.0), ("wraith", 6, 0.80, 3.0)],
    [("wraith", 8, 0.70, 0.0), ("wisp", 10, 0.35, 2.0)],
    [("golem", 4, 1.6, 0.0), ("wraith", 6, 0.70, 2.0)],
    [("slime", 18, 0.35, 0.0), ("wisp", 12, 0.30, 3.0)],
    [("golem", 5, 1.4, 0.0), ("wraith", 8, 0.60, 2.0)],
    [("wraith", 12, 0.45, 0.0), ("wisp", 14, 0.28, 3.0)],
    [("golem", 6, 1.3, 0.0), ("wraith", 10, 0.55, 2.0), ("slime", 10, 0.4, 4.0)],
    [("wisp", 20, 0.22, 0.0), ("wraith", 10, 0.55, 3.0)],
    [("golem", 8, 1.2, 0.0), ("wraith", 12, 0.5, 2.0)],
    [("slime", 20, 0.3, 0.0), ("wisp", 16, 0.25, 2.0), ("golem", 6, 1.2, 4.0), ("wraith", 10, 0.5, 6.0)],
    [("boss_void", 1, 2.0, 0.0), ("golem_heavy", 4, 1.4, 3.0), ("wraith_drain", 8, 0.6, 4.0)],
]


def total_waves() -> int:
    return len(WAVES)


# Difficulty knobs, kept here so balancing stays in one place.
HP_GROWTH = 0.27       # +hp per wave (compounding is linear in wave number)
BOSS_HP_GROWTH = 0.35
SPEED_GROWTH = 0.014
REWARD_GROWTH = 0.020


def wave_bonus(wave: int) -> int:
    return 18 + wave * 4


def scaled(kind: str, wave: int) -> dict:
    base = ENEMIES[kind]
    hp_mult = 1.0 + HP_GROWTH * (wave - 1)
    if kind == "boss":
        hp_mult = 1.0 + BOSS_HP_GROWTH * (wave - 1)
    return {
        "hp": base["hp"] * hp_mult,
        "speed": base["speed"] * (1.0 + SPEED_GROWTH * (wave - 1)),
        "armor": base["armor"],
        "reward": int(round(base["reward"] * (1.0 + REWARD_GROWTH * (wave - 1)))),
        "lives": base["lives"],
    }


def build_spawn_queue(wave: int) -> list[tuple[float, str]]:
    queue: list[tuple[float, str]] = []
    for kind, count, gap, delay in WAVES[wave - 1]:
        for i in range(count):
            queue.append((delay + i * gap, kind))
    queue.sort(key=lambda item: item[0])
    return queue


def preview(wave: int) -> list[tuple[str, int]]:
    counts: dict[str, int] = {}
    for kind, count, _gap, _delay in WAVES[wave - 1]:
        counts[kind] = counts.get(kind, 0) + count
    # ordem estável: conhecidos primeiro, depois quaisquer tipos novos
    order = ["slime", "wisp", "golem", "wraith", "specter", "golem_heavy",
             "slime_split", "wisp_burn", "wraith_drain", "crystal_golem",
             "wisp_shock", "boss", "boss_void"]
    result = [(k, counts[k]) for k in order if k in counts]
    for k in counts:
        if k not in order:
            result.append((k, counts[k]))
    return result


def wave_hp(wave: int) -> float:
    total = 0.0
    for kind, count, _gap, _delay in WAVES[wave - 1]:
        total += scaled(kind, wave)["hp"] * count
    return total
