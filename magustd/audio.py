"""Procedural chiptune audio: every sound is synthesised at startup.

Using the standard library only keeps the portable build small; a tiny
oscillator plus envelopes is enough for a magical 16-bit soundtrack.
"""

from __future__ import annotations

import math
import random
from array import array

import pygame

SR = 44100
TAU = math.tau


class Audio:
    def __init__(self) -> None:
        self.ok = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.music_channel: pygame.mixer.Channel | None = None
        self.drum_channel: pygame.mixer.Channel | None = None
        self.muted = False
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=SR, size=-16, channels=2, buffer=512)
            pygame.mixer.set_num_channels(24)
            self.ok = True
        except Exception:
            self.ok = False
            return
        self._build()

    # -- public ----------------------------------------------------------
    def play(self, name: str, volume: float = 1.0) -> None:
        if not self.ok or self.muted:
            return
        snd = self.sounds.get(name)
        if snd is None:
            return
        ch = pygame.mixer.find_channel(True)
        if ch:
            ch.set_volume(volume)
            ch.play(snd)

    def start_music(self) -> None:
        if not self.ok or self.muted:
            return
        music = self.sounds.get("music")
        if music and self.music_channel is None:
            self.music_channel = music.play(loops=-1)
            if self.music_channel:
                self.music_channel.set_volume(0.5)
        drums = self.sounds.get("drums")
        if drums and self.drum_channel is None:
            self.drum_channel = drums.play(loops=-1)
            if self.drum_channel:
                self.drum_channel.set_volume(0.0)

    def set_battle(self, on: bool) -> None:
        if not self.ok:
            return
        if not self.drum_channel:
            drums = self.sounds.get("drums")
            if drums:
                self.drum_channel = drums.play(loops=-1)
                if self.drum_channel:
                    self.drum_channel.set_volume(0.0)
        if self.drum_channel:
            self.drum_channel.set_volume(0.32 if on else 0.0)

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        if self.ok:
            if self.muted:
                pygame.mixer.pause()
            else:
                pygame.mixer.unpause()
        return self.muted

    # -- synthesis -------------------------------------------------------
    def _build(self) -> None:
        random.seed(7)
        self.sounds["click"] = self._sound(self._seq([(880, 0.04, "square", 0.20)]))
        self.sounds["hover"] = self._sound(self._seq([(1320, 0.025, "sine", 0.10)]))
        self.sounds["build"] = self._sound(self._seq(
            [(392, 0.07, "square", 0.20), (523, 0.07, "square", 0.20), (784, 0.14, "square", 0.18)],
            gap=0.02))
        self.sounds["upgrade"] = self._sound(self._seq(
            [(523, 0.06, "square", 0.18), (659, 0.06, "square", 0.18), (880, 0.06, "square", 0.18),
             (1046, 0.18, "sine", 0.22)], gap=0.012))
        self.sounds["sell"] = self._sound(self._seq(
            [(1174, 0.05, "square", 0.16), (880, 0.10, "square", 0.14)], gap=0.02))
        self.sounds["error"] = self._sound(self._seq([(110, 0.14, "square", 0.22), (92, 0.10, "square", 0.18)], gap=0.02))
        self.sounds["arcane"] = self._sound(self._sweep(1200, 620, 0.10, "sine", 0.18))
        self.sounds["frost"] = self._sound(self._chord([1760, 2349, 2960], 0.22, "sine", 0.09, decay=6.0))
        self.sounds["flame"] = self._sound(self._noise(0.22, 0.16, decay=4.0, tone=180))
        self.sounds["storm"] = self._sound(self._mix(
            self._noise(0.18, 0.14, decay=6.0, tone=1200),
            self._sweep(300, 90, 0.18, "saw", 0.10)))
        self.sounds["hit"] = self._sound(self._noise(0.06, 0.10, decay=12.0, tone=400))
        self.sounds["explosion"] = self._sound(self._mix(
            self._noise(0.42, 0.30, decay=4.0, tone=160),
            self._sweep(120, 45, 0.42, "sine", 0.25)))
        self.sounds["death"] = self._sound(self._sweep(420, 90, 0.16, "saw", 0.14))
        self.sounds["leak"] = self._sound(self._sweep(160, 55, 0.55, "sine", 0.30))
        self.sounds["wave"] = self._sound(self._chord([196, 247, 294], 0.75, "saw", 0.10, attack=0.05, decay=1.2))
        self.sounds["boss"] = self._sound(self._mix(
            self._sweep(70, 40, 1.2, "sine", 0.30),
            self._noise(1.0, 0.10, decay=2.0, tone=90)))
        self.sounds["meteor"] = self._sound(self._mix(
            self._noise(0.7, 0.32, decay=3.0, tone=120),
            self._sweep(200, 40, 0.7, "sine", 0.30)))
        self.sounds["nova"] = self._sound(self._chord([880, 1174, 1568, 2093], 0.6, "sine", 0.10, decay=3.0))
        self.sounds["bless"] = self._sound(self._seq(
            [(523, 0.10, "sine", 0.16), (659, 0.10, "sine", 0.16), (784, 0.10, "sine", 0.16),
             (1046, 0.35, "sine", 0.18)], gap=0.02))
        self.sounds["victory"] = self._sound(self._seq(
            [(523, 0.14, "square", 0.18), (659, 0.14, "square", 0.18), (784, 0.14, "square", 0.18),
             (1046, 0.30, "square", 0.20), (784, 0.14, "square", 0.16), (1046, 0.60, "sine", 0.22)],
            gap=0.03))
        self.sounds["defeat"] = self._sound(self._seq(
            [(392, 0.22, "saw", 0.16), (330, 0.22, "saw", 0.16), (262, 0.22, "saw", 0.16),
             (196, 0.70, "sine", 0.22)], gap=0.05))

        self.sounds["music"] = self._sound(self._music(), volume=0.5)
        self.sounds["drums"] = self._sound(self._drums(), volume=0.5)

    # -- oscillators -----------------------------------------------------
    @staticmethod
    def _osc(freq: float, dur: float, wave: str, vol: float, attack: float = 0.004,
             decay: float = 0.0, duty: float = 0.5) -> list[float]:
        n = int(SR * dur)
        out = [0.0] * n
        phase = 0.0
        step = freq / SR
        for i in range(n):
            t = i / SR
            env = 1.0
            if attack > 0:
                env = min(1.0, t / attack)
            if decay:
                env *= math.exp(-decay * t)
            if wave == "sine":
                s = math.sin(TAU * phase)
            elif wave == "square":
                s = 1.0 if (phase % 1.0) < duty else -1.0
            elif wave == "tri":
                s = 4.0 * abs((phase % 1.0) - 0.5) - 1.0
            elif wave == "saw":
                s = 2.0 * (phase % 1.0) - 1.0
            else:
                s = random.uniform(-1.0, 1.0)
            out[i] = s * vol * env
            phase += step
        return out

    def _seq(self, notes, gap: float = 0.0) -> list[float]:
        total = sum(d for _, d, _, _ in notes) + gap * max(0, len(notes) - 1)
        buf = [0.0] * int(SR * total)
        at = 0.0
        for freq, dur, wave, vol in notes:
            note = self._osc(freq, dur, wave, vol, decay=1.2)
            self._add(buf, note, int(at * SR))
            at += dur + gap
        return buf

    def _sweep(self, f0: float, f1: float, dur: float, wave: str, vol: float) -> list[float]:
        n = int(SR * dur)
        out = [0.0] * n
        phase = 0.0
        for i in range(n):
            t = i / n
            freq = f0 + (f1 - f0) * t
            phase += freq / SR
            env = (1.0 - t) ** 1.5
            if wave == "sine":
                s = math.sin(TAU * phase)
            elif wave == "square":
                s = 1.0 if (phase % 1.0) < 0.5 else -1.0
            elif wave == "saw":
                s = 2.0 * (phase % 1.0) - 1.0
            else:
                s = random.uniform(-1.0, 1.0)
            out[i] = s * vol * env
        return out

    def _noise(self, dur: float, vol: float, decay: float = 5.0, tone: float = 0.0) -> list[float]:
        n = int(SR * dur)
        out = [0.0] * n
        lp = 0.0
        k = min(0.9, tone / 4000.0) if tone else 0.2
        for i in range(n):
            t = i / n
            lp += (random.uniform(-1, 1) - lp) * k
            out[i] = lp * vol * ((1.0 - t) ** 1.4) * math.exp(-decay * t * 0.5)
        return out

    def _chord(self, freqs, dur: float, wave: str, vol: float, attack: float = 0.01, decay: float = 2.0) -> list[float]:
        buf = [0.0] * int(SR * dur)
        for f in freqs:
            self._add(buf, self._osc(f, dur, wave, vol, attack=attack, decay=decay), 0)
        return buf

    @staticmethod
    def _mix(*parts) -> list[float]:
        length = max(len(p) for p in parts)
        out = [0.0] * length
        for p in parts:
            for i, v in enumerate(p):
                out[i] += v
        return out

    @staticmethod
    def _add(buf: list[float], note: list[float], at: int) -> None:
        n = len(buf)
        for i, v in enumerate(note):
            j = at + i
            if 0 <= j < n:
                buf[j] += v

    # -- musical loops ---------------------------------------------------
    def _music(self) -> list[float]:
        bpm = 100.0
        beat = 60.0 / bpm
        bar = beat * 4
        chords = [
            (220.00, 261.63, 329.63),   # Am
            (174.61, 220.00, 261.63),   # F
            (261.63, 329.63, 392.00),   # C
            (196.00, 246.94, 293.66),   # G
        ]
        total = bar * len(chords)
        buf = [0.0] * int(SR * total)
        for b, chord in enumerate(chords):
            at = b * bar
            # pad
            pad = self._chord(chord, bar * 0.98, "tri", 0.055, attack=0.25, decay=0.6)
            self._add(buf, pad, int(at * SR))
            # bass
            root = chord[0] / 2
            self._add(buf, self._osc(root, bar * 0.45, "tri", 0.11, attack=0.02, decay=1.6), int(at * SR))
            self._add(buf, self._osc(root, bar * 0.45, "tri", 0.09, attack=0.02, decay=1.6), int((at + bar * 0.5) * SR))
            # arpeggio, eighth notes
            pattern = [chord[0], chord[1], chord[2], chord[1] * 2, chord[2], chord[1], chord[0] * 2, chord[2]]
            for i, f in enumerate(pattern):
                when = at + i * (beat / 2)
                self._add(buf, self._osc(f, beat * 0.46, "square", 0.038, decay=5.0, duty=0.25), int(when * SR))
            # bell on the 3rd beat
            self._add(buf, self._osc(chord[2] * 2, 0.5, "sine", 0.045, decay=5.0), int((at + beat * 2) * SR))
        return buf

    def _drums(self) -> list[float]:
        bpm = 100.0
        beat = 60.0 / bpm
        bar = beat * 4
        total = bar * 4
        buf = [0.0] * int(SR * total)
        for b in range(4):
            at = b * bar
            for k in (0, 2):
                kick = self._sweep(110, 42, 0.16, "sine", 0.22)
                self._add(buf, kick, int((at + k * beat) * SR))
            for k in (1, 3):
                snare = self._noise(0.12, 0.07, decay=8.0, tone=1400)
                self._add(buf, snare, int((at + k * beat) * SR))
            for i in range(8):
                hat = self._noise(0.03, 0.030, decay=14.0, tone=3500)
                self._add(buf, hat, int((at + i * beat / 2) * SR))
        return buf

    # -- conversion ------------------------------------------------------
    def _sound(self, buf: list[float], volume: float = 1.0) -> pygame.mixer.Sound:
        peak = max(1e-6, max(abs(v) for v in buf))
        scale = min(1.0, 0.92 / peak) * volume
        data = array("h")
        for v in buf:
            s = int(max(-1.0, min(1.0, v * scale)) * 32000)
            data.append(s)
            data.append(s)
        return pygame.mixer.Sound(buffer=data.tobytes())
