"""The bounce maps: for every cell of the table, how far the ball's middle is from touching something, and which way that surface faces.

    table.py      -> build/maps.npz, build/maps.png

near[y, x]    0 = nothing near; else 128 + 32 x distance in units (less than 128: the ball is inside by that much)
face[y, x]    material x 64 + direction, 0..63 clockwise from the right (y is down)
low_*, up_*   the same round a lower flipper and the upper right one in each of their positions, as left ones, 32 x 32 cells from start(flipper); arm = speed of the
              surface along its direction when the flipper moves up one position, 64ths of a unit. A right flipper is the mirror image
hang_*        round the upper left one: up_* with x and y swapped, and the positions in the opposite order
"""
import math, sys
import numpy as np
import config
from config import BALL, BUILD, CORNER, GATE, LEFT, RIGHT, TOP, WALL

def start(flipper): a, b = flipper.pivot; return (a - config.UPPER.room, b - 8) if flipper is config.HANGING else (a - 8, b - flipper.room)
REACH = 1.0                                       # units: nothing further than this can be touched from within the cell


def bar(p, a, b, r0, r1=None):
    """Distance to a bar from a to b whose ends are round, r0 and r1"""
    r1 = r0 if r1 is None else r1; a, b = np.array(a, float), np.array(b, float); d = b - a; long = np.hypot(*d); u = d / long; q = p - a
    x, y = q @ u, np.abs(q @ np.array([-u[1], u[0]])); k = (r0 - r1) / long; c = math.sqrt(1 - k * k)
    t = np.clip((x + y * k / c) / long, 0, 1); return np.hypot(x - t * long, y) - (r0 + (r1 - r0) * t)


def distance(p, points, r):
    p1 = [np.array(q, float) for q in points]
    if len(p1) == 1: return np.hypot(*np.moveaxis(p - p1[0], -1, 0)) - r
    if len(p1) == 2: return bar(p, *p1, r)
    out = np.min([bar(p, p1[i], p1[(i + 1) % 3], 0) for i in range(3)], 0); side = []
    for i in range(3): e = p1[(i + 1) % 3] - p1[i]; q = p - p1[i]; side.append(e[0] * q[..., 1] - e[1] * q[..., 0])
    inside = np.all(np.array(side) > 0, 0) | np.all(np.array(side) < 0, 0); return np.where(inside, -out, out) - r


def outer(p):
    """The wall round the table, from inside"""
    x, y = p[..., 0], p[..., 1]; d = np.minimum(np.minimum(x - LEFT, RIGHT - x), y - TOP)
    for cx, there in ((LEFT + CORNER, x < LEFT + CORNER), (RIGHT - CORNER, x > RIGHT - CORNER)):
        d = np.where(there & (y < TOP + CORNER), CORNER - np.hypot(x - cx, y - TOP - CORNER), d)
    a, b = config.MOUTH; out = np.minimum(x - a, b - x)                          # Jotun's mouth: an opening in the far wall
    return np.where((y < TOP + BALL + 1) & (out > 0) & (np.abs(d - (y - TOP)) < 1e-9), np.minimum(np.hypot(out, np.maximum(y - TOP, 0)), y - TOP + config.MOUTH_DEEP), d)


def stone(p, at):
    x, y = p[..., 0], p[..., 1]; k = config.STONE_DEEP / 2; mid = at[0] + (k if at[0] == LEFT else -k); dx = np.abs(x - mid) - k; dy = np.abs(y - at[1]) - config.STONE_LONG / 2
    return np.where((dx > 0) & (dy > 0), np.hypot(dx, dy), np.maximum(dx, dy))


def everything(): return [(outer, WALL)] + [(lambda p, at=at: stone(p, at), WALL) for at in config.STONES] + [(lambda p, q=q, r=r: distance(p, q, r), m) for q, r, m, _ in config.shapes()]


def cells(field, x0, y0, w, h):
    """field(points) -> distance of the ball's edge. -> near, direction 0..63, normal"""
    p = np.stack(np.meshgrid(np.arange(w) + x0 + .5, np.arange(h) + y0 + .5), -1); e = .05; d = field(p)
    g = np.stack([field(p + (e, 0)) - field(p - (e, 0)), field(p + (0, e)) - field(p - (0, e))], -1); g /= np.maximum(np.hypot(*np.moveaxis(g, -1, 0)), 1e-9)[..., None]
    near = np.where(d > REACH, 0, np.clip(np.round(d * 32) + 128, 1, 255)); return near.astype(np.uint8), (np.round(np.arctan2(g[..., 1], g[..., 0]) / math.tau * 64).astype(int) % 64).astype(np.uint8), p


def maps():
    parts = everything(); p = np.stack(np.meshgrid(np.arange(128) + .5, np.arange(256) + .5), -1); every = np.stack([f(p) for f, _ in parts]); which = every.argmin(0); kind = np.array([m for _, m in parts])[which]
    near, face, _ = cells(lambda q: np.min([f(q) for f, _ in parts], 0) - BALL, 0, 0, 128, 256); return dict(near=near, face=face | (kind << 6).astype(np.uint8)) | flips("low", config.LOWER) | (up := flips("up", config.UPPER)) | turned(up)


def turned(up):
    n, d, a = (up["up_" + k][::-1].transpose(0, 2, 1) for k in ("near", "face", "arm")); return dict(hang_near=n, hang_face=(16 - d.astype(int) & 63).astype(np.uint8), hang_arm=-a)


def flips(name, f):
    step = f.angle(0) - f.angle(1); out = []
    for pose in range(config.POSES):
        piv = np.array(f.pivot, float); tip = np.array(f.end(pose))
        n, d, p = cells(lambda q: bar(q, piv, tip, f.base_r, f.tip_r) - BALL, *start(f), 32, 32)
        k = d / 64 * math.tau; q = p - piv - BALL * np.stack([np.cos(k), np.sin(k)], -1)               # where they touch, from the pivot
        v = np.stack([q[..., 1], -q[..., 0]], -1) * step; out.append((n, d, np.clip(np.round((v[..., 0] * np.cos(k) + v[..., 1] * np.sin(k)) * 64), -127, 127).astype(np.int8)))
    return {f"{name}_{k}": np.stack(v) for k, v in zip(("near", "face", "arm"), zip(*out))}


if __name__ == "__main__":
    from PIL import Image
    m = maps(); BUILD.mkdir(exist_ok=True); np.savez(BUILD / "maps.npz", **m)
    im = np.zeros((256, 128, 3), np.uint8) + 40; im[(m["near"] > 0) & (m["near"] < 128)] = (200, 120, 60); g = (m["face"] >> 6 == GATE) & (m["near"] > 0) & (m["near"] < 128); im[g] = (90, 200, 90)
    for name, f in (("low", config.LOWER), ("up", config.UPPER), ("hang", config.HANGING)):
        n = m[name + "_near"][0]; x, y = start(f); v, u = np.nonzero((n > 0) & (n < 128)); u = u + x if name != "up" else 2 * config.MIDDLE - 1 - u - x; im[v + y, np.maximum(u, 0)] = (240, 240, 90)
    Image.fromarray(im).resize((512, 1024), 0).save(BUILD / "maps.png")
    print("the ball can be in", int(((m["near"] == 0) | (m["near"] >= 128)).sum()), "cells; fastest flipper", m["low_arm"].max() / 64, "units a step")
