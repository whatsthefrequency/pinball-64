"""Lays everything out in the cartridge.

    mkcrt.py tables   -> build/data.inc, build/sprites.png  (before assembling)
    mkcrt.py link     -> build/pinball.crt                  (after assembling). NTSC=1: build/ntsc/pinball.crt

EasyFlash has 128 chunks of 8 KB: chunk = bank * 2 + (0 for $8000, 1 for $A000).
  0, 2         program       1  boot code + reset vector      3  sprites of the ball      4, 5  characters of the near and the far half
  MAP          4 banks: how near the next surface is at $8000, which way it faces at $A000. 128 x 64 cells in each
  FLIP         3 banks, 4 positions of the left flipper each: near at $8000, face at $9000, arm at $A000. 32 x 32 cells, 1 KB each
  PROJ         16 camera places a chunk, for each y on the table: where it is on screen, pixels a unit. 2 x 256 bytes
  VIEW         4 pictures a chunk: characters, 1024 further their colours. 6 rows a page
  LOW, UP      the lower and the upper flippers, for each place along x THIRDS aside; 8 a chunk: 2 flippers x 4 positions
               x 2 sprites. The spare byte of each holds its y
  RAIL         32 camera places a chunk, for each of the 128 points of the bridge: where the ball on it is on screen, pixels a unit
  TITLES       src/title.s: the title screen and the names of the best players
  MUSIC        32 pages a chunk of 16 frames, 16 bytes each: see music.py

A picture's lamps are in the spare bytes of its pages: up to 56 places from 200 in page 3, the number of the lamp at the same
place in page 7. They are sorted by groups of 6 rows, which begin at the 5 bytes from 240 in page 0.
"""
import json, math, struct, sys, pathlib
import numpy as np
from PIL import Image
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import config, logo, music, physics
from config import ALONG, ASIDE, BALL, BUILD, CART, FLIPPER_PLACES, SHOWN, THIRDS, UP_PLACES
from c64color import PALETTE_RGB, linear_to_oklab, palette_oklab, srgb_to_linear

VIEWS = ALONG * ASIDE; BALLS, CHARS, MAP, FLIP, PROJ = 3, 4, 6, 14, 20
VIEW = PROJ + -(-ALONG // 16); LOW = VIEW + -(-VIEWS // 4); UP = LOW + -(-FLIPPER_PLACES * 3 // 8); RAIL = UP + -(-UP_PLACES * 3 // 8); MUSIC = RAIL + 2; TITLES = -(-(MUSIC + -(-len(music.build()[0]) // 8192)) // 2) * 2; LAST = TITLES + 1
third = lambda j: min(range(3), key=lambda k: abs(THIRDS[k] - j))
SMALL, BIG = 6, 22                                # the ball, pixels across
BLADE = (0, 2, 1)                                 # flippers: black, red rubber, and their own white
TOP_LINE = 66                                     # sprite y of the first line of the picture
DIGITS = ["111101101101111", "010110010010111", "111001111100111", "111001011001111", "101101111001001", "111100111001111", "111100111101111", "111001001010010", "111101111101111", "111101111001111"]


def ball_sprites():
    """For each size 4 sprites: glint, shade, the ball itself, its shadow"""
    y, x = np.mgrid[0:21, 0:24]; out = b""; show = []
    for d in range(SMALL, BIG + 1):
        r = d / 2; u, v = (x - 11.5) / r, (y - 10) / (r * config.SQUEEZE); q = np.hypot(u, v); disc = q <= 1
        glint = np.hypot(u + .35, v + .4) <= .26 + .5 / d; shade = disc & (np.hypot(u + .28, v + .34) > .98); shadow = np.hypot(u, v / .62) <= 1
        for a in (glint, shade, disc, shadow): out += np.packbits(a, 1).tobytes() + b"\0"
        im = np.zeros((21, 24, 3), np.uint8) + PALETTE_RGB[6]
        for a, c in ((disc, 15), (shade, 11), (glint, 1)): im[a] = PALETTE_RGB[c]
        show.append(im)
    return out, np.concatenate(show, 1)


def flipper_sprites(name, pivot, places):
    """-> [place along][THIRDS][flipper][position] 128 bytes; x of the sprites / 2 for [flipper][picture], 0 = out of sight; pixels lost; a sheet"""
    pal = palette_oklab()[list(BLADE)]; data = []; xs = [[], []]; lost = 0; show = {}; lefts = {}
    ends = lambda n, side: [config.seen(n // ASIDE, n % ASIDE, *(config.mirror(q) if side else q), 2) for q in [pivot] + [(pivot[0] + (config.LONG + config.TIP_R) * math.cos(config.angle(p)), pivot[1] + config.LONG * math.sin(config.angle(p))) for p in SHOWN]]
    for n in [i * ASIDE + j for i in range(places) for j in THIRDS]:
        for side in (0, 1):
            e = ends(n, side); edge = config.BASE_R * e[0][2]                  # all of it if it fits, else without the round part it turns on: that is in the picture too
            left = max(e[0][0] - edge, max(q[0] for q in e[1:]) - 47) if not side else min(e[0][0] + edge, min(q[0] for q in e[1:]) + 47) - 48
            left = round(left / 2) * 2; lefts[n // ASIDE, third(n % ASIDE), side] = left - e[0][0]
            for pose in SHOWN:
                a = np.asarray(Image.open(BUILD / f"flippers/{name}.{n:03d}.{pose}.png"), np.float32) / 255; a = np.pad(a, ((40, 60), (200, 200), (0, 0)))[:, 200 + left:248 + left].reshape(-1, 24, 2, 4)
                al = a[..., 3].mean(2); lab = linear_to_oklab((srgb_to_linear(a[..., :3] * 255) * a[..., 3:]).sum(2) / np.maximum(a[..., 3:].sum(2), 1e-3)); on = al > .5
                k = ((lab[:, :, None] - pal) ** 2).sum(-1).argmin(-1); code = np.where(on, np.array([1, 3, 2])[k], 0)
                for half in (0, 12):
                    c = code[:, half:half + 12]; rows = np.nonzero((c > 0).any(1))[0]; top = rows[0] if len(rows) else 0; lost += (c[top + 21:] > 0).sum(); c = c[top:top + 21]; c = np.pad(c, ((0, 21 - len(c)), (0, 0)))
                    y = top - 40 + TOP_LINE; y = y if len(rows) and 30 < y < 250 else 255
                    data.append((c.reshape(21, 3, 4) << np.array([6, 4, 2, 0])).sum(-1).astype(np.uint8).tobytes() + bytes([y])); show[n, side, pose, half] = c
    for n in range(places * ASIDE):
        for side in (0, 1): x = lefts[n // ASIDE, third(n % ASIDE), side] + ends(n, side)[0][0] + 24; xs[side].append(round(x / 2) if 2 <= x < 344 else 0)
    im = np.concatenate([np.concatenate([np.concatenate([show[n, s, p, h] for s in (0, 1) for h in (0, 12)], 1) for p in SHOWN], 0) for n in (3, places // 2 * ASIDE + 3, (places - 1) * ASIDE + 3)], 1); lut = np.array([PALETTE_RGB[c] for c in (6, BLADE[0], BLADE[2], BLADE[1])])
    return b"".join(data), xs, lost, lut[im].repeat(2, 1).astype(np.uint8)


def all_flippers():
    """Made once, by "tables" -> build/flippers.npz: {up, low: data, x for the left and the right one}"""
    d = np.load(BUILD / "flippers.npz"); return {n: (d[n].tobytes(), d[n + "_x"]) for n, _, _ in config.pairs()}


def rows_of(data):
    """For each shape of the upper flippers the last pair of bytes that is not empty in any of its 16 sprites"""
    a = np.frombuffer(data, np.uint8).reshape(-1, 16, 64)[:, :, :63].any(1); return [int(np.nonzero(v)[0][-1]) // 2 * 2 for v in a]


def eyes():
    """The characters of Jotun's eyes in the picture where the camera ends when it wakes up, counted from the picture's first"""
    n = (ALONG - 1) * ASIDE + ASIDE // 2; colors = np.load(BUILD / "enc/table.npz")["colors"][n]; at = [config.seen(ALONG - 1, ASIDE // 2, *e)[:2] for e in config.EYES]
    return [k for k in range(240) if colors[k] & 7 == 1 and any(abs(k % 40 * 8 + 4 - x) < 24 and abs(k // 40 * 8 + 4 - y) < 14 for x, y in at)]


def projection(i):
    """The ball's middle is BALL above the table"""
    at = [config.seen(i, 0, 0, y, BALL) for y in range(257)]
    near = [k for k in range(256) if config.seen(i, 0, 0, k, BALL)[2] > 0]
    ys = [max(0, min(255, round(a[1] + TOP_LINE - 10))) if k in near else 255 for k, a in enumerate(at[:256])]; return bytes(ys) + bytes(min(255, round(a[2] * 64)) if k in near else 255 for k, a in enumerate(at[:256]))


FONT = dict(A="0e1b1b1f1b1b1b", B="1e1b1b1e1b1b1e", C="0f18181818180f", D="1e1b1b1b1b1b1e", E="1f18181e18181f", F="1f18181e181818", G="0f18181b1b1b0f", H="1b1b1b1f1b1b1b", I="1e0c0c0c0c0c1e", J="03030303031b0e", K="1b1b1e1c1e1b1b", L="1818181818181f", M="333f3f33333333", N="1b1f1f1f1b1b1b",
            O="0e1b1b1b1b1b0e", P="1e1b1b1e181818", Q="0e1b1b1b1b1e0d", R="1e1b1b1e1e1b1b", S="0f18180e03031e", T="1f0e0e0e0e0e0e", U="1b1b1b1b1b1b0e", V="1b1b1b1b1b0e04", W="333333333f3f33", X="1b1b0e040e1b1b", Y="1b1b1b0e0c0c0c", Z="1f03060c18181f")
FONT["!"] = "0c0c0c0c0c000c"


def digits():
    """The last 60 characters of the first band: 27 letters, one spare, then the digits, each two above each other"""
    out = np.zeros((60, 8), np.uint8)
    for k, f in enumerate(FONT.values()): out[k, :7] = [b << (1 if b < 32 else 2) & 255 for b in bytes.fromhex(f)]
    for k, d in enumerate(DIGITS):
        g = np.zeros((16, 8), np.uint8)
        for i, bit in enumerate(d):
            if bit == "1": y, x = divmod(i, 3); g[1 + round(y * 2.8):1 + round((y + 1) * 2.8), 1 + x * 2:3 + x * 2] = 1
        out[28 + k * 2:30 + k * 2] = np.packbits(g, 1).reshape(2, 8)
    return out


def message(text):
    return [0 if c == " " else config.LETTER + list(FONT).index(c) for part in (text + "/").split("/")[:2] for c in part.ljust(14)]


def rail(i):
    at = [config.seen(i, 0, x, y, z + BALL) for x, y, z in physics.ROAD]
    return bytes(max(0, min(255, round(y + TOP_LINE - 10))) if 0 < s < 4 else 255 for _, y, s in at) + bytes(min(255, round(s * 64)) if s > 0 else 255 for _, _, s in at)


def lamp_bytes(cells):
    """-> spare bytes of page 0, 3 and 7 of a picture with these lamps"""
    starts = [200 + sum(c[0] < g * 240 for c in cells) & 255 for g in range(5)]; return bytes(starts), bytes(c[0] % 240 for c in cells), bytes(c[1] for c in cells)


def follow(y):
    """The place along that the camera should be at for a ball at y, in 1/4"""
    return max(0, min((ALONG - 1) * 4, round((212 - y) / 172 * (ALONG - 1) * 4)))


def tables():
    o = []; w = lambda n, v: o.append(f"{n}: .byte " + ", ".join(str(int(x) & 255) for x in v)); lohi = lambda n, v: (w(n + "_lo", [x & 255 for x in v]), w(n + "_hi", [x >> 8 & 255 for x in v]))
    sets = {n: flipper_sprites(n, p, k) for n, p, k in config.pairs()}; lost = [v[2] for v in sets.values()]; np.savez(BUILD / "flippers.npz", **{n: np.frombuffer(v[0], np.uint8) for n, v in sets.items()}, **{n + "_x": np.array(v[1]) for n, v in sets.items()}); show = np.concatenate([v[3] for v in sets.values()]); _, balls = ball_sprites(); P = physics
    sheet = np.zeros((show.shape[0] + 21, max(show.shape[1], balls.shape[1]), 3), np.uint8); sheet[:21, :balls.shape[1]] = balls; sheet[21:, :show.shape[1]] = show; Image.fromarray(sheet).resize((sheet.shape[1] * 3, sheet.shape[0] * 3), 0).save(BUILD / "sprites.png")
    for k, v in dict(ALONG=ALONG, ASIDE=ASIDE, BALLS=BALLS, CHARS=CHARS, MAPB=MAP // 2, FLIPB=FLIP // 2, PROJ=PROJ, VIEW=VIEW, LOW=LOW, UP=UP, FLIP_X=P.FX, FLIP_Y=P.FY, UP_X=P.UX, UP_Y=P.UY, LOW_PLACES=FLIPPER_PLACES, UP_PLACES=UP_PLACES, EYES=len(eyes()), RAIL=RAIL, HALF=config.HALF, TOP_OF_ROAD=P.TOP_OF_ROAD, RAIL_FASTEST=P.RAIL_FASTEST, RAIL_IN=round(256 / P.GAP), MOUTH_X=round(config.MOUTH_AT[0] * 256), MOUTH_Y=round(config.MOUTH_AT[1] * 256), IN_LEFT=config.BRIDGE_IN[0], IN_RIGHT=config.BRIDGE_IN[1], IN_Y=config.BRIDGE_IN[2], MIDDLE=config.MIDDLE, MOUTH_LINE=int(config.TOP + BALL),
                     MUSIC=MUSIC, TITLES=TITLES, LETTER=config.LETTER, LAMPS=len(config.LAMPS), TARGETS=len(config.targets()), BEHINDS=len(config.BEHIND),
                     **{"M_" + k: n for n, k in enumerate(config.MESSAGES)}, POSES=config.POSES, GRAVITY=P.GRAVITY, SOFT=P.SOFT, FASTEST=P.FASTEST,
                     FLIP_BOUNCE=P.FLIP_BOUNCE, START_X=round(config.START[0] * 256), START_Y=round(config.START[1] * 256), MIRROR=2 * config.MIDDLE - 1, LAVA=252, SHARED_1=config.SHARED[1], SHARED_2=config.SHARED[2], BLADE_1=BLADE[0], BLADE_2=BLADE[1], BLADE_OWN=BLADE[2], BALL_PAGES=BIG - SMALL + 1).items(): o.append(f"{k} = {v}")
    o.append('.segment "RODATA"\n.align 256')
    sq = [i * i // 4 for i in range(512)]; ms = [(i - 255) ** 2 // 4 for i in range(512)]; lohi("sq", sq[:512]); lohi("ms", ms)
    w("cam_of", [follow(y) for y in range(256)])
    w("aside_of", [max(0, min((ASIDE - 1) * 32, round((x - 28) / 72 * (ASIDE - 1) * 32))) for x in range(136)])
    size = [max(SMALL, min(BIG, round(2 * BALL * s / 64))) - SMALL for s in range(256)]; w("size_of", size)
    w("nx_abs", [abs(v) for v in P.NX]); w("ny_abs", [abs(v) for v in P.NY]); w("nx_neg", [255 * (v < 0) for v in P.NX]); w("ny_neg", [255 * (v < 0) for v in P.NY])
    w("bounce", P.BOUNCE); lohi("kick", P.KICK); lohi("from", [f if k else 32767 for f, k in zip(P.KICK_FROM, P.KICK)])
    lohi("place", [i * ASIDE for i in range(ALONG)]); w("cam_x", [config.camera(0, j)[0] for j in range(ASIDE)]); [w(f"{n}_x{side}", sets[n][1][k]) for n in sets for k, side in enumerate("lr")]; w("third_of", [third(j) for j in range(ASIDE)]); w("eye_at", eyes())
    for n, at in (("road_x", 0), ("road_y", 1)): lohi(n, [round(p[at] * 256) for p in P.ROAD] + [round(P.ROAD[-1][at] * 256)])
    w("slope", P.SLOPE); w("lamp_off", [8 + l[1] for l in config.LAMPS]); w("lamp_lit", [8 + l[2] for l in config.LAMPS]); [w("behind_" + n, [b[k] for b in config.BEHIND]) for k, n in enumerate(("x0", "x1", "y0", "y1"))]; [w("target_" + n, [round(b[k]) for b in config.targets()]) for k, n in enumerate(("x0", "x1", "y0", "y1"))]; w("rows_of", rows_of(sets["up"][0]))
    texts = [message(t) for t in config.MESSAGES.values()]; o.append("text_lo: .lobytes " + ", ".join(f"text_{n}" for n in range(len(texts)))); o.append("text_hi: .hibytes " + ", ".join(f"text_{n}" for n in range(len(texts)))); [w(f"text_{n}", t) for n, t in enumerate(texts)]
    first = []; bars = []; again = []; songs = music.build()[1]
    for order, _, back in songs.values(): first.append(len(bars)); again.append(len(bars) + back); bars += order + [255]
    [o.append(f"SONG_{n} = {k}") for k, n in enumerate(songs)]; w("song_first", first); w("song_again", again); w("song_pages", [t for _, t, _ in songs.values()]); w("song_bars", bars)
    w("shade_x", [round(.22 * d) for d in range(SMALL, BIG + 1)]); w("shade_y", [round(.30 * d) for d in range(SMALL, BIG + 1)])
    w("shown_of", [min(range(4), key=lambda k: (abs(SHOWN[k] - p), -k)) for p in range(config.POSES)])
    wave = lambda top, start: [round(top * 128 * (1 - math.cos((k / 256 + start) * 2 * math.pi))) for k in range(256)]
    main, o = o, []; w("logo", logo.sprites()); lohi("sail_i", wave(ALONG - 1, .1)); lohi("sail_j", wave(ASIDE - 1, .6)); w("text_best", message("SPACE TO PLAY/RECORD BY")); w("text_name", message("WELL PLAYED!/YOUR NAME")); w("first_names", [list(FONT).index(c) for c in "ODITHOLOK"])
    (BUILD / "title.inc").write_text("\n".join(o) + "\n"); o = main
    (BUILD / "data.inc").write_text("\n".join(o) + '\n.segment "CODE"\n'); print(f"{LAST} of 128 chunks; pixels of the flippers that do not fit in their sprites: {lost}; {len(eyes())} characters of eyes")


def link():
    rom = [bytearray(b"\xff" * 8192) for _ in range(128)]; prog = (CART / "main.bin").read_bytes(); boot = (BUILD / "boot.bin").read_bytes(); d = np.load(BUILD / "enc/table.npz"); m = physics.table.maps()
    assert len(prog) <= 0x3800 and len(boot) == 8192, (len(prog), len(boot))
    chars = d["charset"].copy(); chars[:, 0, config.LETTER:] = digits(); lit = json.loads((BUILD / "enc/lamps.json").read_text())
    def put(chunk, at, b): assert at + len(b) <= 8192; rom[chunk][at:at + len(b)] = bytes(b)
    put(0, 0, prog[:8192]); put(1, 0, boot); put(2, 0, prog[8192:]); put(TITLES, 0, (CART / "title.bin").read_bytes()); put(BALLS, 0, ball_sprites()[0]); put(CHARS, 0, chars[0].tobytes()); put(CHARS + 1, 0, chars[1].tobytes())
    for b in range(4): put(MAP + 2 * b, 0, m["near"][b * 64:b * 64 + 64].tobytes()); put(MAP + 2 * b + 1, 0, m["face"][b * 64:b * 64 + 64].tobytes())
    for p in range(config.POSES): c, k = FLIP + p // 4 * 2, p % 4 * 1024; put(c, k, m["flip_near"][p].tobytes()); put(c, 4096 + k, m["flip_face"][p].tobytes()); put(c + 1, k, m["flip_arm"][p].tobytes())
    for i in range(ALONG): put(PROJ + i // 16, i % 16 * 512, projection(i)); put(RAIL + i // 32, i % 32 * 256, rail(i))
    for v in range(VIEWS):
        for off, a in ((0, d["screens"][v]), (1024, d["colors"][v])):
            for r in range(23): put(VIEW + v // 4, v % 4 * 2048 + off + r // 6 * 256 + r % 6 * 40, a.reshape(23, 40)[r].tobytes())
        starts, cells, which = lamp_bytes(lit[v]); at = v % 4 * 2048; put(VIEW + v // 4, at + 240, starts); put(VIEW + v // 4, at + 3 * 256 + 200, cells); put(VIEW + v // 4, at + 7 * 256 + 200, which)
    for chunk, (f, _) in zip((UP, LOW), all_flippers().values()):
        for v in range(len(f) // 1024): put(chunk + v // 8, v % 8 * 1024, f[v * 1024:v * 1024 + 1024])
    tunes = music.build()[0]; [put(MUSIC + k // 8192, 0, tunes[k:k + 8192]) for k in range(0, len(tunes), 8192)]
    out = b"C64 CARTRIDGE   " + struct.pack(">IHHBB6x", 0x40, 0x100, 32, 1, 0) + b"JOTUN PINBALL BX3D".ljust(32, b"\0")
    for i, c in enumerate(rom):
        if c.count(0xff) != 8192: out += b"CHIP" + struct.pack(">IHHHH", 0x2010, 2, i // 2, 0xA000 if i & 1 else 0x8000, 0x2000) + bytes(c)
    (CART / "pinball.crt").write_bytes(out); np.save(CART / "rom.npy", np.frombuffer(b"".join(map(bytes, rom)), np.uint8)); print(f"pinball.crt {len(out) // 1024} KB, program {len(prog)} of {0x3800} bytes")


if __name__ == "__main__": {"tables": tables, "link": link}[sys.argv[1]]()
