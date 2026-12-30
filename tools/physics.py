"""How the ball and the flippers move: the same whole-number arithmetic as src/physics.s, step for step.

Places: 256 = one unit. Speeds: 4096 = one unit a step, and there are 4 steps in a frame. y is down.
"""
import math
import numpy as np
import config
from config import BUMPER, GATE, POSES, SLING, STEPS, WALL
import table

GRAVITY = 70                                      # a frame
BOUNCE = [96, 90, 80, 60]                         # of 256: how much speed is left, by material
FLIP_BOUNCE = 100
KICK = [0, 3300, 3000, 0]                         # what bumpers and slingshots add
KICK_FROM = [0, 200, 900, 0]                      # but only if it hits them faster than this
SOFT = 260                                        # slower than this it does not bounce, but rolls
FASTEST = 7900
NX = [round(127 * np.cos(i / 64 * 2 * np.pi)) for i in range(64)]; NY = [round(127 * np.sin(i / 64 * 2 * np.pi)) for i in range(64)]
MAPS, PAIRS = {}, []
def use_table():
    """Works out the maps of the table in config: as plain lists, those are quicker to look things up in. PAIRS: where the maps round the flippers start, the maps, whose they are (0 left, 1 right)"""
    MAPS.update({k: v.astype(int).tolist() for k, v in table.maps().items()}); PAIRS[:] = [(*table.start(f), *(MAPS[f"{n}_{k}"] for k in ("near", "face", "arm")), sides) for n, f, sides in (("low", config.LOWER, (0, 1)), ("up", config.UPPER, (1,)), ("hang", config.HANGING, (0,)))]
use_table()
cut = lambda p, s: (abs(p) >> s) * (1 if p >= 0 else -1)                                       # towards zero, as the C64 does it


# On the bridge the ball runs along a line of 128 points. How fast: 4096 = one of their distances in a step, as on the table
ROAD, LONG = config.bridge(127); GAP = LONG / 127
STEEP = 120                                       # how hard it is to climb, as GRAVITY
def slope():
    """What the bridge does to the speed in a frame, at each of its points"""
    return [max(-127, min(127, round((GRAVITY * (b[1] - a[1]) - STEEP * (b[2] - a[2])) / math.dist(a, b)))) for a, b in zip(ROAD, ROAD[1:])] + [0]
SLOPE = [round(v / GAP) for v in slope()]; RAIL_FASTEST = round(2300 / GAP); TOP_OF_ROAD = max(range(128), key=lambda k: ROAD[k][2])

height = lambda rs: float(np.interp((rs >> 7) / 2, range(128), [p[2] for p in ROAD]))       # above the table, at place rs of the bridge


class Ball:
    def __init__(self, x=config.START[0], y=config.START[1], vx=0, vy=0):
        self.x, self.y, self.vx, self.vy = round(x * 256), round(y * 256), vx, vy; self.pose = [0, 0]; self.moves = [0, 0]; self.gate = 0; self.hits = []; self.lost = False; self.tick = 0

    def touch(self, near, face, bounce, kick, kick_from, surface=0, flip=False):
        """One surface near the ball. flip: the ball is seen in the mirror"""
        nx, ny = NX[face & 63], NY[face & 63]
        if flip: nx = -nx
        fx, fy = (self.x & 255) - 128, (self.y & 255) - 128
        d = near - 128 + ((cut(nx * fx, 8) + cut(ny * fy, 8)) >> 2)
        if d >= 0: return 0
        d = min(-d, 127); self.x += cut(d * nx, 4); self.y += cut(d * ny, 4)
        v = cut(self.vx * nx, 7) + cut(self.vy * ny, 7) - surface
        if v >= 0: return 0
        v = -v; j = v + (v * bounce >> 8 if v >= SOFT else 0); hard = v
        if v >= kick_from: j += kick
        self.vx += cut(j * nx, 7); self.vy += cut(j * ny, 7)
        self.vx = max(-FASTEST, min(FASTEST, self.vx)); self.vy = max(-FASTEST, min(FASTEST, self.vy)); return hard

    def step(self, buttons):
        self.tick ^= 1
        for i in (0, 1):
            m = 1 if buttons[i] and self.pose[i] < POSES - 1 else -1 if not buttons[i] and self.pose[i] and self.tick else 0
            self.pose[i] += m; self.moves[i] = m
        self.x += self.vx >> 4; self.y += self.vy >> 4
        if self.y >= 252 * 256: self.lost = True; return
        x, y = self.x >> 8, self.y >> 8; near = MAPS["near"][y][x]
        if near:
            face = MAPS["face"][y][x]; k = face >> 6
            if k != GATE or self.gate:
                hard = self.touch(near, face, BOUNCE[k], KICK[k], KICK_FROM[k] if KICK[k] else 32767)
                if hard: self.hits.append((k, x, y, hard))
        for left, top, nears, faces, arms, sides in PAIRS:
            y = (self.y >> 8) - top
            if not 0 <= y < 32: continue
            for i in sides:
                mx = self.x if not i else 2 * config.MIDDLE * 256 - 1 - self.x; x = (mx >> 8) - left
                if 0 <= x < 32:
                    p = self.pose[i]; near = nears[p][y][x]
                    if near:
                        hard = self.touch(near, faces[p][y][x], FLIP_BOUNCE, 0, 32767, arms[p][y][x] * 64 if self.moves[i] > 0 else 0, bool(i))
                        if hard: self.hits.append((4 + i, x, y, hard))

    def frame(self, left=0, right=0):
        self.vy += GRAVITY; self.vx -= self.vx >> 8; self.vy -= self.vy >> 8
        if not self.gate and self.x < 108 * 256: self.gate = 1
        for _ in range(STEPS):
            if not self.lost: self.step((left, right))
