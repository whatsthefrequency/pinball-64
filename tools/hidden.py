"""Where the ball is behind something, worked out from pictures of how far away everything is (build/depth, from build_table.py --depth).

    hidden.py       a map of the table: how much of the ball is hidden, 0-9, where it can be

`wants(v)` -> for each dot of picture v: how often something is in front of the ball there, and how often the ball is in front, over all
places in config.BEHIND where the ball can be. There the first must be drawn in one of the two colours that cover a sprite, the rest in the others."""
import functools, pathlib, sys
import numpy as np
from PIL import Image
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import config
from config import ALONG, ASIDE, BALL, BUILD
yy, xx = np.mgrid[0:184, 0:320] + .5


@functools.lru_cache(4)
def depth(v): return np.asarray(Image.open(BUILD / f"depth/{v:03d}.png")).astype(np.float32) / 65535 * 400


def ball(v, x, y):
    """-> dots of the ball, in the picture; which of them are hidden"""
    X, Y, s = config.seen(v // ASIDE, v % ASIDE, x, y, BALL); r = BALL * s
    if not (0 < s < 6 and -r < X < 320 + r and -r < Y < 184 + r): return None
    a, b, c, d = max(0, int(Y - r)), min(184, int(Y + r) + 2), max(0, int(X - r)), min(320, int(X + r) + 2)
    if a >= b or c >= d: return None
    on = ((xx[a:b, c:d] - X) ** 2 + ((yy[a:b, c:d] - Y) / config.SQUEEZE) ** 2) <= r * r
    return np.s_[a:b, c:d], on, on & (depth(v)[a:b, c:d] < config.F / s - BALL * .5)


def wants(v):
    front, back = np.zeros((184, 320), np.int32), np.zeros((184, 320), np.int32); i = v // ASIDE
    for x0, x1, y0, y1 in config.BEHIND:
        for y in np.arange(y0, y1 + .1, 1.5):
            import mkcrt
            if abs(mkcrt.follow(int(y)) / 4 - i) > ALONG * .3: continue                 # the camera is never so far from it
            for x in np.arange(x0, x1 + .1, 1.5):
                if not can(x, y): continue
                q = ball(v, x, y)
                if q: s, on, hid = q; front[s] += hid; back[s] += on & ~hid
    return front, back


@functools.lru_cache(1)
def solid():
    import table; return table.maps()["near"]


def can(x, y): n = solid()[min(255, int(y)), min(127, int(x))]; return n == 0 or n >= 128


if __name__ == "__main__":
    import mkcrt; m = solid(); print(m.shape, m.min(), m.max())
    print("      " + "".join(f"{x:<3d}" for x in range(4, 128, 9)))
    for y in range(6, 250, 4):
        row = ""
        for x in range(4, 127, 3):
            if not can(x, y): row += "#"; continue
            f = []
            for i in {max(0, min(ALONG - 1, mkcrt.follow(max(0, min(255, y + d))) // 4)) for d in (-14, 0, 14)}:
                for j in (1, 3, 5):
                    q = ball(i * ASIDE + j, x, y)
                    if q and q[1].any(): f.append(q[2].sum() / q[1].sum())
            row += " " if not f else ".123456789"[min(9, int(np.mean(f) * 10))]
        print(f"{y:4d}  {row}")
