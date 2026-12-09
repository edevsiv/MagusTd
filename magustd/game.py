"""MagusTD game core: state machine, simulation and rendering."""

from __future__ import annotations

import math
import random

import pygame
from pygame.math import Vector2

from . import pixel, ui
from .config import (
    CALL_BONUS, CALL_BONUS_MAX, ENEMIES, FPS, GRID_H, GRID_W, MAX_WAVES, PAL, PREP_TIME,
    SELL_RATIO, SIDEBAR_W, SIDEBAR_X, SPELLS, START_GOLD, START_LIVES, TILE,
    TOWERS, TOWER_ORDER, W, H, MAP_W, MAP_H,
)
from .entities import (
    Effect, Enemy, Flash, FloatText, Lightning, Meteor, Particle, Projectile,
    Ring, Tower,
)
from .font import font
from .mapdata import (
    BUILDABLE, EXIT_POS, PATH_CELLS, POND, PROP_BUSHES, PROP_FLOWERS,
    PROP_MUSHROOMS, PROP_ROCKS, PROP_TREES, RIPPLES, SPAWN_POS, TORCH_CELLS,
    WAYPOINTS, cell_center,
)
from .waves import build_spawn_queue, preview, wave_bonus, WAVES

P = PAL

TOWER_GLOW = {
    "arcane": P["arcane0"],
    "frost": P["frost0"],
    "flame": P["flame0"],
    "storm": P["storm0"],
    "rune": P["rune0"],
}

SHOP_Y = 84
SHOP_H = 40
SHOP_GAP = 2
SPELL_Y = 296
WAVE_RECT = pygame.Rect(484, 332, 152, 24)
SPEED_RECT = pygame.Rect(600, 50, 34, 14)
PAUSE_RECT = pygame.Rect(598, 7, 16, 14)
MUTE_RECT = pygame.Rect(618, 7, 16, 14)

DEMO_TOWERS = [
    ("arcane", 3, (6, 2)), ("frost", 3, (5, 4)), ("flame", 2, (10, 4)),
    ("storm", 3, (11, 6)), ("rune", 2, (7, 8)),
]


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


class Game:
    def __init__(self, canvas: pygame.Surface, art, audio, save: dict | None = None,
                 save_hook=None) -> None:
        self.canvas = canvas
        self.art = art
        self.audio = audio
        self.save = save or {}
        self.save_hook = save_hook or (lambda data: None)
        self.best_score = int(self.save.get("best_score", 0))
        self.state = "title"
        self.time = 0.0
        self.menu_time = 0.0
        self.mouse = (W // 2, H // 2)
        self.menu_sel = 0
        self.show_help = False
        self.hover_sound_at = None
        self.rects: dict = {}
        for i, kind in enumerate(TOWER_ORDER):
            self.rects[kind] = pygame.Rect(SIDEBAR_X + 4, SHOP_Y + i * (SHOP_H + SHOP_GAP), 152, SHOP_H)
        self.spell_rects = {
            key: pygame.Rect(SIDEBAR_X + 6 + i * 36, SPELL_Y, 32, 32)
            for i, key in enumerate(SPELLS)
        }
        self.menu_buttons = {
            "play": pygame.Rect(230, 172, 180, 26),
            "help": pygame.Rect(230, 204, 180, 26),
            "quit": pygame.Rect(230, 236, 180, 26),
        }
        self.help_back = pygame.Rect(250, 310, 140, 22)
        self.end_replay = pygame.Rect(168, 244, 144, 24)
        self.end_menu = pygame.Rect(328, 244, 144, 24)
        self.pause_buttons = {
            "resume": pygame.Rect(210, 146, 220, 22),
            "restart": pygame.Rect(210, 174, 220, 22),
            "menu": pygame.Rect(210, 202, 220, 22),
        }
        self.sidebar_bg = self._build_sidebar_bg()
        self.vignette = self._build_vignette()
        self.lightmap = pixel.new(MAP_W, MAP_H)
        self._shadow_cache: dict[tuple[int, int], pygame.Surface] = {}
        self.fireflies = [
            {
                "pos": Vector2(random.uniform(10, MAP_W - 10), random.uniform(10, MAP_H - 10)),
                "vel": Vector2(random.uniform(-6, 6), random.uniform(-4, 4)),
                "phase": random.uniform(0, math.tau),
                "r": random.choice((18, 22, 26)),
            }
            for _ in range(18)
        ]
        self.reset_run()

    # ------------------------------------------------------------------
    # Setup helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _build_sidebar_bg() -> pygame.Surface:
        s = pixel.vgrad(SIDEBAR_W, H, (26, 22, 40), (15, 13, 24))
        pixel.rect(s, (10, 8, 16), 0, 0, 2, H)
        pixel.rect(s, (54, 44, 78), 2, 0, 1, H)
        # decorative runes down the left edge
        for i, y in enumerate(range(12, H, 46)):
            cx = 3
            pixel.px(s, (58, 50, 84), cx, y)
            if i % 2 == 0:
                pixel.px(s, (58, 50, 84), cx + 1, y + 3)
                pixel.px(s, (58, 50, 84), cx - 1, y + 3)
        return s

    @staticmethod
    def _build_vignette() -> pygame.Surface:
        s = pixel.new(MAP_W, MAP_H)
        cx, cy = MAP_W // 2, MAP_H // 2
        for i in range(26):
            a = int(38 * (i / 26) ** 1.6)
            pygame.draw.rect(s, (8, 6, 14, a), (i, i, MAP_W - i * 2, MAP_H - i * 2), 1)
        return s

    def _shadow(self, w: int, h: int, rx: int, ry: int) -> pygame.Surface:
        key = (w, h, rx, ry)
        shadow = self._shadow_cache.get(key)
        if shadow is None:
            shadow = pixel.new(w, h)
            pixel.ellipse(shadow, (0, 0, 0, 80), w // 2, h // 2, rx, ry)
            self._shadow_cache[key] = shadow
        return shadow

    def reset_run(self) -> None:
        self.gold = START_GOLD
        self.lives = START_LIVES
        self.wave = 0
        self.wave_active = False
        self.queue: list[tuple[float, str]] = []
        self.wave_time = 0.0
        self.prep_timer = PREP_TIME
        self.enemies: list[Enemy] = []
        self.towers: list[Tower] = []
        self.tower_grid: dict[tuple[int, int], Tower] = {}
        self.projectiles: list[Projectile] = []
        self.effects: list[Effect] = []
        self.particles: list[Particle] = []
        self.selected: Tower | None = None
        self.build_kind: str | None = None
        self.spell_mode: str | None = None
        self.spell_cd = {k: 0.0 for k in SPELLS}
        self.speed = 1.0
        self.paused = False
        self.kills = 0
        self.gold_earned = 0
        self.leaks = 0
        self.score = 0
        self.shake = 0.0
        self.flash_t = 0.0
        self.flash_color = (255, 80, 80)
        self.banner: str | None = None
        self.banner_t = 0.0
        self.banner_color = P["text"]
        self.hover_cell: tuple[int, int] | None = None
        self.key_cell: tuple[int, int] | None = (7, 6)
        self.key_mode = False
        self.key_tick = 0.0
        self.tooltip: tuple[str, list[str]] | None = None
        self.mouse_in_map = False
        self.audio.set_battle(False)

    # ------------------------------------------------------------------
    # Input
    # ------------------------------------------------------------------
    def set_mouse(self, pos) -> None:
        self.mouse = (int(pos[0]), int(pos[1]))
        self.mouse_in_map = 0 <= pos[0] < MAP_W and 0 <= pos[1] < MAP_H
        cell = self.cell_at(pos)
        self.hover_cell = cell

    def cell_at(self, pos) -> tuple[int, int] | None:
        x, y = pos
        if 0 <= x < MAP_W and 0 <= y < MAP_H:
            return (int(x) // TILE, int(y) // TILE)
        return None

    def on_click(self, pos, button: int) -> None:
        self.set_mouse(pos)
        if button == 3:
            self._cancel()
            return
        if button != 1:
            return

        if self.state == "title":
            for name, rect in self.menu_buttons.items():
                if rect.collidepoint(pos):
                    self._menu_action(name)
                    return
            return
        if self.state == "howto":
            if self.help_back.collidepoint(pos):
                self.audio.play("click", 0.6)
                self.state = "title"
            return
        if self.state == "paused":
            for name, rect in self.pause_buttons.items():
                if rect.collidepoint(pos):
                    self._pause_action(name)
                    return
            return
        if self.state in ("victory", "defeat"):
            if self.end_replay.collidepoint(pos):
                self.audio.play("click", 0.7)
                self.reset_run()
                self.state = "playing"
            elif self.end_menu.collidepoint(pos):
                self.audio.play("click", 0.7)
                self.state = "title"
            return

        # playing
        if self._click_sidebar(pos):
            return
        if self.selected is not None:
            panel, up_rect, sell_rect = self._panel_rects()
            if up_rect.collidepoint(pos):
                self._upgrade_selected()
                return
            if sell_rect.collidepoint(pos):
                self._sell_selected()
                return

        if self.spell_mode:
            if self.mouse_in_map:
                self._cast_spell(self.spell_mode, Vector2(pos))
            else:
                self.audio.play("error", 0.5)
            self.spell_mode = None
            return

        cell = self.cell_at(pos)
        if cell is None:
            self.selected = None
            return
        tower = self.tower_grid.get(cell)
        if tower is not None:
            self.selected = tower
            self.build_kind = None
            self.audio.play("click", 0.4)
            return
        if self.build_kind:
            if self._can_build(cell):
                self._place_tower(self.build_kind, cell)
            else:
                self.audio.play("error", 0.5)
            return
        self.selected = None

    def on_key(self, key: int) -> None:
        if key == pygame.K_m:
            muted = self.audio.toggle_mute()
            if not muted:
                self.audio.play("click", 0.4)
            return
        if self.state == "title":
            if key in (pygame.K_UP, pygame.K_w):
                self.menu_sel = (self.menu_sel - 1) % 3
                self.audio.play("hover", 0.5)
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.menu_sel = (self.menu_sel + 1) % 3
                self.audio.play("hover", 0.5)
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self._menu_action(["play", "help", "quit"][self.menu_sel])
            return
        if self.state == "howto":
            if key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_BACKSPACE):
                self.state = "title"
            return
        if self.state in ("victory", "defeat"):
            if key in (pygame.K_RETURN, pygame.K_SPACE):
                self.reset_run()
                self.state = "playing"
            elif key == pygame.K_ESCAPE:
                self.state = "title"
            return
        if self.state == "paused":
            if key in (pygame.K_ESCAPE, pygame.K_p, pygame.K_RETURN):
                self.paused = False
                self.state = "playing"
            return

        # playing
        if key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN):
            dx = -1 if key == pygame.K_LEFT else (1 if key == pygame.K_RIGHT else 0)
            dy = -1 if key == pygame.K_UP else (1 if key == pygame.K_DOWN else 0)
            if self.key_cell is None:
                self.key_cell = (GRID_W // 2, GRID_H // 2)
            kx, ky = self.key_cell
            self.key_cell = (_clamp(kx + dx, 0, GRID_W - 1), _clamp(ky + dy, 0, GRID_H - 1))
            self.key_mode = True
            if self.time - self.key_tick > 0.05:
                self.key_tick = self.time
                self.audio.play("hover", 0.25)
            return
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self._key_confirm()
            return
        if key in (pygame.K_ESCAPE, pygame.K_p):
            if self.build_kind or self.spell_mode or self.selected:
                self._cancel()
            else:
                self.state = "paused"
                self.audio.play("click", 0.5)
            return
        if key == pygame.K_SPACE:
            self._call_wave()
            return
        if key == pygame.K_TAB:
            self.speed = 2.0 if self.speed == 1.0 else 1.0
            self.audio.play("click", 0.4)
            return
        if key in (pygame.K_q, pygame.K_w, pygame.K_e, pygame.K_r, pygame.K_t):
            spell = {pygame.K_q: "meteor", pygame.K_w: "nova", pygame.K_e: "bless", pygame.K_r: "chain", pygame.K_t: "time"}[key]
            self._activate_spell(spell)
            return
        if key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5):
            idx = key - pygame.K_1
            self._select_build(TOWER_ORDER[idx])
            return
        if key in (pygame.K_u,) and self.selected:
            self._upgrade_selected()
            return
        if key in (pygame.K_DELETE, pygame.K_x) and self.selected:
            self._sell_selected()
            return

    def _key_confirm(self) -> None:
        """Enter on the keyboard cursor: aim, select, build or refund an error."""
        if self.key_cell is None:
            self.key_cell = (GRID_W // 2, GRID_H // 2)
        self.key_mode = True
        cell = self.key_cell
        cx, cy = cell_center(cell)
        if self.spell_mode:
            self._cast_spell(self.spell_mode, Vector2(cx, cy))
            self.spell_mode = None
            return
        tower = self.tower_grid.get(cell)
        if tower is not None:
            self.selected = tower
            self.build_kind = None
            self.audio.play("click", 0.4)
            return
        if self.build_kind:
            if self._can_build(cell):
                self._place_tower(self.build_kind, cell)
            else:
                self.audio.play("error", 0.5)
            return
        self.selected = None

    def _cancel(self) -> None:
        if self.spell_mode:
            self.spell_mode = None
            self.audio.play("click", 0.3)
            return
        if self.build_kind:
            self.build_kind = None
            self.audio.play("click", 0.3)
            return
        self.selected = None

    def _menu_action(self, name: str) -> None:
        self.audio.play("click", 0.7)
        if name == "play":
            self.reset_run()
            self.state = "playing"
            self.audio.set_battle(False)
        elif name == "help":
            self.state = "howto"
        elif name == "quit":
            pygame.event.post(pygame.event.Event(pygame.QUIT))

    def _pause_action(self, name: str) -> None:
        self.audio.play("click", 0.6)
        if name == "resume":
            self.paused = False
            self.state = "playing"
        elif name == "restart":
            self.reset_run()
            self.state = "playing"
        elif name == "menu":
            self.state = "title"

    # ------------------------------------------------------------------
    # Economy / towers
    # ------------------------------------------------------------------
    def _can_build(self, cell) -> bool:
        return cell in BUILDABLE and cell not in self.tower_grid

    def _select_build(self, kind: str) -> None:
        if self.gold < TOWERS[kind]["cost"]:
            self.audio.play("error", 0.5)
            return
        self.build_kind = kind
        self.selected = None
        self.spell_mode = None
        self.audio.play("click", 0.5)

    def _place_tower(self, kind: str, cell) -> None:
        cost = TOWERS[kind]["cost"]
        if self.gold < cost or not self._can_build(cell):
            self.audio.play("error", 0.5)
            return
        self.gold -= cost
        tower = Tower(kind, cell)
        self.towers.append(tower)
        self.tower_grid[cell] = tower
        self.selected = tower
        self.build_kind = None
        self.audio.play("build", 0.7)
        cx, cy = cell_center(cell)
        self.burst((cx, cy), TOWER_GLOW[kind], 14, 55, 0.6, 2)
        self.effects.append(Ring((cx, cy), 6, 26, TOWER_GLOW[kind], 0.4))

    def _upgrade_selected(self) -> None:
        t = self.selected
        if t is None:
            return
        cost = t.upgrade_cost()
        if cost is None:
            self.audio.play("error", 0.5)
            return
        if self.gold < cost:
            self.audio.play("error", 0.5)
            return
        self.gold -= cost
        t.spent += cost
        t.level += 1
        self.audio.play("upgrade", 0.8)
        cx, cy = cell_center(t.cell)
        self.burst((cx, cy - 10), TOWER_GLOW[t.kind], 20, 70, 0.7, 2)
        self.effects.append(Ring((cx, cy), 4, 34, TOWER_GLOW[t.kind], 0.5))
        self.effects.append(FloatText((cx, cy - 28), f"NIVEL {t.level}", P["gold1"], 1.1))

    def _sell_selected(self) -> None:
        t = self.selected
        if t is None:
            return
        refund = int(t.spent * SELL_RATIO)
        self.gold += refund
        self.towers.remove(t)
        self.tower_grid.pop(t.cell, None)
        self.selected = None
        self.audio.play("sell", 0.7)
        cx, cy = cell_center(t.cell)
        self.effects.append(FloatText((cx, cy - 10), f"+{refund}", P["gold1"], 1.0))
        self.burst((cx, cy), P["stone1"], 10, 45, 0.5, 2)

    def _click_sidebar(self, pos) -> bool:
        for kind, rect in self.rects.items():
            if rect.collidepoint(pos):
                self._select_build(kind)
                return True
        for key, rect in self.spell_rects.items():
            if rect.collidepoint(pos):
                self._activate_spell(key)
                return True
        if WAVE_RECT.collidepoint(pos):
            self._call_wave()
            return True
        if SPEED_RECT.collidepoint(pos):
            self.speed = 2.0 if self.speed == 1.0 else 1.0
            self.audio.play("click", 0.4)
            return True
        if PAUSE_RECT.collidepoint(pos):
            self.state = "paused"
            self.audio.play("click", 0.5)
            return True
        if MUTE_RECT.collidepoint(pos):
            self.audio.toggle_mute()
            return True
        return False

    # ------------------------------------------------------------------
    # Spells
    # ------------------------------------------------------------------
    def _activate_spell(self, key: str) -> None:
        if self.spell_cd[key] > 0:
            self.audio.play("error", 0.5)
            return
        if key == "meteor":
            self.spell_mode = "meteor"
            self.build_kind = None
            self.selected = None
            self.audio.play("click", 0.5)
        elif key == "chain":
            self.spell_mode = "chain"
            self.build_kind = None
            self.selected = None
            self.audio.play("click", 0.5)
        else:
            self._cast_spell(key, Vector2(MAP_W // 2, MAP_H // 2))

    def _cast_spell(self, key: str, pos: Vector2) -> None:
        if self.spell_cd[key] > 0:
            self.audio.play("error", 0.5)
            return
        if key == "meteor":
            self.spell_cd[key] = SPELLS[key]["cd"]
            self.effects.append(Meteor(pos, 120.0, 46.0))
            self.audio.play("click", 0.5)
        elif key == "nova":
            self.spell_cd[key] = SPELLS[key]["cd"]
            for e in self.enemies:
                if not e.dead:
                    e.apply_slow(0.25, 4.0)
                    e.take_damage(16.0, self, ignore_armor=True)
            self.flash((150, 220, 255), 0.35)
            self.audio.play("nova", 0.8)
            self.shake = 3.0
            self.effects.append(Ring((MAP_W // 2, MAP_H // 2), 20, 340, P["frost1"], 0.6, 2))
        elif key == "bless":
            self.spell_cd[key] = SPELLS[key]["cd"]
            self.lives += 3
            self.flash((140, 255, 170), 0.3)
            self.audio.play("bless", 0.8)
            self.effects.append(FloatText((MAP_W // 2, MAP_H // 2), "+3 VIDAS", P["rune1"], 1.6, -14))
            for t in self.towers:
                cx, cy = cell_center(t.cell)
                self.burst((cx, cy - 10), P["rune0"], 6, 40, 0.7, 2)
        elif key == "chain":
            self.spell_cd[key] = SPELLS[key]["cd"]
            targets = sorted([e for e in self.enemies if not e.dead], key=lambda e: (pos - e.pos).length_squared())[:5]
            dmg = 24.0
            for i, target in enumerate(targets):
                target.take_damage(dmg * (0.85 ** i), self, ignore_armor=False)
                self.effects.append(Lightning([Vector2(pos), Vector2(target.pos.x, target.pos.y - 8)], P["storm0"], 0.2))
            self.audio.play("storm", 0.6)
            self.shake = 2.0
            self.flash((226, 208, 255), 0.25)
        elif key == "time":
            self.spell_cd[key] = SPELLS[key]["cd"]
            for e in self.enemies:
                if not e.dead:
                    e.apply_slow(0.15, 10.0)
            self.speed = 0.4
            self.flash((150, 255, 246), 0.4)
            self.effects.append(FloatText((MAP_W // 2, MAP_H // 2), "TEMPO LENTO", P["arcane1"], 2.0, -20))
            self.audio.play("arcane", 0.9)
            self.shake = 4.0
            self.effects.append(Ring((MAP_W // 2, MAP_H // 2), 30, 340, P["arcane0"], 0.7, 2))

    def flash(self, color, seconds: float) -> None:
        self.flash_color = color
        self.flash_t = seconds

    # ------------------------------------------------------------------
    # Waves
    # ------------------------------------------------------------------
    def _call_wave(self) -> None:
        if self.wave_active:
            self.audio.play("error", 0.4)
            return
        bonus = int(min(CALL_BONUS_MAX, CALL_BONUS * max(0.0, self.prep_timer)))
        if bonus > 0:
            self.gold += bonus
            self.gold_earned += bonus
            self.effects.append(FloatText((MAP_W // 2, 120), f"+{bonus} OURO", P["gold1"], 1.4, -16))
        self._start_wave()

    def _start_wave(self) -> None:
        if self.wave >= MAX_WAVES:
            return
        self.wave += 1
        self._adjust_path_for_wave()
        self.queue = build_spawn_queue(self.wave)
        self.wave_time = 0.0
        self.wave_active = True
        self.build_kind = None
        has_boss = any(kind == "boss" for _t, kind in self.queue)
        self.banner = f"ONDA {self.wave}" + ("   CHEFE!" if has_boss else "")
        self.banner_color = P["danger"] if has_boss else P["gold1"]
        self.banner_t = 2.4
        self.audio.play("wave", 0.7)
        self.audio.set_battle(True)
        if has_boss:
            self.audio.play("boss", 0.9)

    def _finish_wave(self) -> None:
        self.wave_active = False
        self.audio.set_battle(False)
        bonus = wave_bonus(self.wave)
        self.gold += bonus
        self.gold_earned += bonus
        self.effects.append(FloatText((MAP_W // 2, 130), f"ONDA LIMPA +{bonus}", P["gold1"], 1.8, -14))
        if self.wave >= MAX_WAVES:
            self._end_run(True)
        else:
            self.prep_timer = 2.0  # Reduzido de PREP_TIME (8s) para 2s - jogo continua avançando
            self.audio.play("upgrade", 0.6)
            # Reajustar caminho a cada onda
            self._adjust_path_for_wave()

    def _end_run(self, victory: bool) -> None:
        self.state = "victory" if victory else "defeat"
        self.score = self.kills * 12 + self.lives * 90 + self.gold // 2 + (4000 if victory else 0)
        if self.score > self.best_score:
            self.best_score = self.score
            self.save["best_score"] = self.best_score
            self.save_hook(self.save)
        self.audio.set_battle(False)
        self.audio.play("victory" if victory else "defeat", 0.9)
        if victory:
            self.flash((255, 230, 160), 0.8)
        else:
            self.flash((255, 70, 70), 0.8)

    # ------------------------------------------------------------------
    # Simulation
    # ------------------------------------------------------------------
    def update(self, dt: float) -> None:
        self.time += dt
        self.menu_time += dt
        self._update_fireflies(dt)
        if self.state != "playing" or self.paused:
            return

        step = dt * self.speed
        for key in self.spell_cd:
            self.spell_cd[key] = max(0.0, self.spell_cd[key] - step)
        self.banner_t = max(0.0, self.banner_t - step)
        self.shake = max(0.0, self.shake - step * 26)
        self.flash_t = max(0.0, self.flash_t - step)

        if not self.wave_active:
            self.prep_timer -= step
            if self.prep_timer <= 0:
                self._start_wave()
        else:
            self.wave_time += step
            while self.queue and self.queue[0][0] <= self.wave_time:
                _t, kind = self.queue.pop(0)
                self.enemies.append(Enemy(kind, self.wave, WAYPOINTS))

        for enemy in self.enemies:
            enemy.update(step, self)
        self.enemies = [e for e in self.enemies if not e.dead]

        for tower in self.towers:
            tower.update(step, self)

        for proj in self.projectiles:
            proj.update(step, self)
        self.projectiles = [p for p in self.projectiles if not p.dead]

        for effect in self.effects:
            effect.update(step, self)
        self.effects = [e for e in self.effects if e.alive]

        for particle in self.particles:
            particle.update(step)
        self.particles = [p for p in self.particles if p.life > 0]

        if self.lives <= 0 and self.state == "playing":
            self._end_run(False)
            return

        if self.wave_active and not self.queue and not self.enemies:
            self._finish_wave()

    def _adjust_path_for_wave(self) -> None:
        """Reajusta o caminho da onda seguinte, variando a geometria da estrada."""
        from .mapdata import PATH_CELLS, WAYPOINTS, cell_center
        # Offset alternado para criar variacao no caminho a cada onda
        offset = (self.wave % 4) * 2
        # Recalcula o ponto de saida com base na onda atual
        if PATH_CELLS:
            last = PATH_CELLS[-1]
            exit_x = min(MAP_W - 10, last[0] * TILE + TILE // 2 + offset)
            exit_y = last[1] * TILE + TILE // 2
            WAYPOINTS[-1] = (MAP_W + 26, exit_y)

    def _update_fireflies(self, dt: float) -> None:
        for f in self.fireflies:
            f["pos"] += f["vel"] * dt
            if f["pos"].x < 6 or f["pos"].x > MAP_W - 6:
                f["vel"].x *= -1
            if f["pos"].y < 6 or f["pos"].y > MAP_H - 6:
                f["vel"].y *= -1
            f["phase"] += dt * 2.0

    # -- combat ---------------------------------------------------------
    def find_target(self, pos: Vector2, rng: float) -> Enemy | None:
        best = None
        best_dist = -1.0
        for enemy in self.enemies:
            if enemy.dead:
                continue
            if (enemy.pos - pos).length_squared() <= (rng + enemy.radius) ** 2:
                if enemy.dist > best_dist:
                    best_dist = enemy.dist
                    best = enemy
        return best

    def buff_for(self, tower: Tower) -> tuple[float, float]:
        dmg = 0.0
        speed = 0.0
        for other in self.towers:
            if other.kind != "rune" or other is tower:
                continue
            if (other.pos - tower.pos).length() <= other.range_px():
                st = other.stats
                dmg += float(st.get("aura_dmg", 0.0))
                speed += float(st.get("aura_speed", 0.0))
        return 1.0 + dmg, 1.0 + speed

    def damage_area(self, center, radius: float, dmg: float, kind: str,
                    slow: float = 0.0, slow_time: float = 0.0,
                    burn: float = 0.0, burn_time: float = 0.0,
                    source: Tower | None = None, ignore_armor: bool = False,
                    primary: Enemy | None = None) -> None:
        hit_primary = False
        for enemy in self.enemies:
            if enemy.dead:
                continue
            if (enemy.pos - center).length_squared() <= (radius + enemy.radius) ** 2:
                if enemy is primary:
                    hit_primary = True
                enemy.take_damage(dmg, self, ignore_armor=ignore_armor)
                if slow > 0:
                    enemy.apply_slow(slow, slow_time)
                if burn > 0:
                    enemy.apply_burn(burn, burn_time)
                if source is not None:
                    source.damage_done += dmg
        # the aimed target always takes the hit, even if it slipped out of the radius
        if primary is not None and not hit_primary and not primary.dead:
            primary.take_damage(dmg, self, ignore_armor=ignore_armor)
            if slow > 0:
                primary.apply_slow(slow, slow_time)
            if burn > 0:
                primary.apply_burn(burn, burn_time)
            if source is not None:
                source.damage_done += dmg

    def chain_lightning(self, tower: Tower, target: Enemy, dmg: float, chains: int,
                        chain_range: float) -> None:
        points = [Vector2(tower.pos.x, tower.pos.y - 28)]
        hit = []
        current = target
        amount = dmg
        for i in range(chains + 1):
            if current is None or current.dead:
                break
            points.append(Vector2(current.pos.x, current.pos.y - 8))
            hit.append(current)
            current.take_damage(amount, self)
            tower.damage_done += amount
            amount *= 0.82
            current = self._nearest_unhit(current.pos, chain_range, hit)
        if len(points) >= 2:
            self.effects.append(Lightning(points, P["storm0"], 0.2))
            self.audio.play("storm", 0.45)
            self.shake = max(self.shake, 0.8)

    def _nearest_unhit(self, pos, rng: float, hit: list[Enemy]) -> Enemy | None:
        best = None
        best_d = rng * rng
        for enemy in self.enemies:
            if enemy.dead or enemy in hit:
                continue
            d = (enemy.pos - pos).length_squared()
            if d <= best_d:
                best_d = d
                best = enemy
        return best

    def on_kill(self, enemy: Enemy) -> None:
        self.kills += 1
        self.gold += enemy.reward
        self.gold_earned += enemy.reward
        self.score += enemy.reward * 3
        if enemy.kind == "boss":
            self.audio.play("explosion", 0.9)
            self.shake = 7.0
            self.effects.append(Ring(enemy.pos, 8, 70, P["storm0"], 0.7, 2))
            self.burst(enemy.pos, P["storm0"], 34, 110, 0.9, 3)
            self.burst(enemy.pos, P["gold1"], 14, 80, 0.8, 2)
            self.effects.append(FloatText((enemy.pos.x, enemy.pos.y - 30), f"+{enemy.reward}", P["gold1"], 1.4, -22))
        else:
            if random.random() < 0.7:
                self.audio.play("death", 0.35)
            self.burst(enemy.pos, P["storm2"], 6, 40, 0.4, 2)
            self.burst(enemy.pos, P["gold1"], 3, 30, 0.5, 1)

    def leak(self, enemy: Enemy) -> None:
        self.lives -= enemy.lives
        self.leaks += 1
        self.shake = 5.0
        self.flash((255, 60, 60), 0.35)
        self.audio.play("leak", 0.8)
        self.effects.append(FloatText((EXIT_POS[0] - 14, EXIT_POS[1] - 10),
                                      f"-{enemy.lives}", P["danger"], 1.2, -20))
        self.burst((MAP_W - 10, enemy.pos.y), P["danger"], 12, 70, 0.5, 2)
        if self.lives <= 0:
            self.lives = 0
            self._end_run(False)

    def hit_sparks(self, pos, kind: str) -> None:
        color = {"slime": (120, 200, 130), "wisp": P["storm0"], "golem": P["stone1"],
                 "wraith": P["storm2"], "boss": P["storm1"],
                 "wraith_fast": P["flame1"], "golem_heavy": P["stone2"],
                 "slime_split": P["rune1"], "wisp_burn": P["flame2"],
                 "wraith_drain": P["storm1"], "golem_crystal": P["arcane1"],
                 "wisp_shock": P["storm1"], "boss_void": P["flame3"]}.get(kind, P["text"])
        if random.random() < 0.6:
            self.burst(pos, color, 2, 35, 0.3, 1)

    def burn_sparks(self, pos) -> None:
        self.particles.append(Particle(
            (pos.x + random.uniform(-6, 6), pos.y - random.uniform(0, 8)),
            (random.uniform(-6, 6), random.uniform(-30, -12)),
            0.45, P["flame0"], 2, additive=True))

    def projectile_trail(self, proj: Projectile) -> None:
        color = {"arcane": P["arcane0"], "flame": P["flame0"]}.get(proj.kind, P["text"])
        self.burst(proj.pos, color, 1, 8, 0.22, 1, additive=True)

    def tower_shot(self, tower: Tower) -> None:
        self.audio.play({"arcane": "arcane", "frost": "frost", "flame": "flame"}.get(tower.kind, "arcane"), 0.2)

    def explode(self, pos, radius: float, kind: str) -> None:
        colors = {"flame": (P["flame0"], P["flame1"], P["flame2"]),
                  "frost": (P["frost0"], P["frost1"], P["frost2"])}
        main, light, dark = colors.get(kind, (P["arcane0"], P["arcane1"], P["arcane2"]))
        self.effects.append(Ring(pos, 3, radius, main, 0.32, 1))
        self.effects.append(Flash(pos, radius * 1.4, main, 0.18))
        self.burst(pos, main, 12, 90, 0.45, 2)
        self.burst(pos, light, 5, 50, 0.35, 1)
        if kind == "flame":
            self.audio.play("explosion", 0.3)
            self.shake = max(self.shake, 1.4)

    def impact(self, pos, kind: str) -> None:
        color = {"arcane": P["arcane1"], "frost": P["frost1"], "flame": P["flame1"]}.get(kind, P["text"])
        self.effects.append(Flash(pos, 10, color, 0.1))
        self.burst(pos, color, 3, 30, 0.25, 1, additive=True)

    def meteor_impact(self, pos, damage: float, radius: float) -> None:
        self.damage_area(pos, radius, damage, "meteor", ignore_armor=False)
        self.effects.append(Ring(pos, 6, radius * 1.8, P["flame0"], 0.55, 2))
        self.effects.append(Flash(pos, radius * 2.2, P["flame0"], 0.3))
        self.burst(pos, P["flame0"], 34, 150, 0.8, 3)
        self.burst(pos, P["flame2"], 18, 100, 0.7, 2)
        self.burst(pos, (90, 80, 90), 12, 70, 1.0, 2, gravity=140)
        self.audio.play("meteor", 0.9)
        self.shake = 8.0

    def burst(self, pos, color, count: int, speed: float, life: float, size: int = 2,
              gravity: float = 0.0, additive: bool = False) -> None:
        for _ in range(count):
            angle = random.uniform(0, math.tau)
            mag = random.uniform(speed * 0.25, speed)
            self.particles.append(Particle(
                pos,
                (math.cos(angle) * mag, math.sin(angle) * mag),
                random.uniform(life * 0.6, life),
                color,
                size,
                gravity=gravity,
                additive=additive,
                drag=1.5,
            ))

    # ------------------------------------------------------------------
    # Drawing: scene
    # ------------------------------------------------------------------
    def draw(self) -> None:
        canvas = self.canvas
        if self.state in ("title", "howto"):
            self._draw_menu(canvas)
        else:
            self._draw_game(canvas)
            if self.state == "paused":
                self._draw_pause(canvas)
            elif self.state in ("victory", "defeat"):
                self._draw_end(canvas)
        self._draw_cursor(canvas)

    def _shake_offset(self) -> tuple[int, int]:
        if self.shake <= 0.2:
            return (0, 0)
        return (int(random.uniform(-self.shake, self.shake)),
                int(random.uniform(-self.shake, self.shake)))

    def _draw_game(self, surf: pygame.Surface) -> None:
        surf.fill((12, 10, 20))
        self.tooltip = None
        ox, oy = self._shake_offset()
        lights: list[tuple[Vector2, int, tuple, float]] = []
        self._draw_ground(surf, ox, oy)
        self._draw_props(surf, ox, oy, lights)
        self._draw_portals(surf, ox, oy, lights)
        self._draw_towers(surf, ox, oy, lights)
        self._draw_enemies(surf, ox, oy, lights)
        self._draw_projectiles(surf, ox, oy, lights)
        self._draw_fireflies(surf, ox, oy, lights)
        self._apply_lighting(surf, ox, oy, lights)
        for effect in self.effects:
            effect.draw(surf)
        self._draw_particles(surf, additive_only=False)
        self._draw_particles(surf, additive_only=True)
        self._draw_indicators(surf, ox, oy)
        self._draw_overlays(surf)
        surf.blit(self.sidebar_bg, (SIDEBAR_X, 0))
        self._draw_sidebar(surf)
        self._draw_banner(surf)
        if self.tooltip:
            ui.tooltip(surf, self.mouse, self.tooltip[0], self.tooltip[1])

    def _draw_ground(self, surf, ox, oy) -> None:
        surf.blit(self.art.ground, (ox, oy))
        t = self.time
        for i, (cx, cy, px, py) in enumerate(RIPPLES):
            x = cx * TILE + px + ox
            y = cy * TILE + py + oy
            wob = math.sin(t * 2.0 + i) * 2
            off = int(wob)
            pixel.rect(surf, (72, 132, 158), x + off, y, 5, 1)
            pixel.px(surf, (120, 190, 205), x + off + 1, y)

    def _draw_props(self, surf, ox, oy, lights) -> None:
        t = self.time
        items: list[tuple[float, int, object]] = []
        for i, cell in enumerate(PROP_TREES):
            items.append((cell[1] * TILE + TILE, 0, i))
        for i, cell in enumerate(PROP_ROCKS):
            items.append((cell[1] * TILE + TILE - 2, 1, i))
        for i, cell in enumerate(PROP_BUSHES):
            items.append((cell[1] * TILE + TILE - 4, 2, i))
        for i, cell in enumerate(PROP_MUSHROOMS):
            items.append((cell[1] * TILE + TILE - 3, 3, i))
        for i, cell in enumerate(PROP_FLOWERS):
            items.append((cell[1] * TILE + TILE - 2, 4, i))
        for i, torch in enumerate(TORCH_CELLS):
            items.append((torch[1] + 4, 5, i))
        items.sort(key=lambda item: item[0])

        for y, kind, idx in items:
            if kind == 0:
                cell = PROP_TREES[idx]
                spr = self.art.trees[idx][int(t * 1.4 + idx) % 2]
                x = cell[0] * TILE + TILE // 2 + ox
                base = cell[1] * TILE + TILE + oy
                surf.blit(self._shadow(24, 8, 10, 3), (x - 12, base - 4))
                surf.blit(spr, (x - spr.get_width() // 2, base - spr.get_height() + 2))
            elif kind == 1:
                cell = PROP_ROCKS[idx]
                spr = self.art.rocks[idx % len(self.art.rocks)]
                x = cell[0] * TILE + TILE // 2 + ox
                base = cell[1] * TILE + TILE + oy
                surf.blit(spr, (x - spr.get_width() // 2, base - spr.get_height()))
            elif kind == 2:
                cell = PROP_BUSHES[idx]
                spr = self.art.bushes[idx % len(self.art.bushes)]
                surf.blit(spr, (cell[0] * TILE + 4 + ox, cell[1] * TILE + TILE - spr.get_height() + oy))
            elif kind == 3:
                cell = PROP_MUSHROOMS[idx]
                spr = self.art.mushrooms[idx % len(self.art.mushrooms)]
                surf.blit(spr, (cell[0] * TILE + 10 + ox, cell[1] * TILE + TILE - 10 + oy))
                if idx % 2 == 0:
                    g = pixel.glow(8, P["arcane0"], 0.4, 2.0)
                    surf.blit(g, (cell[0] * TILE + 15 - 8 + ox, cell[1] * TILE + TILE - 14 + oy),
                              special_flags=pygame.BLEND_RGBA_ADD)
            elif kind == 4:
                cell = PROP_FLOWERS[idx]
                spr = self.art.flowers[idx % len(self.art.flowers)]
                surf.blit(spr, (cell[0] * TILE + 8 + ox, cell[1] * TILE + TILE - 9 + oy))
            else:
                x, y = TORCH_CELLS[idx]
                frame = self.art.torches[int(t * 9 + idx) % 3]
                surf.blit(frame, (x - 6 + ox, y - 20 + oy))
                flick = 0.75 + math.sin(t * 11 + idx * 2.1) * 0.18
                lights.append((Vector2(x, y - 20), 46, P["flame0"], flick))
                if random.random() < 0.08:
                    self.particles.append(Particle(
                        (x + random.uniform(-2, 2), y - 22),
                        (random.uniform(-4, 4), random.uniform(-18, -8)),
                        0.7, P["flame0"], 1, additive=True))

    def _draw_portals(self, surf, ox, oy, lights) -> None:
        t = self.time
        for pos, frames, color in ((SPAWN_POS, self.art.portal_in, P["storm0"]),
                                   (EXIT_POS, self.art.portal_out, P["arcane0"])):
            f = frames[int(t * 7) % len(frames)]
            x = pos[0] + ox
            y = pos[1] + oy
            surf.blit(f, (x - f.get_width() // 2, y - f.get_height() // 2))
            lights.append((Vector2(pos[0], pos[1]), 52, color, 0.7 + math.sin(t * 3) * 0.1))

    def _draw_towers(self, surf, ox, oy, lights) -> None:
        towers = sorted(self.towers, key=lambda tw: tw.cell[1] * TILE + TILE)
        for tower in towers:
            self._draw_tower(surf, tower.kind, tower.level, tower.cell, ox, oy, lights, tower.anim)
        if self.build_kind and self.hover_cell and self._can_build(self.hover_cell):
            cell = self.hover_cell
            spr = self.art.towers[(self.build_kind, 1)].copy()
            spr.set_alpha(150)
            bx = cell[0] * TILE + ox
            by = cell[1] * TILE + TILE + oy - spr.get_height()
            surf.blit(spr, (bx, by))
            cx, cy = cell_center(cell)
            self._range_circle(surf, (cx + ox, cy + oy), TOWERS[self.build_kind]["levels"][0]["range"],
                               TOWER_GLOW[self.build_kind])
        for tower in towers:
            if tower.kind == "rune":
                cx, cy = cell_center(tower.cell)
                r = tower.range_px()
                pulse = 0.25 + 0.1 * math.sin(self.time * 2 + tower.anim)
                ring = pygame.Surface((int(r * 2 + 4), int(r * 2 + 4)), pygame.SRCALPHA)
                pygame.draw.circle(ring, pixel.alpha(P["rune0"], int(40 * pulse * 4)),
                                   (int(r + 2), int(r + 2)), int(r), 1)
                surf.blit(ring, (cx - r - 2 + ox, cy - r - 2 + oy))

    def _draw_tower(self, surf, kind, level, cell, ox, oy, lights, anim=0.0) -> None:
        spr = self.art.towers[(kind, level)]
        x = cell[0] * TILE + ox
        base = cell[1] * TILE + TILE + oy
        surf.blit(spr, (x, base - spr.get_height()))
        glow = TOWER_GLOW[kind]
        pulse = 0.8 + math.sin(self.time * 3 + anim) * 0.2
        lights.append((Vector2(x + TILE // 2, base - 22), 26, glow, 0.32 * pulse))
        if kind == "flame":
            f = self.art.flames[int(self.time * 12 + anim) % 3]
            surf.blit(f, (x + TILE // 2 - 7, base - 38))
            if level >= 3:
                g = pixel.glow(22, P["flame0"], 0.45 * pulse, 2.0)
                surf.blit(g, (x + TILE // 2 - 22, base - 44), special_flags=pygame.BLEND_RGBA_ADD)
        elif kind == "storm" and random.random() < 0.05:
            px_ = x + TILE // 2 + random.uniform(-6, 6)
            py_ = base - 30 + random.uniform(-6, 4)
            g = pixel.glow(10, P["storm0"], 0.7, 2.0)
            surf.blit(g, (px_ - 10, py_ - 10), special_flags=pygame.BLEND_RGBA_ADD)

    def _draw_enemies(self, surf, ox, oy, lights) -> None:
        t = self.time
        for enemy in sorted(self.enemies, key=lambda e: e.pos.y):
            frames = self.art.enemies[enemy.kind]
            spr = frames[enemy.frame_index(frames)]
            bob = 0.0
            if enemy.kind in ("wisp", "wraith", "boss"):
                bob = math.sin(t * 4 + enemy.bob) * 1.5
            # shadow
            sw = max(8, int(enemy.radius * 2.2)) | 1
            surf.blit(self._shadow(sw, 5, sw // 2 - 1, 2),
                      (enemy.pos.x - sw // 2 + ox, enemy.pos.y - 1 + oy))
            x = enemy.pos.x - spr.get_width() / 2 + ox
            y = enemy.pos.y - spr.get_height() + 4 + bob + oy
            if enemy.slow_timer > 0 and not enemy.slow_immune:
                pygame.draw.circle(surf, pixel.alpha(P["frost0"], 40),
                                   (int(enemy.pos.x + ox), int(enemy.pos.y - 8 + oy)),
                                   int(enemy.radius + 3))
            surf.blit(spr, (int(x), int(y)))
            if enemy.kind == "boss":
                lights.append((Vector2(enemy.pos.x, enemy.pos.y - 12), 40, P["storm2"], 0.5))
            elif enemy.kind == "wisp":
                lights.append((Vector2(enemy.pos.x, enemy.pos.y - 10), 20, P["storm0"], 0.3))
            # hp bar
            if enemy.hp < enemy.max_hp:
                w = 26 if enemy.kind == "boss" else 16
                ratio = _clamp(enemy.hp / enemy.max_hp, 0, 1)
                bx = enemy.pos.x - w / 2 + ox
                by = enemy.pos.y - spr.get_height() + (0 if enemy.kind == "boss" else -2) + oy
                pixel.rect(surf, (16, 12, 22), bx - 1, by - 1, w + 2, 4)
                pixel.rect(surf, (36, 30, 44), bx, by, w, 2)
                color = P["ok"] if ratio > 0.5 else (P["gold"] if ratio > 0.25 else P["danger"])
                pixel.rect(surf, color, bx, by, int(w * ratio), 2)

    def _draw_projectiles(self, surf, ox, oy, lights) -> None:
        for proj in self.projectiles:
            spr = self.art.proj[proj.kind]
            surf.blit(spr, (proj.pos.x - spr.get_width() / 2 + ox,
                            proj.pos.y - spr.get_height() / 2 + oy))
            color = {"arcane": P["arcane0"], "frost": P["frost0"], "flame": P["flame0"]}.get(proj.kind, P["text"])
            lights.append((Vector2(proj.pos.x, proj.pos.y), 16, color, 0.4))

    def _draw_particles(self, surf, additive_only: bool) -> None:
        for p in self.particles:
            if p.additive == additive_only:
                p.draw(surf)

    def _draw_fireflies(self, surf, ox, oy, lights) -> None:
        for f in self.fireflies:
            a = 0.5 + 0.5 * math.sin(f["phase"])
            x = f["pos"].x + ox
            y = f["pos"].y + oy + math.sin(f["phase"] * 0.7) * 4
            lights.append((Vector2(f["pos"].x, f["pos"].y + math.sin(f["phase"] * 0.7) * 4), 9,
                           (120, 220, 140), 0.5 * a))
            g = pixel.glow(7, (120, 220, 140), 0.45 * a, 2.0)
            surf.blit(g, (x - 7, y - 7), special_flags=pygame.BLEND_RGBA_ADD)
            pixel.px(surf, pixel.alpha((220, 255, 190), int(160 * a)), x, y)

    def _apply_lighting(self, surf, ox, oy, lights) -> None:
        lm = self.lightmap
        lm.fill((74, 78, 116))
        for pos, radius, color, strength in lights:
            g = pixel.glow(radius, color, _clamp(strength, 0.0, 1.0), 2.2)
            lm.blit(g, (int(pos.x - radius), int(pos.y - radius)),
                    special_flags=pygame.BLEND_RGB_ADD)
        surf.blit(lm, (ox, oy), special_flags=pygame.BLEND_RGBA_MULT)
        # bloom pass
        for pos, radius, color, strength in lights:
            if strength < 0.5:
                continue
            g = pixel.glow(radius, color, strength * 0.28, 2.0)
            surf.blit(g, (int(pos.x - radius + ox), int(pos.y - radius + oy)),
                      special_flags=pygame.BLEND_RGBA_ADD)
        surf.blit(self.vignette, (ox, oy))

    def _range_circle(self, surf, pos, radius: float, color) -> None:
        cx, cy = int(pos[0]), int(pos[1])
        r = int(radius)
        if r < 2:
            return
        ring = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(ring, pixel.alpha(color, 80), (r + 1, r + 1), r, 1)
        for i in range(0, 360, 30):
            a = math.radians(i)
            x1 = r + 1 + math.cos(a) * (r - 2)
            y1 = r + 1 + math.sin(a) * (r - 2)
            x2 = r + 1 + math.cos(a) * r
            y2 = r + 1 + math.sin(a) * r
            pixel.line(ring, pixel.alpha(color, 130), x1, y1, x2, y2)
        surf.blit(ring, (cx - r - 1, cy - r - 1))

    def _draw_indicators(self, surf, ox, oy) -> None:
        if self.spell_mode == "meteor" and (self.mouse_in_map or self.key_mode):
            mx, my = (cell_center(self.key_cell) if self.key_mode and self.key_cell
                      else self.mouse)
            self._range_circle(surf, (mx, my), 46, P["flame0"])
            pygame.draw.circle(surf, pixel.alpha(P["flame2"], 50), (mx, my), 46)
            pygame.draw.circle(surf, pixel.alpha(P["flame1"], 160), (mx, my), 3)
            font.draw(surf, "METEORO", (mx, my + 52), P["flame1"], 1, align="center", valign="middle")
        if self.selected is not None and self.selected in self.towers:
            t = self.selected
            cx, cy = cell_center(t.cell)
            self._range_circle(surf, (cx + ox, cy + oy), t.range_px(), TOWER_GLOW[t.kind])
            # highlight selected tile
            pixel.rect(surf, pixel.alpha(TOWER_GLOW[t.kind], 60),
                       t.cell[0] * TILE + ox, t.cell[1] * TILE + oy, TILE, TILE)
            pygame.draw.rect(surf, pixel.alpha(TOWER_GLOW[t.kind], 180),
                             (t.cell[0] * TILE + ox, t.cell[1] * TILE + oy, TILE, TILE), 1)
            self._draw_tower_panel(surf)
        elif self.build_kind and self.hover_cell and self._can_build(self.hover_cell):
            cell = self.hover_cell
            cx, cy = cell_center(cell)
            pixel.rect(surf, pixel.alpha((255, 255, 255), 26),
                       cell[0] * TILE + ox, cell[1] * TILE + oy, TILE, TILE)
        elif self.hover_cell and self.mouse_in_map:
            cell = self.hover_cell
            if cell not in PATH_CELLS and cell not in POND:
                color = (120, 220, 150) if self._can_build(cell) else (255, 120, 120)
                pygame.draw.rect(surf, pixel.alpha(color, 70),
                                 (cell[0] * TILE + ox, cell[1] * TILE + oy, TILE, TILE), 1)
        if self.key_mode and self.key_cell:
            cell = self.key_cell
            x = cell[0] * TILE + ox
            y = cell[1] * TILE + oy
            color = (255, 236, 150)
            if self.build_kind:
                color = (150, 240, 170) if self._can_build(cell) else (255, 130, 130)
            ln = 6
            for sx, sy, dx, dy in ((1, 1, 1, 1), (TILE - 2, 1, -1, 1),
                                   (1, TILE - 2, 1, -1), (TILE - 2, TILE - 2, -1, -1)):
                pixel.line(surf, color, x + sx, y + sy, x + sx + dx * ln, y + sy)
                pixel.line(surf, color, x + sx, y + sy, x + sx, y + sy + dy * ln)

    def _panel_rects(self):
        t = self.selected
        w, h = 160, 88
        x = int(_clamp(t.pos.x + 16, 4, MAP_W - w - 4))
        y = int(_clamp(t.pos.y - h - 10, 4, MAP_H - h - 4 - 24))
        panel = pygame.Rect(x, y, w, h)
        up = pygame.Rect(x + 6, y + h - 24, 74, 18)
        sell = pygame.Rect(x + w - 80, y + h - 24, 74, 18)
        return panel, up, sell

    def _draw_tower_panel(self, surf) -> None:
        t = self.selected
        panel, up, sell = self._panel_rects()
        surf.blit(pixel.panel(panel.w, panel.h, (24, 20, 36), P["line"], cut=2), panel.topleft)
        st = t.stats
        name = TOWERS[t.kind]["short"]
        font.draw(surf, name, (panel.x + 7, panel.y + 7), P["gold1"], 1)
        font.draw(surf, f"N{t.level}", (panel.right - 7, panel.y + 7), P["text"], 1, align="right")
        for i in range(3):
            color = TOWER_GLOW[t.kind] if i < t.level else (52, 46, 70)
            pixel.rect(surf, color, panel.right - 46 + i * 6, panel.y + 17, 4, 3)
        if t.kind == "rune":
            font.draw(surf, f"AURA +{int(st['aura_dmg'] * 100)}% DANO", (panel.x + 7, panel.y + 28), P["text_soft"], 1)
            font.draw(surf, f"RAIO {int(t.range_px())}", (panel.x + 7, panel.y + 39), P["text_dim"], 1)
        else:
            font.draw(surf, f"DANO {int(st['dmg'])}   ALC {int(st['range'])}",
                      (panel.x + 7, panel.y + 28), P["text_soft"], 1)
            rate = 1.0 / st["cd"] if st["cd"] else 0
            font.draw(surf, f"VEL {rate:.1f}/S", (panel.x + 7, panel.y + 39), P["text_dim"], 1)
        cost = t.upgrade_cost()
        hover_up = up.collidepoint(self.mouse)
        hover_sell = sell.collidepoint(self.mouse)
        if cost is not None:
            label = "MELHORAR" if self.gold >= cost else f"FALTA {cost - self.gold}"
            ui.draw_button(surf, up, label, hover_up, "green" if self.gold >= cost else "ghost",
                           enabled=self.gold >= cost, scale=1)
        else:
            ui.draw_button(surf, up, "MAXIMO", False, "ghost", enabled=False)
        refund = int(t.spent * SELL_RATIO)
        ui.draw_button(surf, sell, f"VENDER +{refund}", hover_sell, "ghost", scale=1)

    def _draw_overlays(self, surf) -> None:
        if self.flash_t > 0:
            a = int(90 * min(1.0, self.flash_t * 3))
            overlay = pygame.Surface((MAP_W, MAP_H), pygame.SRCALPHA)
            overlay.fill(pixel.alpha(self.flash_color, a))
            surf.blit(overlay, (0, 0))

    def _draw_banner(self, surf) -> None:
        if self.banner_t <= 0 or not self.banner:
            return
        t = min(1.0, self.banner_t / 0.4)
        alpha = int(255 * t)
        y = 24
        text = font.surface(self.banner, P["gold1"], 2, shadow=(10, 8, 16, 220))
        if alpha < 255:
            text = text.copy()
            text.set_alpha(alpha)
        surf.blit(text, (MAP_W // 2 - text.get_width() // 2, y))
        if self.wave_active:
            remaining = len(self.enemies) + len(self.queue)
            label = f"{remaining} INIMIGOS"
            font.draw(surf, label, (MAP_W // 2, y + 34), P["text_soft"], 1, align="center")

    # ------------------------------------------------------------------
    # Drawing: sidebar
    # ------------------------------------------------------------------
    def _draw_sidebar(self, surf) -> None:
        # header
        font.draw(surf, "MAGUS", (488, 5), P["text"], 2)
        font.draw(surf, "TD", (549, 5), P["gold1"], 2)
        # pause / mute
        hover_pause = PAUSE_RECT.collidepoint(self.mouse)
        surf.blit(pixel.panel(16, 14, (46, 38, 66) if hover_pause else (34, 29, 50),
                              (120, 104, 160) if hover_pause else (66, 56, 96), cut=1),
                  PAUSE_RECT.topleft)
        pixel.rect(surf, P["text"], PAUSE_RECT.x + 4, PAUSE_RECT.y + 4, 2, 7)
        pixel.rect(surf, P["text"], PAUSE_RECT.x + 8, PAUSE_RECT.y + 4, 2, 7)
        hover_mute = MUTE_RECT.collidepoint(self.mouse)
        surf.blit(pixel.panel(16, 14, (46, 38, 66) if hover_mute else (34, 29, 50),
                              (120, 104, 160) if hover_mute else (66, 56, 96), cut=1),
                  MUTE_RECT.topleft)
        if self.audio.muted:
            pixel.rect(surf, P["danger"], MUTE_RECT.x + 4, MUTE_RECT.y + 5, 2, 4)
            pixel.rect(surf, P["danger"], MUTE_RECT.x + 4, MUTE_RECT.y + 5, 6, 2)
            pixel.line(surf, P["danger"], MUTE_RECT.x + 5, MUTE_RECT.y + 2, MUTE_RECT.x + 11, MUTE_RECT.y + 11)
        else:
            pixel.rect(surf, P["text"], MUTE_RECT.x + 4, MUTE_RECT.y + 5, 2, 4)
            pixel.rect(surf, P["text"], MUTE_RECT.x + 6, MUTE_RECT.y + 4, 2, 6)
            pixel.px(surf, P["text_dim"], MUTE_RECT.x + 10, MUTE_RECT.y + 4)
            pixel.px(surf, P["text_dim"], MUTE_RECT.x + 11, MUTE_RECT.y + 7)
            pixel.px(surf, P["text_dim"], MUTE_RECT.x + 10, MUTE_RECT.y + 10)

        # stats panel
        surf.blit(pixel.panel(152, 44, (30, 25, 46), (62, 52, 90), cut=2), (484, 26))
        surf.blit(self.art.coin, (489, 30))
        font.draw(surf, str(self.gold), (504, 36), P["gold1"], 1, valign="middle")
        surf.blit(self.art.heart, (554, 30))
        lives_color = P["heart1"] if self.lives > 5 else P["danger"]
        font.draw(surf, str(self.lives), (569, 36), lives_color, 1, valign="middle")
        if self.lives <= 5:
            pulse = 0.5 + 0.5 * math.sin(self.time * 8)
            pygame.draw.rect(surf, pixel.alpha(P["danger"], int(90 + 150 * pulse)),
                             (550, 27, 30, 18), 1)
        surf.blit(self.art.wave_icon, (489, 47))
        font.draw(surf, f"ONDA {max(1, self.wave)}/{MAX_WAVES}", (504, 53), P["text_soft"], 1, valign="middle")
        speed_hover = SPEED_RECT.collidepoint(self.mouse)
        ui.draw_button(surf, SPEED_RECT, f"{int(self.speed)}X", speed_hover, "ghost", scale=1)

        # shop
        font.draw(surf, "INVOCAR", (486, 70), P["text_dim"], 1)
        pixel.rect(surf, (58, 48, 84), 532, 74, 104, 1)
        for kind in TOWER_ORDER:
            self._draw_shop_card(surf, kind, self.rects[kind])
        # spells
        for key in SPELLS:
            self._draw_spell_button(surf, key, self.spell_rects[key])
        # wave button
        self._draw_wave_button(surf)

    def _draw_shop_card(self, surf, kind: str, rect: pygame.Rect) -> None:
        cfg = TOWERS[kind]
        hover = rect.collidepoint(self.mouse)
        selected = self.build_kind == kind
        affordable = self.gold >= cfg["cost"]
        fill = (34, 29, 50)
        if selected:
            fill = (48, 40, 70)
        elif hover:
            fill = (42, 36, 60)
        border = P["gold"] if selected else ((92, 78, 128) if hover else (56, 48, 80))
        surf.blit(pixel.panel(rect.w, rect.h, fill, border, cut=2), rect.topleft)
        spr = self.art.towers[(kind, 1)]
        thumb = pygame.transform.scale(spr, (20, 29))
        if not affordable:
            thumb = thumb.copy()
            thumb.set_alpha(110)
        surf.blit(thumb, (rect.x + 6, rect.y + 6))
        name_color = P["text"] if affordable else P["text_dim"]
        font.draw(surf, cfg["name"], (rect.x + 32, rect.y + 7), name_color, 1)
        surf.blit(self.art.coin, (rect.x + 32, rect.y + 21))
        cost_color = P["gold1"] if affordable else P["danger"]
        font.draw(surf, str(cfg["cost"]), (rect.x + 45, rect.y + 27), cost_color, 1, valign="middle")
        font.draw(surf, str(TOWER_ORDER.index(kind) + 1), (rect.right - 6, rect.y + 5),
                  P["text_dim"], 1, align="right")
        if selected:
            pixel.rect(surf, P["gold1"], rect.right - 3, rect.y + 4, 1, rect.h - 8)
        if hover:
            st = cfg["levels"][0]
            lines = [cfg["desc"]]
            if kind == "rune":
                lines.append(f"AURA +{int(st['aura_dmg'] * 100)}% DANO")
                lines.append(f"RAIO {int(st['range'])}")
            else:
                lines.append(f"DANO {int(st['dmg'])}   ALC {int(st['range'])}")
                extras = []
                if st.get("splash"):
                    extras.append(f"AREA {int(st['splash'])}")
                if st.get("slow"):
                    extras.append("CONGELA")
                if st.get("burn"):
                    extras.append("QUEIMA")
                if st.get("chain"):
                    extras.append(f"CADEIA {int(st['chain'])}")
                if extras:
                    lines.append("  ".join(extras))
            self.tooltip = (cfg["name"], lines)

    def _draw_spell_button(self, surf, key: str, rect: pygame.Rect) -> None:
        spell = SPELLS[key]
        cd = self.spell_cd[key]
        ready = cd <= 0
        hover = rect.collidepoint(self.mouse)
        active = self.spell_mode == key
        fill = (44, 37, 62) if ready else (28, 24, 40)
        if hover and ready:
            fill = (56, 47, 78)
        border = P["gold"] if active else ((104, 88, 140) if hover else (62, 52, 90))
        surf.blit(pixel.panel(32, 32, fill, border, cut=2), rect.topleft)
        icon = self.art.spell_icons[key]
        if not ready:
            icon = icon.copy()
            icon.set_alpha(90)
        surf.blit(icon, (rect.x + 4, rect.y + 4))
        if cd > 0:
            ratio = min(1.0, cd / spell["cd"])
            pixel.cooldown_wheel(surf, (rect.x + 16, rect.y + 16), 14, ratio, (0, 0, 0, 130))
            font.draw(surf, str(int(math.ceil(cd))), (rect.x + 16, rect.y + 16), P["text"], 1,
                      align="center", valign="middle")
        font.draw(surf, spell["key"], (rect.x + 28, rect.y + 26), P["text_dim"], 1, align="right")
        if hover:
            self.tooltip = (spell["name"], [spell["desc"], f"RECARGA {int(spell['cd'])}S"])

    def _draw_wave_button(self, surf) -> None:
        hover = WAVE_RECT.collidepoint(self.mouse)
        if self.wave_active:
            remaining = len(self.enemies) + len(self.queue)
            label = f"ONDA {self.wave}  {remaining} RESTANTES"
            ui.draw_button(surf, WAVE_RECT, label, False, "ghost", enabled=False)
            if hover:
                self.tooltip = ("ONDA EM ANDAMENTO", ["AGUARDE A HORDA TERMINAR"])
        elif self.wave >= MAX_WAVES:
            ui.draw_button(surf, WAVE_RECT, "ULTIMA ONDA", False, "primary", enabled=False)
        else:
            bonus = int(min(CALL_BONUS_MAX, CALL_BONUS * max(0.0, self.prep_timer)))
            label = f"ONDA {self.wave + 1} EM {int(math.ceil(self.prep_timer))}S"
            if bonus > 0:
                label += f" +{bonus}"
            ui.draw_button(surf, WAVE_RECT, label, hover, "primary")
            if hover:
                lines = [f"ANTECIPAR RENDE +{bonus} OURO", "ESPACO TAMBEM CHAMA"]
                if self.wave + 1 <= MAX_WAVES:
                    comp = "  ".join("{}x {}".format(n, ENEMIES[k]["name"])
                                     for k, n in preview(self.wave + 1))
                    lines.insert(0, comp)
                self.tooltip = ("CHAMAR ONDA", lines)

    # ------------------------------------------------------------------
    # Drawing: menus
    # ------------------------------------------------------------------
    def _draw_menu(self, surf) -> None:
        self._draw_menu_bg(surf)
        if self.state == "howto":
            self._draw_howto(surf)
            return
        t = self.menu_time
        # rotating rune circle behind the title
        cx, cy = 320, 84
        for i in range(24):
            a = i * math.tau / 24 + t * 0.25
            r1 = 62 + math.sin(t * 2 + i) * 2
            r2 = r1 + 6
            color = P["arcane0"] if i % 2 == 0 else P["storm0"]
            pixel.line(surf, pixel.alpha(color, 70),
                       cx + math.cos(a) * r1, cy + math.sin(a) * r1,
                       cx + math.cos(a) * r2, cy + math.sin(a) * r2)
        g = pixel.glow(90, P["storm2"], 0.45, 2.4)
        surf.blit(g, (cx - 90, cy - 90), special_flags=pygame.BLEND_RGBA_ADD)

        title_a = font.surface("MAGUS", P["arcane1"], 4, shadow=(10, 8, 22, 240), outline=(20, 44, 56, 255))
        title_b = font.surface("TD", P["gold1"], 4, shadow=(10, 8, 22, 240), outline=(20, 44, 56, 255))
        total_w = title_a.get_width() + title_b.get_width()
        tx = cx - total_w // 2
        surf.blit(title_a, (tx, 50))
        surf.blit(title_b, (tx + title_a.get_width(), 50))
        font.draw(surf, "DEFENDA A FLORESTA ARCANE", (cx, 120), P["text"], 1,
                  align="center", outline=(10, 9, 16, 255))
        pixel.rect(surf, (86, 72, 124), 250, 140, 140, 1)
        pixel.rect(surf, (46, 38, 70), 250, 141, 140, 1)

        names = ["JOGAR", "COMO JOGAR", "SAIR"]
        keys = ["play", "help", "quit"]
        for i, name in enumerate(keys):
            rect = self.menu_buttons[name]
            hover = rect.collidepoint(self.mouse) or self.menu_sel == i
            ui.draw_button(surf, rect, names[i], hover, "primary" if (hover or i == self.menu_sel) else "ghost", scale=1)
        if self.best_score:
            plate = pygame.Rect(250, 268, 140, 16)
            surf.blit(pixel.panel(plate.w, plate.h, (28, 23, 42), (76, 64, 104), cut=1), plate.topleft)
            font.draw(surf, f"RECORDE {self.best_score}", (320, 281), P["gold1"], 1,
                      align="center", valign="middle")
        else:
            font.draw(surf, "TOWER DEFENSE DE MAGIA", (320, 274), P["text_dim"], 1, align="center")
        font.draw(surf, "FEITO COM PYGAME", (8, H - 12), P["text_dim"], 1,
                  outline=(10, 9, 16, 255))
        font.draw(surf, "V1.0", (W - 8, H - 12), P["text_dim"], 1,
                  align="right", outline=(10, 9, 16, 255))
        font.draw(surf, "M - SOM", (W - 8, H - 24), P["text_dim"], 1,
                  align="right", outline=(10, 9, 16, 255))

    def _draw_menu_bg(self, surf) -> None:
        surf.fill((9, 8, 16))
        ox = (W - MAP_W) // 2      # centre the 480px scene inside the 640px canvas
        surf.blit(self.art.ground, (ox, 0))
        t = self.menu_time
        lights = []
        # a few pretty towers to show the art
        for kind, level, cell in DEMO_TOWERS:
            self._draw_tower(surf, kind, level, cell, ox, 0, lights, anim=cell[0])
        # ghostly wisps drifting down the road
        path_len = len(WAYPOINTS)
        for i in range(4):
            d = (t * (6 + i) + i * 14) % (path_len - 1)
            idx = int(d)
            frac = d - idx
            a = Vector2(WAYPOINTS[idx])
            b = Vector2(WAYPOINTS[min(idx + 1, path_len - 1)])
            pos = a.lerp(b, frac)
            frames = self.art.enemies["wisp"]
            spr = frames[int(t * 5 + i) % 2]
            surf.blit(spr, (pos.x - spr.get_width() / 2 + ox, pos.y - spr.get_height() + 4))
            lights.append((pos + Vector2(0, -8), 22, P["storm0"], 0.35))
        self._draw_props(surf, ox, 0, lights)
        self._draw_portals(surf, ox, 0, lights)
        self._draw_fireflies(surf, ox, 0, lights)
        self._apply_lighting(surf, ox, 0, lights)
        # dark veil so the UI reads well
        veil = pygame.Surface((W, H), pygame.SRCALPHA)
        veil.fill((10, 8, 24, 168))
        surf.blit(veil, (0, 0))
        # drifting embers
        for i in range(16):
            x = (i * 97 + t * 12) % W
            y = (H - (t * 20 + i * 41) % (H + 40))
            a = 60 + int(60 * math.sin(t * 2 + i))
            pixel.px(surf, pixel.alpha(P["arcane0"], a), x, y)

    def _draw_howto(self, surf) -> None:
        panel = pygame.Rect(96, 24, 448, 316)
        surf.blit(pixel.panel(panel.w, panel.h, (23, 19, 36), (86, 72, 120), cut=3), panel.topleft)
        font.draw(surf, "COMO JOGAR", (320, 34), P["gold1"], 3, align="center")
        rows = [
            ("OBJETIVO", f"SEGURE {START_LIVES} VIDAS. NAO DEIXE PASSAR."),
            ("INVOCAR", "ESCOLHA UMA TORRE NA LATERAL, CLIQUE NA GRAMA."),
            ("MELHORAR", "CLIQUE NA TORRE: SUBIR DE NIVEL OU VENDER."),
            ("MAGIAS", "Q METEORO, W NOVA, E BENCAO. CLIQUE PARA MIRAR."),
            ("ONDAS", "ESPACO ANTECIPA A ONDA E RENDE OURO EXTRA."),
            ("ATALHOS", "SETAS E ENTER JOGAM SEM MOUSE. 1-5 TORRES. P PAUSA."),
        ]
        y = 72
        for title, text in rows:
            font.draw(surf, title, (panel.x + 18, y), P["arcane0"], 1)
            font.draw(surf, text, (panel.x + 88, y), P["text_soft"], 1,
                      outline=(12, 10, 20, 255))
            y += 20
        pixel.rect(surf, (60, 50, 88), panel.x + 18, y + 2, panel.w - 36, 1)

        # gallery: the five towers, then the enemies you will meet
        font.draw(surf, "TORRES", (panel.x + 18, y + 12), P["text_dim"], 1)
        gx = panel.x + 70
        for kind in TOWER_ORDER:
            spr = self.art.towers[(kind, 3)]
            surf.blit(spr, (gx, y + 24))
            gx += 38
        font.draw(surf, "HORDA", (panel.x + 18, y + 62), P["text_dim"], 1)
        gx = panel.x + 70
        for kind in ("slime", "wisp", "golem", "wraith", "boss"):
            frames = self.art.enemies[kind]
            spr = frames[int(self.menu_time * 4) % len(frames)]
            surf.blit(spr, (gx, y + 74))
            gx += 42
        g = pixel.glow(40, P["arcane0"], 0.3, 2.0)
        surf.blit(g, (panel.right - 70, panel.y + 10), special_flags=pygame.BLEND_RGBA_ADD)
        ui.draw_button(surf, self.help_back, "VOLTAR", self.help_back.collidepoint(self.mouse), "primary")

    def _draw_pause(self, surf) -> None:
        veil = pygame.Surface((W, H), pygame.SRCALPHA)
        veil.fill((8, 6, 18, 190))
        surf.blit(veil, (0, 0))
        panel = pygame.Rect(180, 92, 280, 168)
        surf.blit(pixel.panel(panel.w, panel.h, (24, 20, 38), (90, 76, 126), cut=3), panel.topleft)
        font.draw(surf, "PAUSA", (320, 106), P["gold1"], 3, align="center")
        names = {"resume": "CONTINUAR", "restart": "REINICIAR", "menu": "MENU PRINCIPAL"}
        for key, rect in self.pause_buttons.items():
            ui.draw_button(surf, rect, names[key], rect.collidepoint(self.mouse),
                           "primary" if key == "resume" else "ghost")

    def _draw_end(self, surf) -> None:
        victory = self.state == "victory"
        veil = pygame.Surface((W, H), pygame.SRCALPHA)
        veil.fill((6, 5, 14, 200))
        surf.blit(veil, (0, 0))
        panel = pygame.Rect(140, 60, 360, 240)
        accent = P["gold"] if victory else P["danger"]
        surf.blit(pixel.panel(panel.w, panel.h, (23, 19, 36), accent, cut=3), panel.topleft)
        title = "VITORIA" if victory else "DERROTA"
        font.draw(surf, title, (320, 78), accent, 3, align="center", outline=(20, 14, 26, 255))
        subtitle = "A FLORESTA ESTA SALVA" if victory else "O PORTAL FOI TOMADO"
        font.draw(surf, subtitle, (320, 116), P["text_soft"], 1, align="center")
        stats = [
            ("ONDAS", f"{min(self.wave, MAX_WAVES)}/{MAX_WAVES}"),
            ("INIMIGOS", str(self.kills)),
            ("OURO", str(self.gold_earned)),
            ("VIDAS", str(self.lives)),
            ("PONTOS", str(self.score)),
        ]
        y = 138
        for label, value in stats:
            font.draw(surf, label, (232, y), P["text_dim"], 1)
            font.draw(surf, value, (408, y), P["text"], 1, align="right")
            # dotted leader between the two columns
            lw = font.measure(label)[0]
            for dx in range(lw + 6, 408 - 232 - 6, 4):
                pixel.px(surf, (58, 50, 78), 232 + dx + (0 if dx % 8 else 1), y + 6)
            y += 18
        if self.score >= self.best_score and self.score > 0:
            plate = pygame.Rect(266, 226, 108, 15)
            surf.blit(pixel.panel(plate.w, plate.h, (46, 37, 24), P["gold"], cut=1), plate.topleft)
            font.draw(surf, "NOVO RECORDE", (320, 238), P["gold1"], 1, align="center", valign="middle")
        ui.draw_button(surf, self.end_replay, "JOGAR DE NOVO", self.end_replay.collidepoint(self.mouse), "primary")
        ui.draw_button(surf, self.end_menu, "MENU", self.end_menu.collidepoint(self.mouse), "ghost")

    def _draw_cursor(self, surf) -> None:
        if self.state in ("title", "howto"):
            spr = self.art.cursor_arrow
            surf.blit(spr, (self.mouse[0] - 2, self.mouse[1] - 2))
        else:
            spr = self.art.cursor_wand
            surf.blit(spr, (self.mouse[0] - 12, self.mouse[1] - 5))
