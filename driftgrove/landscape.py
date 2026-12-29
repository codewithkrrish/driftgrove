"""Seeded procedural landscapes, rendered as plain ASCII frames.

Everything here is deterministic: the same seed, preset, phase and tick
always produce the same frame. That is the whole point of the tool — a
seed you can paste to a friend and they see the exact grove you saw.
"""

from __future__ import annotations

import hashlib
import math
import random
from dataclasses import dataclass

PHASES = ("dawn", "day", "dusk", "night")
MAX_RAIN = 3


@dataclass(frozen=True)
class Preset:
    """One landscape flavour: how tall the hills are, how thick the trees."""

    name: str
    hill_amp: float
    tree_density: float
    default_rain: int
    default_phase: str
    blurb: str


PRESETS: dict[str, Preset] = {
    "meadow": Preset("meadow", 0.10, 0.10, 0, "day",
                     "gentle hills, a few trees, open sky"),
    "pinewood": Preset("pinewood", 0.16, 0.42, 0, "dusk",
                       "steeper ridges packed with pines"),
    "monsoon": Preset("monsoon", 0.12, 0.22, 3, "day",
                      "heavy rain over green hills"),
    "nightgrove": Preset("nightgrove", 0.14, 0.30, 0, "night",
                         "stars, a moon, and dark tree lines"),
    "highlands": Preset("highlands", 0.24, 0.06, 1, "dawn",
                        "big bare hills, weather rolling in"),
}


def seed_to_int(seed: str) -> int:
    """Turn any seed text into a stable integer.

    Words make better shareable seeds than numbers ("monsoon-42" sticks
    in the head), so hash the text instead of demanding digits.
    """
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


@dataclass
class Scene:
    """A generated landscape. Build once, render many ticks of it."""

    seed: str
    preset: Preset
    width: int
    height: int

    def __post_init__(self) -> None:
        if self.width < 20 or self.height < 8:
            raise ValueError("scene needs at least 20x8 cells to look like anything")
        rng = random.Random(seed_to_int(self.seed) ^ seed_to_int(self.preset.name))
        # Two ridge lines: a far one (drawn faint) and the near ground.
        self._far_phase = [rng.uniform(0, math.tau) for _ in range(3)]
        self._near_phase = [rng.uniform(0, math.tau) for _ in range(3)]
        self._far_freq = [rng.uniform(0.05, 0.13) for _ in range(3)]
        self._near_freq = [rng.uniform(0.035, 0.10) for _ in range(3)]
        # Stars and trees are fixed for the life of the scene.
        self._stars = {
            (rng.randrange(self.width), rng.randrange(max(2, self.height // 2)))
            for _ in range(self.width * self.height // 28)
        }
        tree_count = int(self.width * self.preset.tree_density)
        candidates = list(range(2, self.width - 2))
        rng.shuffle(candidates)
        picked: list[int] = []
        for x in candidates:
            if len(picked) >= tree_count:
                break
            if all(abs(x - other) >= 3 for other in picked):
                picked.append(x)
        self._tree_xs = sorted(picked)
        self._tree_heights = {x: rng.randint(3, 5) for x in self._tree_xs}
        self._cloud_seeds = [(rng.randrange(self.width), rng.randrange(1, 4),
                              rng.randint(4, 9)) for _ in range(max(2, self.width // 22))]

    # -- geometry ------------------------------------------------------
    def _ridge_y(self, x: int, phases: list[float], freqs: list[float],
                 base: float, amp: float) -> int:
        wave = sum(math.sin(x * f + p) for f, p in zip(freqs, phases)) / len(phases)
        return int(round(base + wave * amp * self.height))

    def far_ridge(self, x: int) -> int:
        return self._ridge_y(x, self._far_phase, self._far_freq,
                             self.height * 0.52, self.preset.hill_amp * 0.7)

    def near_ridge(self, x: int) -> int:
        # The near ground must stay below the far hills, or the two
        # ridges cross and the scene folds in on itself.
        y = self._ridge_y(x, self._near_phase, self._near_freq,
                          self.height * 0.68, self.preset.hill_amp)
        return max(y, min(self.height - 2, self.far_ridge(x) + 3))

    # -- rendering -----------------------------------------------------
    def render(self, tick: int = 0, phase: str | None = None,
               rain: int | None = None, wind: int = 0) -> list[str]:
        """Render one frame. ``tick`` drives clouds and rain motion."""
        phase = phase or self.preset.default_phase
        if phase not in PHASES:
            raise ValueError(f"unknown phase {phase!r}; pick one of {', '.join(PHASES)}")
        rain = self.preset.default_rain if rain is None else rain
        if not 0 <= rain <= MAX_RAIN:
            raise ValueError(f"rain must be between 0 and {MAX_RAIN}")

        w, h = self.width, self.height
        grid = [[" "] * w for _ in range(h)]

        # Sky furniture first; ground and trees paint over it.
        if phase in ("night", "dusk"):
            for sx, sy in self._stars:
                if sy < self.far_ridge(sx):
                    grid[sy][sx] = "*" if (sx + sy + tick // 6) % 7 else "+"
        self._draw_orb(grid, phase)
        self._draw_clouds(grid, tick, wind, phase)

        for x in range(w):
            far = max(0, min(h - 1, self.far_ridge(x)))
            near = max(0, min(h - 1, self.near_ridge(x)))
            for y in range(far, h):
                grid[y][x] = ":" if y < near else self._ground_char(x, y)
            grid[far][x] = ":" if far < near else grid[far][x]
            if 0 <= near < h:
                grid[near][x] = "_"

        for x in self._tree_xs:
            self._draw_tree(grid, x, self.near_ridge(x))

        if rain:
            self._draw_rain(grid, tick, rain, wind)

        return ["".join(row) for row in grid]

    def _ground_char(self, x: int, y: int) -> str:
        # Deterministic texture so the ground does not shimmer per tick.
        n = (x * 374761393 + y * 668265263 + seed_to_int(self.seed)) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        pick = n % 11
        return "." if pick < 5 else ("," if pick < 7 else ("'" if pick < 8 else " "))

    def _draw_orb(self, grid: list[list[str]], phase: str) -> None:
        """Sun for dawn/day/dusk, moon for night, parked by phase."""
        spots = {"dawn": 0.16, "day": 0.5, "dusk": 0.84, "night": 0.78}
        cx = int(self.width * spots[phase])
        cy = 2 if phase in ("day", "night") else max(2, self.height // 4)
        glyph = "O" if phase != "night" else "C"
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                x, y = cx + dx, cy + dy
                if 0 <= x < self.width and 0 <= y < self.height:
                    if abs(dx) + abs(dy) < 2:
                        grid[y][x] = glyph
        if phase == "day":
            for dx, dy in ((-3, 0), (3, 0), (0, -2), (-2, -1), (2, -1)):
                x, y = cx + dx, cy + dy
                if 0 <= x < self.width and 0 <= y < self.height:
                    grid[y][x] = "\\" if dx < 0 and dy else ("/" if dx > 0 and dy else "-")

    def _draw_clouds(self, grid: list[list[str]], tick: int, wind: int,
                     phase: str) -> None:
        if phase == "night":
            return
        drift = tick // 3 + wind * 2
        for start_x, y, length in self._cloud_seeds:
            x0 = (start_x + drift) % (self.width + length) - length
            for i in range(length):
                x = x0 + i
                if 0 <= x < self.width and y < self.height and grid[y][x] == " ":
                    grid[y][x] = "-" if 0 < i < length - 1 else "~"

    def _draw_tree(self, grid: list[list[str]], x: int, ground_y: int) -> None:
        height = self._tree_heights[x]
        top = ground_y - height
        for i in range(height):
            y = top + i
            if not (0 <= y < self.height):
                continue
            if i == height - 1:
                grid[y][x] = "|"
            elif i == 0:
                grid[y][x] = "^"
            else:
                grid[y][x] = "*"
                for dx in (-1, 1):
                    if 0 <= x + dx < self.width and grid[y][x + dx] in " .,'_~:":
                        grid[y][x + dx] = "\\" if dx < 0 else "/"

    def _draw_rain(self, grid: list[list[str]], tick: int, rain: int,
                   wind: int) -> None:
        rng = random.Random(seed_to_int(self.seed) + 7919)
        drops = self.width * rain // 2
        for _ in range(drops):
            base_x = rng.randrange(self.width)
            base_y = rng.randrange(self.height)
            x = (base_x + tick + wind * tick // 2) % self.width
            y = (base_y + tick * 2) % self.height
            if grid[y][x] in " .,'":
                grid[y][x] = "/"
