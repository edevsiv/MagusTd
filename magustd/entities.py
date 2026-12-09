"""Enemies, towers, projectiles and transient effects."""

from __future__ import annotations

import math
import random

import pygame
from pygame.math import Vector2

from . import pixel
from .config import ENEMIES, PAL, TILE, TOWERS
from .waves import scaled


def _v(x: float, y: float) -> Vector2:
    return Vector2(x, y)


class Enemy:
    def __init__(self, kind: str, wave: int, waypoints: list[tuple[int, int]]) -> None:
        base = ENEMIES[kind]
        stats = scaled(kind, wave)
        self.kind = kind
        self.max_hp = stats["hp"]
        self.hp = stats["hp"]
        self.base_speed = stats["speed"]
        self.speed = stats["speed"]
        self.armor = stats["armor"]
        self.reward = stats["reward"]
        self.lives = stats["lives"]
        self.slow_immune = base.get("slow_immune", False)
        self.radius = base["size"] * 0.42
        self.waypoints = waypoints
        self.pos = Vector2(waypoints[0])
        self.wp = 1
        self.dist = 0.0
        self.dead = False
        self.leaked = False
        self.slow_timer = 0.0
        self.slow_factor = 1.0
        self.burn_timer = 0.0
        self.burn_dps = 0.0
        self.burn_acc = 0.0
        self.hurt = 0.0
        self.anim = random.random() * 4
        self.bob = random.random() * math.tau

    # -- status ----------------------------------------------------------
    def apply_slow(self, factor: float, duration: float) -> None:
        if self.slow_immune:
            return
        if self.slow_timer > 0:
            self.slow_factor = min(self.slow_factor, factor)
        else:
            self.slow_factor = factor
        self.slow_timer = max(self.slow_timer, duration)

    def apply_burn(self, dps: float, duration: float) -> None:
        self.burn_dps = max(self.burn_dps, dps)
        self.burn_timer = max(self.burn_timer, duration)

    def take_damage(self, amount: float, game, ignore_armor: bool = False) -> None:
        if self.dead:
            return
        armor = 0.0 if ignore_armor else self.armor
        self.hp -= amount * (1.0 - armor)
        self.hurt = 1.0
        if self.hp <= 0:
            self.dead = True
            game.on_kill(self)
        else:
            game.hit_sparks(self.pos, self.kind)

    # -- simulation ------------------------------------------------------
    def update(self, dt: float, game) -> None:
        if self.dead:
            return
        self.anim += dt
        self.hurt = max(0.0, self.hurt - dt * 4.0)

        if self.slow_timer > 0:
            self.slow_timer -= dt
            if self.slow_timer <= 0:
                self.slow_factor = 1.0

        if self.burn_timer > 0:
            self.burn_timer -= dt
            self.burn_acc += dt
            if self.burn_acc >= 0.5:
                self.burn_acc -= 0.5
                self.hp -= self.burn_dps * 0.5
                game.burn_sparks(self.pos)
                if self.hp <= 0:
                    self.dead = True
                    game.on_kill(self)
                    return
            if self.burn_timer <= 0:
                self.burn_dps = 0.0

        speed = self.base_speed * (self.slow_factor if self.slow_timer > 0 else 1.0)
        step = speed * dt
        while step > 0 and self.wp < len(self.waypoints):
            target = Vector2(self.waypoints[self.wp])
            delta = target - self.pos
            dist = delta.length()
            if dist <= step:
                self.pos = target
                self.dist += dist
                step -= dist
                self.wp += 1
            else:
                self.pos += delta / dist * step
                self.dist += step
                step = 0
        if self.wp >= len(self.waypoints) and not self.leaked:
            self.leaked = True
            self.dead = True
            game.leak(self)

    # -- drawing ---------------------------------------------------------
    def frame_index(self, frames) -> int:
        if self.kind == "slime":
            return int(self.anim * 6) % len(frames)
        if self.kind == "wisp":
            return int(self.anim * 5) % len(frames)
        return int(self.anim * 4) % len(frames)


class Tower:
    def __init__(self, kind: str, cell: tuple[int, int], level: int = 1) -> None:
        self.kind = kind
        self.cell = cell
        self.level = level
        self.pos = _v(cell[0] * TILE + TILE / 2, cell[1] * TILE + TILE / 2)
        self.timer = 0.0
        self.spent = TOWERS[kind]["cost"]
        self.anim = random.random() * 6
        self.kills = 0
        self.damage_done = 0.0
        self.flash = 0.0

    # -- stats -----------------------------------------------------------
    @property
    def cfg(self) -> dict:
        return TOWERS[self.kind]

    @property
    def stats(self) -> dict:
        return self.cfg["levels"][self.level - 1]

    def upgrade_cost(self) -> int | None:
        ups = self.cfg["upgrade"]
        if self.level - 1 < len(ups):
            return ups[self.level - 1]
        return None

    def can_upgrade(self) -> bool:
        return self.level < 5

    def range_px(self) -> float:
        return float(self.stats["range"])

    # -- simulation ------------------------------------------------------
    def update(self, dt: float, game) -> None:
        self.anim += dt
        self.flash = max(0.0, self.flash - dt * 4)
        if self.kind == "rune":
            return
        dmg_mult, speed_mult = game.buff_for(self)
        self.timer -= dt * speed_mult
        if self.timer > 0:
            return
        target = game.find_target(self.pos, self.range_px())
        if target is None:
            return
        self.timer = float(self.stats["cd"])
        self.fire(target, game, dmg_mult)

    def fire(self, target: Enemy, game, dmg_mult: float = 1.0) -> None:
        st = self.stats
        dmg = float(st["dmg"]) * dmg_mult
        self.flash = 1.0
        if self.kind == "storm":
            game.chain_lightning(self, target, dmg, int(st["chain"]), float(st["chain_range"]))
            return
        game.projectiles.append(Projectile(
            kind=self.kind,
            pos=(self.pos.x, self.pos.y - 26),
            target=target,
            dmg=dmg,
            speed=float(st["proj"]),
            splash=float(st.get("splash", 0)),
            slow=float(st.get("slow", 0)),
            slow_time=float(st.get("slow_time", 0)),
            burn=float(st.get("burn", 0)),
            burn_time=float(st.get("burn_time", 0)),
            owner=self,
        ))
        game.tower_shot(self)


class Projectile:
    def __init__(self, kind: str, pos, target: Enemy, dmg: float, speed: float,
                 splash: float = 0.0, slow: float = 0.0, slow_time: float = 0.0,
                 burn: float = 0.0, burn_time: float = 0.0, owner: Tower | None = None) -> None:
        self.kind = kind
        self.pos = Vector2(pos)
        self.target = target
        self.aim = Vector2(target.pos)
        self.dmg = dmg
        self.speed = speed
        self.splash = splash
        self.slow = slow
        self.slow_time = slow_time
        self.burn = burn
        self.burn_time = burn_time
        self.owner = owner
        self.dead = False
        self.angle = 0.0

    def update(self, dt: float, game) -> None:
        if self.target is not None and not self.target.dead:
            self.aim = Vector2(self.target.pos.x, self.target.pos.y - 7)
        delta = self.aim - self.pos
        dist = delta.length()
        step = self.speed * dt
        if dist > 0:
            self.angle = math.degrees(math.atan2(delta.y, delta.x))
        if dist <= max(step, 6):
            self.pos = self.aim
            self.explode(game)
            return
        self.pos += delta / dist * step
        if self.kind in ("flame", "arcane") and random.random() < 0.45:
            game.projectile_trail(self)

    def explode(self, game) -> None:
        self.dead = True
        if self.splash > 0:
            game.damage_area(self.pos, self.splash, self.dmg, self.kind,
                             slow=self.slow, slow_time=self.slow_time,
                             burn=self.burn, burn_time=self.burn_time,
                             source=self.owner, primary=self.target)
            game.explode(self.pos, self.splash, self.kind)
        else:
            if self.target is not None and not self.target.dead and (self.target.pos - self.pos).length() <= 14:
                self.target.take_damage(self.dmg, game)
            game.impact(self.pos, self.kind)


# ---------------------------------------------------------------------------
# Effects
# ---------------------------------------------------------------------------

class Effect:
    alive = True

    def update(self, dt: float, game) -> None:  # pragma: no cover - interface
        raise NotImplementedError

    def draw(self, surf: pygame.Surface) -> None:  # pragma: no cover - interface
        raise NotImplementedError


class Ring(Effect):
    def __init__(self, pos, r0: float, r1: float, color, life: float = 0.35, width: int = 1) -> None:
        self.pos = Vector2(pos)
        self.r0, self.r1 = r0, r1
        self.color = color
        self.life = life
        self.max_life = life
        self.width = width

    def update(self, dt, game) -> None:
        self.life -= dt
        if self.life <= 0:
            self.alive = False

    def draw(self, surf) -> None:
        t = 1.0 - max(0.0, self.life) / self.max_life
        r = self.r0 + (self.r1 - self.r0) * t
        a = int(220 * (1.0 - t))
        if r < 1 or a <= 6:
            return
        size = int(r * 2 + 6)
        layer = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(layer, pixel.alpha(self.color, a), (size // 2, size // 2), int(r), self.width)
        surf.blit(layer, (int(self.pos.x - size / 2), int(self.pos.y - size / 2)))


class Flash(Effect):
    def __init__(self, pos, radius: float, color, life: float = 0.16) -> None:
        self.pos = Vector2(pos)
        self.radius = radius
        self.color = color
        self.life = life
        self.max_life = life

    def update(self, dt, game) -> None:
        self.life -= dt
        if self.life <= 0:
            self.alive = False

    def draw(self, surf) -> None:
        t = max(0.0, self.life) / self.max_life
        g = pixel.glow(int(self.radius), self.color, strength=0.9 * t, power=1.6)
        surf.blit(g, (int(self.pos.x - g.get_width() / 2), int(self.pos.y - g.get_height() / 2)),
                  special_flags=pygame.BLEND_RGBA_ADD)


class Lightning(Effect):
    def __init__(self, points: list[Vector2], color, life: float = 0.22) -> None:
        self.points = [Vector2(p) for p in points]
        self.color = color
        self.life = life
        self.max_life = life

    def update(self, dt, game) -> None:
        self.life -= dt
        if self.life <= 0:
            self.alive = False

    def draw(self, surf) -> None:
        t = max(0.0, self.life) / self.max_life
        core = (255, 255, 255) if t > 0.35 else self.color
        xs = [p.x for p in self.points]
        ys = [p.y for p in self.points]
        pad = 8
        size = (int(max(xs) - min(xs)) + pad * 2, int(max(ys) - min(ys)) + pad * 2)
        if size[0] <= 0 or size[1] <= 0:
            return
        layer = pygame.Surface(size, pygame.SRCALPHA)
        origin = Vector2(min(xs) - pad, min(ys) - pad)
        for a, b in zip(self.points, self.points[1:]):
            pts = [a - origin]
            segments = 5
            for i in range(1, segments):
                p = a.lerp(b, i / segments) - origin
                off = Vector2(random.uniform(-3, 3), random.uniform(-3, 3))
                pts.append(p + off)
            pts.append(b - origin)
            for p, q in zip(pts, pts[1:]):
                pygame.draw.line(layer, pixel.alpha(self.color, int(120 * t)), p, q, 3)
            for p, q in zip(pts, pts[1:]):
                pygame.draw.line(layer, pixel.alpha(core, int(240 * t)), p, q, 1)
        surf.blit(layer, (int(origin.x), int(origin.y)))


class Meteor(Effect):
    def __init__(self, pos, damage: float, radius: float, delay: float = 0.65) -> None:
        self.pos = Vector2(pos)
        self.damage = damage
        self.radius = radius
        self.delay = delay
        self.timer = 0.0
        self.alive = True

    def update(self, dt, game) -> None:
        self.timer += dt
        if self.timer >= self.delay:
            self.alive = False
            game.meteor_impact(self.pos, self.damage, self.radius)

    def draw(self, surf) -> None:
        t = min(1.0, self.timer / self.delay)
        # telegraph
        r = self.radius * (0.5 + 0.5 * t)
        size = int(self.radius * 2 + 8)
        layer = pygame.Surface((size, size), pygame.SRCALPHA)
        px = size // 2
        pygame.draw.circle(layer, pixel.alpha(PAL["flame2"], int(120 + 100 * t)), (px, px), int(r), 1)
        pygame.draw.circle(layer, pixel.alpha(PAL["flame1"], 70), (px, px), int(self.radius), 1)
        surf.blit(layer, (int(self.pos.x - size / 2), int(self.pos.y - size / 2)))
        # falling rock
        y = self.pos.y - (1.0 - t) * 220
        x = self.pos.x - (1.0 - t) * 70
        g = pixel.glow(26, PAL["flame2"], 0.8, 2.0)
        surf.blit(g, (int(x - 26), int(y - 26)), special_flags=pygame.BLEND_RGBA_ADD)
        pygame.draw.circle(surf, PAL["stone2"], (int(x), int(y)), 7)
        pygame.draw.circle(surf, PAL["stone0"], (int(x) - 1, int(y) - 1), 6)
        pygame.draw.circle(surf, PAL["stone1"], (int(x) - 3, int(y) - 3), 2)


class FloatText(Effect):
    def __init__(self, pos, text: str, color, life: float = 0.9, vy: float = -22) -> None:
        self.pos = Vector2(pos)
        self.text = text
        self.color = color
        self.life = life
        self.max_life = life
        self.vy = vy

    def update(self, dt, game) -> None:
        self.life -= dt
        self.pos.y += self.vy * dt
        if self.life <= 0:
            self.alive = False

    def draw(self, surf) -> None:
        from .font import font
        t = max(0.0, self.life) / self.max_life
        col = pixel.alpha(self.color, int(255 * min(1.0, t * 2.2)))
        if t > 0.15:
            font.draw(surf, self.text, (self.pos.x, self.pos.y), col, 1, align="center", valign="middle")


class Particle:
    __slots__ = ("pos", "vel", "life", "max_life", "color", "size", "gravity", "additive", "drag")

    def __init__(self, pos, vel, life, color, size=2, gravity=0.0, additive=False, drag=0.0) -> None:
        self.pos = Vector2(pos)
        self.vel = Vector2(vel)
        self.life = life
        self.max_life = life
        self.color = color
        self.size = size
        self.gravity = gravity
        self.additive = additive
        self.drag = drag

    def update(self, dt: float) -> None:
        self.life -= dt
        self.vel.y += self.gravity * dt
        if self.drag:
            self.vel *= max(0.0, 1.0 - self.drag * dt)
        self.pos += self.vel * dt

    def draw(self, surf: pygame.Surface) -> None:
        t = max(0.0, self.life) / self.max_life
        c = self.color
        a = int(255 * min(1.0, t * 1.6))
        size = max(1, int(self.size * (0.4 + 0.6 * t)))
        if self.additive:
            g = pixel.glow(size * 3 + 2, c[:3], 0.55 * t, 1.8)
            surf.blit(g, (int(self.pos.x - g.get_width() / 2), int(self.pos.y - g.get_height() / 2)),
                      special_flags=pygame.BLEND_RGBA_ADD)
        pygame.draw.rect(surf, pixel.alpha(c, a), (int(self.pos.x), int(self.pos.y), size, size))
