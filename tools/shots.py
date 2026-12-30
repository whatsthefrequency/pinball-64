"""What the upper flippers are good for: every launch, and from it a flip at every moment while the ball is at the flipper. Prints a table."""
import collections
import config, physics
from physics import Ball

PULLS = range(1, 27); speed = lambda pull: -(config.WEAKEST + config.EACH * pull)
LEFT, RIGHT = 0, 1


def climbs(vy):
    """Does a ball that comes on to the bridge with this speed get over it?"""
    v = -vy / physics.GAP; at = 0.
    for _ in range(300):
        v += physics.SLOPE[min(126, int(at))]; at += v / 1024
        if at < 0: return False
        if at > physics.TOP_OF_ROAD: return True
    return False


def copy(b): c = Ball.__new__(Ball); c.__dict__.update({**b.__dict__, "pose": b.pose[:], "moves": b.moves[:], "hits": []}); return c


def feeds(pull):
    """A launch, until the ball touches the upper right flipper or comes past the one that hangs on the left -> the ball, which flipper; None if neither"""
    b = Ball(vy=speed(pull)); left, right = config.HANGING.pivot[1], config.UPPER.pivot[1]
    for _ in range(500):
        n = len(b.hits); b.frame(); x, y = b.x / 256, b.y / 256
        if b.gate and any(h[0] == 4 + RIGHT for h in b.hits[n:]): return b, RIGHT
        if b.gate and x < 28 and left - 6 < y < left + 20 and b.vy > 0: return b, LEFT
        if b.lost or b.gate and y > right + 30: break
    return b, None


HARD = 1024                                       # softer than this a stone or the hammer does not count, as in "events" in src/game.s
def shot(b, side, hold=14, frames=90):
    """A flip now -> what the ball hits because of it, before it is down at the lower flippers again. BRIDGE: it gets over it. Nothing if the flipper does not touch the ball"""
    b = copy(b); got = set(); spots = config.targets(); a, c, y0 = config.BRIDGE_IN; struck = False
    for f in range(frames):
        n = len(b.hits); on = f < hold; b.frame(on and side == LEFT, on and side == RIGHT); x, y = b.x / 256, b.y / 256; new = b.hits[n:]
        if not struck:
            if f > hold: break
            struck = b.pose[side] > 0 and any(h[0] == 4 + side for h in new)
            continue
        if b.vy < 0 and y0 - 22 < y < y0 and a <= x < c: return got | ({"BRIDGE"} if climbs(b.vy) else set())
        if y < config.TOP + config.BALL and config.MOUTH[0] < x < config.MOUTH[1]: return got | {"GIANT"}
        for k, hx, hy, hard in new:
            if k == config.WALL and hard >= HARD: got |= {"hammer" if i == 6 else "stone" for i, (x0, x1, t0, t1) in enumerate(spots) if x0 <= hx < x1 and t0 <= hy < t1}
            if k == config.BUMPER: got.add("bumper")
        if y > 205 or b.lost: break
    return got


def judge():
    """-> {side: (launches that come to it, flips, {what: how many of them}, frames that the ball is there)}, launches that leave the ball lying"""
    fed = {0: [], 1: []}; hits = {0: collections.Counter(), 1: collections.Counter()}; flips = [0, 0]; stay = {0: [], 1: []}; stuck = []
    for pull in PULLS:
        b, side = feeds(pull); t = 0
        if side is None: continue
        end = (config.UPPER.pivot[1] + 24 if side else config.HANGING.pivot[1] + 22) * 256; fed[side].append(pull)
        while t < 90 and b.y < end and not b.lost: flips[side] += 1; hits[side].update(shot(b, side) or {"nothing"}); b.frame(); t += 1
        stay[side].append(t)
        if t >= 90: stuck.append(pull)
    return {s: (fed[s], flips[s], hits[s], stay[s]) for s in (0, 1)}, stuck


if __name__ == "__main__":
    r, stuck = judge(); p = config.SOFT_PULL; print(f"{sum((k in r[RIGHT][0]) if k <= p else (k in r[LEFT][0]) for k in PULLS)} of 26 launches come where the bar's colour says; stuck: {stuck or 'none'}")
    for s, name in ((RIGHT, "right"), (LEFT, "left")): fed, n, hits, stay = r[s]; print(f"{name:5} fed by pulls {fed}, {min(stay)} to {max(stay)} frames to flip in; {n} flips:", ", ".join(f"{k} {v * 100 // n}%" for k, v in hits.most_common()))
