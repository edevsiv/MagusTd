"""Global configuration and palette for MagusTD.

The whole game renders into a small 640x360 surface and is then scaled up
with nearest-neighbour filtering, which is what gives it the crisp pixel-art
look at any window size.
"""

from __future__ import annotations

TITLE = "MagusTD"
VERSION = "1.0.0"

# --- Internal resolution -------------------------------------------------
W, H = 640, 360
FPS = 60

TILE = 30
GRID_W, GRID_H = 16, 12
MAP_W, MAP_H = GRID_W * TILE, GRID_H * TILE   # 480 x 360
SIDEBAR_X = MAP_W
SIDEBAR_W = W - MAP_W                          # 160

# --- Palette -------------------------------------------------------------
PAL = {
    # night / ambient
    "night": (58, 62, 96),
    # grass
    "grass0": (37, 62, 51),
    "grass1": (44, 74, 58),
    "grass2": (52, 86, 66),
    "grass3": (30, 50, 43),
    "grass4": (74, 112, 82),
    # dirt path
    "dirt0": (92, 76, 60),
    "dirt1": (110, 92, 72),
    "dirt2": (74, 60, 50),
    "dirt3": (130, 110, 86),
    # stone
    "stone0": (96, 100, 118),
    "stone1": (126, 131, 150),
    "stone2": (70, 74, 92),
    # water
    "water0": (34, 68, 96),
    "water1": (46, 92, 124),
    "water2": (75, 138, 160),
    # magic
    "arcane0": (86, 226, 214),
    "arcane1": (150, 255, 246),
    "arcane2": (44, 150, 156),
    "frost0": (126, 196, 255),
    "frost1": (198, 240, 255),
    "frost2": (70, 130, 200),
    "flame0": (255, 172, 74),
    "flame1": (255, 226, 140),
    "flame2": (222, 88, 42),
    "flame3": (140, 46, 34),
    "storm0": (176, 140, 255),
    "storm1": (226, 208, 255),
    "storm2": (104, 74, 196),
    "rune0": (148, 255, 118),
    "rune1": (212, 255, 172),
    # ui
    "ink": (14, 12, 22),
    "ink2": (22, 19, 34),
    "panel": (27, 23, 42),
    "panel2": (35, 30, 54),
    "panel3": (46, 39, 70),
    "line": (66, 56, 96),
    "text": (232, 227, 245),
    "text_dim": (154, 145, 178),
    "text_soft": (196, 188, 216),
    "gold": (242, 193, 78),
    "gold1": (255, 232, 160),
    "gold2": (176, 128, 42),
    "heart": (232, 92, 110),
    "heart1": (255, 158, 168),
    "danger": (226, 78, 88),
    "ok": (126, 214, 138),
    "shadow": (10, 9, 16),
}

# --- Sidebar geometry ----------------------------------------------------
SHOP_CARD_H = 40
SHOP_CARD_GAP = 3
SHOP_X = SIDEBAR_X + 6
SHOP_W = SIDEBAR_W - 12

# --- Gameplay ------------------------------------------------------------
START_GOLD = 240
START_LIVES = 20
MAX_WAVES = 20
SELL_RATIO = 0.6
PREP_TIME = 8.0
AUTO_WAVE_DELAY = 10.0
CALL_BONUS = 4          # gold per second of prep time left (capped)
CALL_BONUS_MAX = 28

# --- Tower catalogue -----------------------------------------------------
# Each level gives (damage, range, cooldown, extra)
TOWERS = {
    "arcane": {
        "name": "CRISTAL ARCANO",
        "short": "ARCANO",
        "cost": 60,
        "color": "arcane",
        "desc": "DANO RAPIDO EM ALVO UNICO",
        "levels": [
            {"dmg": 9.0,  "range": 102, "cd": 0.52, "proj": 300, "splash": 0},
            {"dmg": 15.0, "range": 112, "cd": 0.45, "proj": 330, "splash": 0},
            {"dmg": 23.0, "range": 124, "cd": 0.38, "proj": 360, "splash": 0},
            {"dmg": 35.0, "range": 136, "cd": 0.32, "proj": 390, "splash": 0},
            {"dmg": 52.0, "range": 148, "cd": 0.26, "proj": 420, "splash": 0},
        ],
        "upgrade": [70, 120, 180, 250],
    },
    "frost": {
        "name": "NEXO DE GELO",
        "short": "GELO",
        "cost": 80,
        "color": "frost",
        "desc": "CONGELA E DESACELERA A HORDA",
        "levels": [
            {"dmg": 4.0,  "range": 94,  "cd": 1.05, "proj": 260, "splash": 20, "slow": 0.55, "slow_time": 2.2},
            {"dmg": 6.5,  "range": 105, "cd": 0.95, "proj": 280, "splash": 24, "slow": 0.48, "slow_time": 2.6},
            {"dmg": 10.0, "range": 118, "cd": 0.85, "proj": 300, "splash": 28, "slow": 0.40, "slow_time": 3.0},
            {"dmg": 15.0, "range": 130, "cd": 0.75, "proj": 320, "splash": 32, "slow": 0.35, "slow_time": 3.4},
            {"dmg": 22.0, "range": 142, "cd": 0.65, "proj": 340, "splash": 36, "slow": 0.30, "slow_time": 3.8},
        ],
        "upgrade": [90, 150, 220, 300],
    },
    "flame": {
        "name": "ALTAR DE CHAMAS",
        "short": "CHAMAS",
        "cost": 110,
        "color": "flame",
        "desc": "EXPLOSAO EM AREA E QUEIMADURA",
        "levels": [
            {"dmg": 18.0, "range": 88,  "cd": 1.65, "proj": 210, "splash": 26, "burn": 3.5, "burn_time": 3.0},
            {"dmg": 28.0, "range": 98,  "cd": 1.50, "proj": 230, "splash": 31, "burn": 5.0, "burn_time": 3.5},
            {"dmg": 42.0, "range": 108, "cd": 1.35, "proj": 250, "splash": 36, "burn": 7.0, "burn_time": 4.0},
            {"dmg": 63.0, "range": 118, "cd": 1.20, "proj": 270, "splash": 41, "burn": 9.5, "burn_time": 4.5},
            {"dmg": 94.0, "range": 128, "cd": 1.05, "proj": 290, "splash": 46, "burn": 12.5, "burn_time": 5.0},
        ],
        "upgrade": [120, 190, 260, 340],
    },
    "storm": {
        "name": "TORRE DE TEMPESTADE",
        "short": "TEMPESTADE",
        "cost": 140,
        "color": "storm",
        "desc": "RAIO EM CADEIA ATE 3 INIMIGOS",
        "levels": [
            {"dmg": 11.0, "range": 106, "cd": 1.5,  "chain": 2, "chain_range": 74},
            {"dmg": 17.0, "range": 118, "cd": 1.35, "chain": 3, "chain_range": 80},
            {"dmg": 26.0, "range": 130, "cd": 1.2,  "chain": 4, "chain_range": 88},
            {"dmg": 39.0, "range": 142, "cd": 1.05, "chain": 5, "chain_range": 96},
            {"dmg": 58.0, "range": 154, "cd": 0.90, "chain": 6, "chain_range": 104},
        ],
        "upgrade": [140, 210, 280, 360],
    },
    "rune": {
        "name": "OBELISCO RUNICO",
        "short": "RUNICO",
        "cost": 120,
        "color": "rune",
        "desc": "FORTALECE TORRES AO REDOR",
        "levels": [
            {"dmg": 0, "range": 82,  "cd": 0, "aura_dmg": 0.12, "aura_speed": 0.08},
            {"dmg": 0, "range": 96,  "cd": 0, "aura_dmg": 0.18, "aura_speed": 0.12},
            {"dmg": 0, "range": 110, "cd": 0, "aura_dmg": 0.25, "aura_speed": 0.16},
            {"dmg": 0, "range": 124, "cd": 0, "aura_dmg": 0.33, "aura_speed": 0.20},
            {"dmg": 0, "range": 138, "cd": 0, "aura_dmg": 0.42, "aura_speed": 0.25},
        ],
        "upgrade": [110, 170, 240, 320],
    },
}

TOWER_ORDER = ["arcane", "frost", "flame", "storm", "rune"]

# --- Spells --------------------------------------------------------------
SPELLS = {
    "meteor": {
        "name": "METEORO",
        "key": "Q",
        "cd": 22.0,
        "color": "flame",
        "desc": "DANO ALTO EM AREA",
    },
    "nova": {
        "name": "NOVA DE GELO",
        "key": "W",
        "cd": 30.0,
        "color": "frost",
        "desc": "CONGELA TODOS",
    },
    "bless": {
        "name": "BENCAO",
        "key": "E",
        "cd": 60.0,
        "color": "rune",
        "desc": "+3 VIDAS",
    },
    "chain": {
        "name": "RAIO DE CORRENTE",
        "key": "R",
        "cd": 45.0,
        "color": "storm",
        "desc": "RAIOS EM CADEIA ATE 5 ALVOS",
    },
    "time": {
        "name": "DOMINIO DO TEMPO",
        "key": "T",
        "cd": 90.0,
        "color": "arcane",
        "desc": "LENTECIMENTO TODOS POR 10S",
    },
}

SPELL_ORDER = ["meteor", "nova", "bless"]

# --- Enemies -------------------------------------------------------------
# hp/speed/armor/reward/lives are base values, scaled per wave.
ENEMIES = {
    "slime": {
        "name": "GOSMA",
        "hp": 62, "speed": 52, "armor": 0.0, "reward": 8, "lives": 1,
        "size": 20, "color": "grass4",
    },
    "wisp": {
        "name": "FOGO-FATUO",
        "hp": 34, "speed": 92, "armor": 0.0, "reward": 7, "lives": 1,
        "size": 16, "color": "storm0",
    },
    "golem": {
        "name": "GOLEM",
        "hp": 210, "speed": 36, "armor": 0.30, "reward": 16, "lives": 2,
        "size": 24, "color": "stone1",
    },
    "wraith": {
        "name": "ESPECTRO",
        "hp": 96, "speed": 72, "armor": 0.15, "reward": 12, "lives": 1,
        "size": 22, "color": "storm2", "slow_immune": True,
    },
    "boss": {
        "name": "LORD DO VAZIO",
        "hp": 1600, "speed": 28, "armor": 0.25, "reward": 120, "lives": 6,
        "size": 32, "color": "storm2",
    },
    # Novos tipos de inimigos (a partir da onda 10):
    "wraith_fast": {
        "name": "ESPECTRO VELOZ",
        "hp": 78, "speed": 110, "armor": 0.10, "reward": 14, "lives": 1,
        "size": 20, "color": "flame1", "slow_immune": True,
    },
    "golem_heavy": {
        "name": "GOLEM PESADO",
        "hp": 340, "speed": 26, "armor": 0.45, "reward": 22, "lives": 3,
        "size": 28, "color": "stone2",
    },
    "slime_split": {
        "name": "GOSMA DIVIDIDA",
        "hp": 48, "speed": 44, "armor": 0.0, "reward": 6, "lives": 1,
        "size": 18, "color": "rune0",
    },
    "wisp_burn": {
        "name": "FOGO-FATUO QUEIMADOR",
        "hp": 40, "speed": 84, "armor": 0.0, "reward": 9, "lives": 1,
        "size": 16, "color": "flame2",
    },
    "wraith_drain": {
        "name": "ESPECTRO DRENADOR",
        "hp": 110, "speed": 66, "armor": 0.20, "reward": 15, "lives": 2,
        "size": 22, "color": "storm1", "slow_immune": True,
    },
    "golem_crystal": {
        "name": "GOLEM DE CRISTAL",
        "hp": 260, "speed": 30, "armor": 0.35, "reward": 18, "lives": 2,
        "size": 26, "color": "arcane1",
    },
    "wisp_shock": {
        "name": "FOGO-FATUO CHOQUE",
        "hp": 36, "speed": 98, "armor": 0.0, "reward": 8, "lives": 1,
        "size": 16, "color": "storm1",
    },
    "boss_void": {
        "name": "LORD DO VAZIO PRIMORDIAL",
        "hp": 2800, "speed": 24, "armor": 0.30, "reward": 200, "lives": 8,
        "size": 36, "color": "flame3",
    },
}
