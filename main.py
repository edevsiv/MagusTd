"""MagusTD launcher: window, scaling, save file and main loop."""

from __future__ import annotations

import json
import os
import pathlib
import sys

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

SELFTEST = "--selftest" in sys.argv
if SELFTEST:
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from magustd import pixel
from magustd.art import Art
from magustd.audio import Audio
from magustd.config import FPS, H, TITLE, VERSION, W
from magustd.font import font
from magustd.game import Game


def app_dir() -> pathlib.Path:
    if getattr(sys, "frozen", False):
        return pathlib.Path(sys.executable).resolve().parent
    return pathlib.Path(__file__).resolve().parent


SETTINGS = app_dir() / "settings.json"


def load_settings() -> dict:
    try:
        with open(SETTINGS, "r", encoding="utf-8") as handle:
            data = json.load(handle)
            return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_settings(data: dict) -> None:
    try:
        with open(SETTINGS, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
    except OSError:
        pass


class App:
    def __init__(self) -> None:
        pygame.mixer.pre_init(44100, -16, 2, 512)
        pygame.init()
        pygame.display.set_caption(f"{TITLE} {VERSION}")
        desk_w, desk_h = pygame.display.get_desktop_sizes()[0]
        factor = max(1, min(3, desk_w // W, (desk_h - 96) // H))
        start = (W * factor, H * factor)
        self.window = pygame.display.set_mode(start, pygame.RESIZABLE)
        self.canvas = pygame.Surface((W, H))
        self.fullscreen = False
        self.windowed_size = (1280, 720)
        self.scale = 2.0
        self.offset = pygame.Vector2(0, 0)

        self._loading("GERANDO A FLORESTA...")
        self.art = Art()
        self._loading("AFINANDO OS INSTRUMENTOS...")
        self.audio = Audio()
        self._set_icon()

        self.save = load_settings()
        self.game = Game(self.canvas, self.art, self.audio, self.save, write_settings)
        self.audio.start_music()
        pygame.mouse.set_visible(False)
        self.clock = pygame.time.Clock()
        self.running = True

    # -- helpers ---------------------------------------------------------
    def _loading(self, text: str) -> None:
        self.window.fill((12, 10, 20))
        font.draw(self.window, "MAGUSTD", (self.window.get_width() // 2, self.window.get_height() // 2 - 40),
                  (150, 255, 246), 4, align="center", outline=(20, 44, 56, 255))
        font.draw(self.window, text, (self.window.get_width() // 2, self.window.get_height() // 2 + 20),
                  (154, 145, 178), 1, align="center")
        pygame.display.flip()
        pygame.event.pump()

    def _set_icon(self) -> None:
        icon = pygame.Surface((32, 32), pygame.SRCALPHA)
        spr = self.art.towers[("arcane", 3)]
        mini = pygame.transform.scale(spr, (22, 32))
        icon.blit(mini, (5, 0))
        pygame.display.set_icon(icon)

    def _toggle_fullscreen(self) -> None:
        if self.fullscreen:
            self.window = pygame.display.set_mode(self.windowed_size, pygame.RESIZABLE)
            self.fullscreen = False
        else:
            self.windowed_size = self.window.get_size()
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            self.fullscreen = True
        pygame.mouse.set_visible(False)

    def _to_canvas(self, pos) -> tuple[int, int]:
        x = (pos[0] - self.offset.x) / max(0.0001, self.scale)
        y = (pos[1] - self.offset.y) / max(0.0001, self.scale)
        return (int(x), int(y))

    def _present(self) -> None:
        win_w, win_h = self.window.get_size()
        scale = min(win_w / W, win_h / H)
        if scale > 1.0:
            # snap to a whole multiple only when it still fits: uneven pixels are
            # worse than a little letterboxing, but a cropped frame is worse still
            rounded = round(scale)
            if rounded >= 2 and abs(scale - rounded) < 0.18 and rounded * W <= win_w and rounded * H <= win_h:
                scale = float(rounded)
        dw, dh = max(1, int(W * scale)), max(1, int(H * scale))
        x = (win_w - dw) // 2
        y = (win_h - dh) // 2
        self.scale = scale
        self.offset.update(x, y)
        self.window.fill((7, 6, 12))
        rect = pygame.Rect(x, y, dw, dh).clip(self.window.get_rect())
        if dw == W and dh == H:
            self.window.blit(self.canvas, (x, y))
        elif rect.w > 0 and rect.h > 0:
            target = self.window.subsurface(rect)
            pygame.transform.scale(self.canvas, (rect.w, rect.h), target)

    # -- loop ------------------------------------------------------------
    def run(self) -> None:
        while self.running:
            dt = min(0.05, self.clock.tick(FPS) / 1000.0)
            self._handle_events()
            mx, my = pygame.mouse.get_pos()
            self.game.set_mouse(self._to_canvas((mx, my)))
            self.game.update(dt)
            self.game.draw()
            self._present()
            pygame.display.flip()
        pygame.mouse.set_visible(True)
        pygame.quit()

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.VIDEORESIZE:
                if not self.fullscreen:
                    w = max(W, event.w)
                    h = max(H, event.h)
                    self.window = pygame.display.set_mode((w, h), pygame.RESIZABLE)
                    pygame.mouse.set_visible(False)
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F11 or (event.key == pygame.K_RETURN and event.mod & pygame.KMOD_ALT):
                    self._toggle_fullscreen()
                    continue
                self.game.on_key(event.key)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button in (1, 3):
                    self.game.on_click(self._to_canvas(event.pos), event.button)
            elif event.type == pygame.WINDOWFOCUSLOST:
                pygame.mouse.set_visible(True)
            elif event.type == pygame.WINDOWFOCUSGAINED:
                if self.running:
                    pygame.mouse.set_visible(False)


def selftest(app: App) -> int:
    """Headless smoke test used by the build and by CI."""
    import time

    from magustd.config import TOWERS
    from magustd.mapdata import BUILDABLE

    game = app.game
    t0 = time.time()
    canvas = app.canvas
    frames = 60 * 45
    game.state = "playing"
    game.reset_run()
    for frame in range(frames):
        if frame % 120 == 0 and not game.wave_active and game.wave < 19:
            game._call_wave()
        if frame % 180 == 0 and game.gold >= TOWERS["arcane"]["cost"]:
            cells = [c for c in BUILDABLE if c not in game.tower_grid]
            if cells:
                game._place_tower("arcane", cells[frame % len(cells)])
        game.update(1 / 60)
        if frame % 15 == 0:
            game.draw()
        if game.state != "playing":
            break
    dt = time.time() - t0
    print(f"selftest: state={game.state} wave={game.wave} lives={game.lives} "
          f"kills={game.kills} towers={len(game.towers)} frames={frame + 1} "
          f"time={dt:.2f}s canvas={canvas.get_width()}x{canvas.get_height()}")
    return 0


def main() -> int:
    if SELFTEST:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        os.environ["SDL_AUDIODRIVER"] = "dummy"
    app = App()
    if SELFTEST:
        return selftest(app)
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
