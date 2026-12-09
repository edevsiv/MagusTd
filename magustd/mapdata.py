"""Static map layout: the road, the pond and all decorative props."""

from __future__ import annotations

from .config import GRID_H, GRID_W, MAP_H, MAP_W, TILE

# Road corners in grid coordinates (col, row). The road enters on the left
# and leaves on the right, snaking through the whole meadow.
CORNERS = [
    (0, 1), (12, 1), (12, 3), (3, 3), (3, 5),
    (13, 5), (13, 7), (2, 7), (2, 9), (15, 9),
]


def _walk_corners(corners) -> list[tuple[int, int]]:
    cells: list[tuple[int, int]] = []
    seen = set()
    for (x1, y1), (x2, y2) in zip(corners, corners[1:]):
        dx = (x2 > x1) - (x2 < x1)
        dy = (y2 > y1) - (y2 < y1)
        x, y = x1, y1
        while (x, y) != (x2, y2):
            if (x, y) not in seen:
                seen.add((x, y))
                cells.append((x, y))
            x += dx
            y += dy
    if corners[-1] not in seen:
        cells.append(corners[-1])
    return cells


PATH_CELLS: list[tuple[int, int]] = _walk_corners(CORNERS)
PATH_INDEX: dict[tuple[int, int], int] = {c: i for i, c in enumerate(PATH_CELLS)}

POND = {(0, 10), (1, 10), (2, 10), (0, 11), (1, 11), (2, 11)}

PROP_TREES = [
    (1, 0), (4, 0), (8, 0), (10, 0), (13, 0),
    (0, 4), (1, 4), (6, 4), (9, 4), (14, 4),
    (0, 6), (5, 6), (8, 6), (11, 8), (14, 8),
    (0, 8), (6, 8), (9, 8),
    (4, 10), (6, 10), (8, 10), (11, 10), (13, 10),
    (3, 11), (5, 11), (15, 11),
]

PROP_ROCKS = [(7, 2), (9, 2), (14, 2), (15, 6), (1, 8), (4, 8), (12, 10), (15, 4)]
PROP_BUSHES = [(2, 2), (11, 2), (3, 6), (12, 6), (7, 8), (1, 9), (14, 10), (5, 2)]
PROP_FLOWERS = [(2, 0), (7, 6), (15, 2), (3, 2), (10, 8), (0, 2), (12, 8), (5, 10)]
PROP_MUSHROOMS = [(2, 4), (12, 0), (0, 0), (15, 8), (7, 11), (1, 2)]


def cell_center(cell) -> tuple[int, int]:
    return (cell[0] * TILE + TILE // 2, cell[1] * TILE + TILE // 2)


BLOCKED = set(PATH_CELLS) | set(POND)
BLOCKED |= set(PROP_TREES) | set(PROP_ROCKS)
BUILDABLE = {
    (x, y)
    for y in range(GRID_H)
    for x in range(GRID_W)
    if (x, y) not in BLOCKED and 0 <= x < GRID_W and 0 <= y < GRID_H
}

# Enemy route in pixels: a little outside the map, through every road cell,
# then off the right edge.
_ENTRY = (-24, PATH_CELLS[0][1] * TILE + TILE // 2)
_EXIT = (MAP_W + 26, PATH_CELLS[-1][1] * TILE + TILE // 2)
WAYPOINTS = [(_ENTRY[0], _ENTRY[1])] + [cell_center(c) for c in PATH_CELLS] + [_EXIT]
SPAWN_POS = _ENTRY
EXIT_POS = _EXIT


def _torches() -> list[tuple[int, int]]:
    """Place torch posts on alternating sides of the road."""
    spots: list[tuple[int, int]] = []
    side = 1
    for i in range(4, len(PATH_CELLS) - 2, 7):
        x, y = PATH_CELLS[i]
        px, py = cell_center((x, y))
        prev = PATH_CELLS[i - 1]
        dx = x - prev[0]
        dy = y - prev[1]
        if dx and dy:
            continue
        # perpendicular to the road direction
        if dx:
            ox, oy = 0, 14 * side
        else:
            ox, oy = 14 * side, 0
        tx, ty = px + ox, py + oy
        if 8 < tx < MAP_W - 8 and 10 < ty < MAP_H - 6:
            spots.append((tx, ty))
            side *= -1
    return spots


TORCH_CELLS = _torches()

# Small water ripples animated every frame.
RIPPLES = [(0, 10, 8, 6), (2, 10, 18, 14), (1, 11, 12, 20), (0, 11, 8, 24)]
