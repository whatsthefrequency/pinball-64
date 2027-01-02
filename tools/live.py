"""Plays the real cartridge in VICE, frame by frame, and compares what is seen with the encoder's pictures.

    live.py "D50 .60 L10 .5 LR9" [compare every so many frames]     L/R flippers, U both, D pull, . nothing; every number is frames
    live.py robot 600 [every]                                       a simple player
    live.py title 600 [every]                                       the title screen. The others press fire there first

-> build/live/NNNNN.png and measurements. LIVE=name: another folder than live, to run several at once; SEED for the robot
"""
import json, os, pathlib, random, re, socket, subprocess, sys
import numpy as np
from PIL import Image
import config
from c64color import PALETTE_RGB
from encode import decode_index
import mkcrt
from monitor import Monitor, STOPPED

OUT = config.BUILD / os.environ.get("LIVE", "live"); KEYS = {"U": 1, "D": 2, "L": 4, "R": 8, "F": 16, ".": 0}
LABELS = {n: int(a, 16) for a, n in re.findall(r"^al (\w+) \.(\w+)$", (config.CART / "main.lbl").read_text(), re.M)}


TITLE = 5                                         # state
FLOOR, LIGHT = 16, 17                             # the two colours that change: numbers of their own here


class Live:
    def __init__(self):
        OUT.mkdir(exist_ok=True); self.m = bytearray(65536)
        for attempt in range(4):                  # now and then VICE misses its first command
            with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
            self.vice = subprocess.Popen(["env", f"CRT={config.CART / 'pinball.crt'}", config.ROOT / "tools/vice.sh", OUT / f"end{port}.png", "4000", *(["-ntsc"] if config.NTSC else []), "-remotemonitor", "-remotemonitoraddress", f"ip4://127.0.0.1:{port}"])
            # stopped where the joystick has just been read: LDA $dc00
            try: self.mon = Monitor(port); self.mon.cmd(f"break exec ${LABELS['controls'] + 3:04x}"); self.next(); return
            except TimeoutError: self.vice.kill(); self.vice.wait()
        raise SystemExit("VICE does not answer")
    def read(self, first, last):
        first &= 0xFFF0; last |= 0xF
        for line in self.mon.cmd(f"m ${first:04x} ${last:04x}", re.compile(rb">C:%04x .*\(C:\$\w+\) $" % (last & 0xFFF0), re.S)).splitlines():
            f = re.match(r">C:(\w{4})  ((?:\w\w ? ?)+)", line)
            if f: a = int(f[1], 16); b = bytes.fromhex(f[2].replace(" ", "")); self.m[a:a + len(b)] = b
    def next(self): self.mon.go(); self.read(0, 0x9F); self.read(LABELS["low_start"], LABELS["low_end"]); self.read(0x400, 0x4FF)
    def frame(self, joy): self.mon.cmd(f"r a = ${0x7F ^ joy:02x}"); self.next()
    def start(self):
        """From the title screen into the game"""
        while self["state"] == TITLE: self.frame(16 * (self["logo_on"] and self["frames"] >> 2 & 1))
        for _ in range(12): self.frame(0)
    def in_picture(self):
        """Stopped while the beam draws the picture (the colours came before the game): a screenshot would be half this frame, half the last"""
        self.read(0xD010, 0xD01F); return 60 < (self.m[0xD012] | (self.m[0xD011] & 128) << 1) < 251
    def whole_picture(self, name, joy):
        """Like frame, but on the way the picture is taken at line 251, where the beam has just drawn all of it"""
        self.mon.cmd(f"r a = ${0x7F ^ joy:02x}"); self.mon.cmd(f"until ${LABELS['irq_flip']:04x}", STOPPED); self.picture(name); self.next()
    def poke(self, name, *values): self.mon.cmd(f"> ${LABELS[name]:04x} " + " ".join(f"{b:02x}" for b in values))
    def done(self, n):
        """So many things are done already; with all four Ragnarok begins"""
        self.poke("goals", 15 >> 4 - n); self.poke("level", n); self.poke("fury", 0, 4 * (n == 4)); self.poke("omen", config.OMEN * (n == 4))
    def picture(self, name): self.mon.cmd(f'screenshot "{OUT / name}.png" 2'); return np.asarray(Image.open(OUT / f"{name}.png").convert("RGB"))
    def close(self): self.mon.s.sendall(b"quit\n"); self.vice.wait(20)
    def __getitem__(self, name): return self.m[LABELS[name]]
    def word(self, name): a = LABELS[name]; return self.m[a] | self.m[a + 1] << 8


enc = dict(np.load(config.BUILD / "enc/table.npz")); views = {}
pairs = mkcrt.all_flippers(); shown_of = [min(range(4), key=lambda k: (abs(config.SHOWN[k] - p), -k)) for p in range(config.POSES)]
lit = json.loads((config.BUILD / "enc/lamps.json").read_text())
def changing(n, before, now):
    """Where a lamp has just got another colour: the main program may not have painted it yet"""
    out = np.zeros((184, 320), bool)
    for cell, lamp, _ in lit[n]:
        if any(b[lamp] != now[lamp] for b in before): out[cell // 40 * 8:cell // 40 * 8 + 8, cell % 40 * 8:cell % 40 * 8 + 16] = True
    return out
def expected(i, j, poses, jolt, lamps):
    """The picture with its flippers (poses None: without) and the lamps in these colours, 184 x 320 colour numbers"""
    n = i * config.ASIDE + j, lamps; v = n[0]
    if n not in views:
        c = enc["colors"][v].copy()
        for cell, lamp, _ in lit[v]: c[cell] = lamps[lamp]
        views[n] = decode_index(enc["screens"][v], c, enc["charset"][config.part(i)], np.array([0, FLOOR, LIGHT])).astype(int)
    out = np.zeros((184, 340), int); out[:, jolt:320 + jolt] = views[n]
    for name, _, places in config.pairs():
        if i >= places or not poses: continue
        for side in (0, 1):
            x, both = mkcrt.flipper_at(pairs, name, i, j, side, shown_of[poses[side]])
            if x == 0: continue
            x = x * 2 - 24 + jolt
            for half, (y, shape) in enumerate(both):
                s = np.frombuffer(shape, np.uint8); y -= 66; code = (s.reshape(21, 3, 1) >> np.array([6, 4, 2, 0]) & 3).reshape(21, 12).repeat(2, 1)
                for r in range(21):
                    for c in range(24):
                        if code[r, c] and 0 <= y + r < 184 and 0 <= x + 24 * half + c < 320: out[y + r, x + 24 * half + c] = mkcrt.BLADE[[0, 0, 2, 1][code[r, c]]]
    return out[:, :320]


def robot(g, held):
    """Pulls the plunger, and presses a flipper when a ball is near it, sometimes too early or too late"""
    x, y = g.word("bx") / 256, g.word("by") / 256
    if g["state"] > 3: return 16 * (g["frames"] >> 2 & 1)              # its name is AAA
    more = [*config.more_balls(g.m, LABELS).values()]
    if g["rail"] and not more: return 0
    if g["state"] or x > 115 and y > 228: return 2 if g["charge"] < 16 + 4 * g["ball_no"] - 2 and not g["state"] else 0
    for i in (0, 1): held[i] = max(0, held[i] - 1) or (12 if config.flip_now([(x, y)] * (not g["rail"]) + more, i) and random.random() < .2 else 0)
    return 4 * (held[0] > 0) + 8 * (held[1] > 0)


def main(script, *rest):
    g = Live(); [f.unlink() for f in OUT.glob("0*.png")]; log = []; bad = good = 0; rgb = {}; off = []; since = 0; gaps = {}; seen_shades = {}; held = [0, 0]; random.seed(int(os.environ.get("SEED", 1)))
    title = script == "title"
    if not title: g.start()
    if "QUIET" in os.environ: g.poke("quiet", 1)            # no music
    if "GOALS" in os.environ: g.done(int(os.environ["GOALS"]))
    if script in ("robot", "title"): todo = [0 if title else None] * int(rest[0]); rest = rest[1:]
    else: todo = [sum(KEYS[k] for k in keys) for keys, count in re.findall(r"([A-Z.]+)(\d+)", script) for _ in range(int(count))]
    every = int(rest[0]) if rest else 9; before = None; late = False; poses = (0, 0)
    try:
        lamps = []; shades = []
        for n, joy in enumerate(todo, 1):
            v = g["v_i"], g["v_j"]; g.frame(robot(g, held) if joy is None else joy); spot = g.word("bx") / 256, g.word("by") / 256
            since += 1; shades = shades[-2:] + [config.shade(g["level"], g["frames"])]; lamps = lamps[-7:] + [tuple(g.m[LABELS["lamp_col"]:LABELS["lamp_col"] + len(config.LAMPS)])]
            if v != before: gaps[since] = gaps.get(since, 0) + 1; since = 0; before = v
            log.append((*v, *spot, g["pose"], g["lost"], g.word("cam_i")))
            late, was_late = g.in_picture(), late; poses, old = (g["pose"], g.m[LABELS["pose"] + 1]), poses
            if n % every or n < 8 or v[0] == 255 or late: continue
            burning = (g["tilted"] or g["state"] == 2) and v == (config.ALONG - 1, 3); eyes = mkcrt.eyes() if burning else []
            if (g["state"] == TITLE) != title or len(set(shades)) > 1: continue        # (they are changing)
            seen_shades[shades[0]] = seen_shades.get(shades[0], 0) + 1
            im = g.picture(f"{n:05d}"); im = im[-221:-37] if len(im) == 272 else im[-208:-24]; im = im[:, 32:352]; big = g["omen"] >= 25 or g["logo_on"]; want = expected(*v, None if title or big else (g["pose"], g.m[LABELS["pose"] + 1]), g["jolt"], lamps[-1]); want[want == FLOOR], want[want == LIGHT] = shades[0]; ok = ~changing(v[0] * config.ASIDE + v[1], lamps, lamps[-1]); codes = im.astype(int) @ (65536, 256, 1)
            behind = any(g.m[LABELS["last_pose"] + k] != shown_of[poses[k % 2]] for k in range(4 if v[0] < config.pairs()[1][2] else 2))
            if (was_late or behind) and not (title or big): ok &= expected(*v, old, g["jolt"], lamps[-1]) == expected(*v, poses, g["jolt"], lamps[-1])       # the flippers are drawn one frame later then
            if title: ok[28:76, 14:306] = ok[92:120, 60:260] = False    # its name
            if big and not title: ok[33:79, 34:286] = False                   # the name of Ragnarok
            for k in eyes: ok[k // 40 * 8:k // 40 * 8 + 8, k % 40 * 8:k % 40 * 8 + 16] = False
            if g["ball_on"] and not big:
                x, y = g.word("sx") - 24, g["push"] - 66; ok[max(0, y - 1):max(0, y + 32), max(0, x - 1):x + 42] = False        # (with its shadow)
                px, py, s = config.seen(*v, *spot, config.BALL + (mkcrt.physics.height(g.word("rs")) if g["rail"] else 0)); off.append((x + 11.5 - px, y + 10 - py))
            wrong = 0; where = []
            for c in range(16):
                here = codes[(want == c) & ok]
                if not len(here): continue
                if c not in rgb: u, k = np.unique(here, return_counts=True); rgb[c] = u[k.argmax()]
                wrong += (here != rgb[c]).sum(); where += np.argwhere((want == c) & ok & (codes != rgb[c])).tolist()
            if wrong: bad += 1; bad < 6 and print(f"frame {n} picture {v} positions {g['pose']} {g.m[LABELS['pose'] + 1]} jolt {g['jolt']}: {wrong} wrong pixels, lines and columns {np.min(where, 0).tolist()} to {np.max(where, 0).tolist()}")
            else: good += 1
        g.read(LABELS["worst"], LABELS["skipped"]); off = np.abs(np.array(off)) if off else np.zeros((1, 2))
        print(f"{good} of {good + bad} pictures right; ball within {off.max(0).round(1).tolist()} pixels of its place; the interrupt ends at line {g['worst']} or earlier, {g['skipped']} frames left out{", the beam won " + str(g["raced"]) + " times" if "raced" in LABELS else ""}; frames between new pictures {dict(sorted(gaps.items())[:6])}; colours of the table {seen_shades}")
    finally: g.close()
    json.dump(log, open(OUT / "log.json", "w")); return log


if __name__ == "__main__": main(*sys.argv[1:])
