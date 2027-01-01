"""Lays everything out in the cartridge.

    mkcrt.py tables   -> build/data.inc, build/sprites.png  (before assembling)
    mkcrt.py link     -> build/pinball.crt                  (after assembling). NTSC=1: build/ntsc/pinball.crt

EasyFlash has 128 chunks of 8 KB: chunk = bank * 2 + (0 for $8000, 1 for $A000).
  0, 2         program       1  boot code + reset vector      3  sprites of the ball      4-6  characters of the near, the middle and the far part
  MAP          4 banks: how near the next surface is at $8000, which way it faces at $A000. 128 x 64 cells in each
  FLIP         3 banks, 4 positions of the lower left flipper each: near at $8000, face at $9000, arm at $A000. 32 x 32 cells, 1 KB each.
               At $B000 the arm of the upper right one, and its near and face are the 3 chunks UP_MAPS. The upper left one uses the same
  PROJ         16 camera places a chunk, for each y on the table: where it is on screen, pixels a unit. 2 x 256 bytes
  VIEW         8 pictures a chunk: 920 characters, the colours of the last 5 rows, where the list of its lamps is (low, high, bank)
  COLOUR       21 pictures a chunk: the colours of the other 18 rows, 6 of them half a page. Two to a byte, see src/draw.s
  SHAPES       the lower flippers, then the upper ones, for each of config.groups x THIRDS aside; 8 a chunk: 2 flippers
               x 4 positions x 2 sprites. The spare byte of each holds its y from the first place of the group
  RAIL         32 camera places a chunk, for each of the 128 points of the bridge: where the ball on it is on screen, pixels a unit
  TITLES       src/title.s: the title screen and the names of the best players
               The lists of the lamps fill what is free: chunk 7, one of their own, and behind the music, the title and boot.s
  MUSIC        32 pages a chunk of 16 frames, 16 bytes each: see music.py

"""
import json, math, pathlib, re, struct, sys
import numpy as np
from PIL import Image
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import config, logo, music, physics, sounds
from config import ALONG, ASIDE, BALL, BUILD, CART, FLIPPER_PLACES, SHOWN, THIRDS, UP_PLACES
from c64color import PALETTE_RGB, linear_to_oklab, palette_oklab, srgb_to_linear

VIEWS = ALONG * ASIDE; BALLS, CHARS, MAP, FLIP, PROJ = 3, 4, 8, 16, 22; PLACES = dict(config.SHAPES)
VIEW = PROJ + -(-ALONG // 16); COLOUR = VIEW + -(-VIEWS // 8); SHAPES = COLOUR + -(-VIEWS // 21); RAIL = SHAPES + -(-3 * sum(PLACES.values()) // 8); LISTS = RAIL + -(-ALONG // 32); MUSIC = LISTS + 1; TITLES = -(-(MUSIC + -(-len(music.build()[0]) // 8192)) // 2) * 2; LAST = TITLES + 1; UP_MAPS = LAST; LAST += 3; assert LAST <= 128, LAST
third = lambda j: min(range(3), key=lambda k: abs(THIRDS[k] - j))
WHITE = 9
MID_BALLS = {13: 0x89, 14: 0x8B, 16: 0x8D, 18: 0x8E, 20: 0x8F}     # under the cartridge there is only room for these sizes of the ball, in the pages that the flippers leave free
SMALL, BIG = 6, 22                                # the ball, pixels across
BLADE = (0, 2, 1)                                 # flippers: black, red rubber, and their own white
TOP_LINE = 66                                     # sprite y of the first line of the picture


LIGHT = [-v / math.dist((0, 0, 0), config.SUN) for v in config.SUN]      # towards it
def shadow_at(d):
    """Where the shadow of a ball of d pixels is, from the ball: the light of the table, seen by the camera as it is tilted on average where the ball looks this big"""
    tilt = [config.camera(i, 3)[3] for i in range(ALONG) for y in range(20, 240, 10) if abs(config.seen(i, 3, 58, y, BALL)[2] * 2 * BALL - d) < 1.5] or [config.camera(ALONG // 2, 3)[3]]; a = sum(tilt) / len(tilt)
    return config.SUN[0] / -config.SUN[2] * d / 2, (math.cos(a) - config.SUN[1] / -config.SUN[2] * math.sin(a)) * d / 2 * config.SQUEEZE, a


def shift(d):
    """How far the shadow's sprite is from the ball's: so far to the right that the end of a long shadow is in it"""
    x, y, _ = shadow_at(d); return round(x + max(0, d * .66 - 11)), round(y)


def ball_sprites():
    """For each size 4 sprites: glint, shade, the ball itself, its shadow. The light comes from the same side as on the table"""
    y, x = np.mgrid[0:21, 0:24]; out = b""; show = []
    for d in range(SMALL, BIG + 1):
        r = d / 2; u, v = (x - 11.5) / r, (y - 10) / (r * config.SQUEEZE); q = np.hypot(u, v); disc = q <= 1
        _, _, a = shadow_at(d); lit = LIGHT[0], LIGHT[1] * math.sin(a) + LIGHT[2] * math.cos(a), LIGHT[2] * math.sin(a) - LIGHT[1] * math.cos(a)       # right, up, towards us
        half = math.sqrt(2 + 2 * lit[2]); glint = np.hypot(u - lit[0] / half, v + lit[1] / half) <= .26 + .5 / d
        shade = disc & (u * lit[0] - v * lit[1] + np.sqrt(np.maximum(0, 1 - q * q)) * lit[2] < .12)
        su, sv = u + (shift(d)[0] - shadow_at(d)[0]) / r, v / math.sin(a); k = math.hypot(*config.SUN[:2]); along = (su * config.SUN[0] - sv * config.SUN[1]) / k; across = (su * config.SUN[1] + sv * config.SUN[0]) / k    # on the floor
        shadow = np.hypot(along * LIGHT[2], across) <= 1
        for a in (glint, shade, disc, shadow): out += np.packbits(a, 1).tobytes() + b"\0"
        im = np.zeros((21, 24, 3), np.uint8) + PALETTE_RGB[6]
        for a, c in ((disc, 15), (shade, 11), (glint, 1)): im[a] = PALETTE_RGB[c]
        show.append(im)
    return out, np.concatenate(show, 1)


def flipper_sprites(name, two, places):
    """-> [group][THIRDS][flipper][position] 128 bytes; x of the sprites / 2 for [flipper][picture], 0 = out of sight; pixels lost; [flipper][place along] how much lower than from the first place of the group; a sheet"""
    pal = palette_oklab()[list(BLADE)]; data = []; xs = [[], []]; lost = 0; show = {}; lefts = {}; groups = config.groups(name); B = config.BELOW; pivot = lambda i, side: config.seen(i, 3, *two[side].pivot, 2)[1]
    fall = [[round(pivot(i, side) - pivot(k, side)) for a, b, k in groups for i in range(a, b + 1)] for side in (0, 1)]; drop = [[f - round(pivot(a, side) - pivot(k, side)) for (a, k), f in zip([(a, k) for a, b, k in groups for i in range(a, b + 1)], fall[side])] for side in (0, 1)]
    ends = lambda n, side: [config.seen(n // ASIDE, n % ASIDE, *(config.mirror(q) if side else q), 2) for f in [two[side]] for q in [f.pivot] + [(f.end(p, f.tip_r)[0], f.end(p)[1]) for p in SHOWN]]
    for g, n in [(g, g[2] * ASIDE + j) for g in groups for j in THIRDS]:
        for side in (0, 1):
            first = round(pivot(g[0], side) - pivot(g[2], side))              # its y is given for the first place of the group
            e = ends(n, side); edge = two[side].base_r * e[0][2]                  # all of it if it fits, else without the round part it turns on: that is in the picture too
            left = max(e[0][0] - edge, max(q[0] for q in e[1:]) - 47) if not side else min(e[0][0] + edge, min(q[0] for q in e[1:]) + 47) - 48
            left = round(left / 2) * 2; lefts[n // ASIDE, third(n % ASIDE), side] = left - e[0][0]
            for pose in SHOWN:
                a = np.asarray(Image.open(BUILD / f"flippers/{name}.{n:03d}.{pose}.png"), np.float32) / 255; a[:B] = a[B + config.HIGH - first:] = 0; a = np.pad(a, ((0, 21), (200, 200), (0, 0)))[:, 200 + left:248 + left].reshape(-1, 24, 2, 4)
                al = a[..., 3].mean(2); lab = linear_to_oklab((srgb_to_linear(a[..., :3] * 255) * a[..., 3:]).sum(2) / np.maximum(a[..., 3:].sum(2), 1e-3)); on = al > .5
                k = ((lab[:, :, None] - pal) ** 2).sum(-1).argmin(-1); code = np.where(on, np.array([1, 3, 2])[k], 0)
                for half in (0, 12):
                    c = code[:, half:half + 12]; rows = np.nonzero((c > 0).any(1))[0]; top = (rows[0] if two[side] is not config.HANGING else max(rows[0], rows[-1] - 20)) if len(rows) else 0; lost += (c[top + 21:] > 0).sum(); c = c[top:top + 21]; c = np.pad(c, ((0, 21 - len(c)), (0, 0)))
                    y = top - B + TOP_LINE + first; y = y if len(rows) and 30 < y < 250 else 255
                    data.append((c.reshape(21, 3, 4) << np.array([6, 4, 2, 0])).sum(-1).astype(np.uint8).tobytes() + bytes([y])); show[n, side, pose, half] = c
    shape_place = [k for a, b, k in groups for i in range(a, b + 1)]
    for n in range(places * ASIDE):
        for side in (0, 1): x = lefts[shape_place[n // ASIDE], third(n % ASIDE), side] + ends(n, side)[0][0] + 24; xs[side].append(round(x / 2) if 2 <= x < 344 else 0)
    im = np.concatenate([np.concatenate([np.concatenate([show[n, s, p, h] for s in (0, 1) for h in (0, 12)], 1) for p in SHOWN], 0) for n in (g[2] * ASIDE + 3 for g in (groups[0], groups[len(groups) // 2], groups[-1]))], 1); lut = np.array([PALETTE_RGB[c] for c in (6, BLADE[0], BLADE[2], BLADE[1])])
    return b"".join(data), xs, lost, drop, lut[im].repeat(2, 1).astype(np.uint8)


def all_flippers():
    """Made once, by "tables" -> build/flippers.npz: {up, low: data, x for the left and the right one}"""
    d = np.load(BUILD / "flippers.npz"); return {n: (d[n].tobytes(), d[n + "_x"], d[n + "_drop"]) for n, _, _ in config.pairs()}
def number(name, i): return next(k for k, (a, b, _) in enumerate(config.groups(name)) if a <= i <= b)          # of the group that sees the flippers from place i
def flipper_at(sets, name, i, j, side, pose):
    """What is on screen: x / 2 of the left sprite, (y, 63 bytes) of both"""
    data, xs, drop = sets[name]; at = (number(name, i) * 3 + third(j)) * 1024 + side * 512 + pose * 128; return int(xs[side][i * ASIDE + j]), [(min(255, data[at + h * 64 + 63] + int(drop[side][i])), data[at + h * 64:at + h * 64 + 63]) for h in (0, 1)]


def rows_of(data):
    """For each shape of the flippers the last pair of bytes that is not empty in any of its 16 sprites"""
    a = np.frombuffer(data, np.uint8).reshape(-1, 16, 64)[:, :, :63].any(1); return [int(np.nonzero(v)[0][-1]) // 2 * 2 for v in a]


def eyes():
    """The characters of Jotun's eyes in the picture where the camera ends when it wakes up, counted from the picture's first"""
    n = (ALONG - 1) * ASIDE + ASIDE // 2; colors = np.load(BUILD / "enc/table.npz")["colors"][n]; at = [config.seen(ALONG - 1, ASIDE // 2, *e)[:2] for e in config.EYES]
    return [k for k in range(240) if colors[k] == WHITE and any(abs(k % 40 * 8 + 4 - x) < 24 and abs(k // 40 * 8 + 4 - y) < 14 for x, y in at)]


def projection(i):
    """The ball's middle is BALL above the table"""
    at = [config.seen(i, 0, 0, y, BALL) for y in range(257)]
    near = [k for k in range(256) if config.seen(i, 0, 0, k, BALL)[2] > 0]
    ys = [max(0, min(255, round(a[1] + TOP_LINE - 10))) if k in near else 255 for k, a in enumerate(at[:256])]; return bytes(ys) + bytes(min(255, round(a[2] * 64)) if k in near else 255 for k, a in enumerate(at[:256]))


# Torment by DamienG, https://damieng.com/zx-origins, as it is
FONT = dict(A="1e36666e66660408", B="fe66666c66666c10", C="7e64606060665e80", D="fc666666666c6810", E="fe62607860625e80", F="fe62607860604080", G="7e62606e666e3408", H="6666667e66666408", I="1818181818181020", J="3e0c0c0c08181020", K="e6666c7c66666408", L="e060606060625e80", M="fed6d6d6d6c6c408",
            N="e6767e6e66666408", O="3e66666666667c00", P="fe66666c60604080", Q="7c666666626c3606", R="fe66666c6c664680", S="7e62603e06467c00", T="7e5a181818181020", U="e266666666667c00", V="e6666666663c1800", W="cec6d6d6d6d6fc00", X="e666663c66666408", Y="e666343c18181020", Z="7e460c1830627e00")
FONT["!"] = "1c18181810001810"
DIGITS = ["3e666e7666667c00", "1838181818181020", "7e46061c30607e00", "7e46041c06467e00", "1c2c6cccfe0c0810", "7e64607e06467c00", "0418306c66667c00", "7e46060c0c181020", "3e66663c66667c00", "7e6666360c0c1820"]


def digits():
    """The last 60 characters of the first band: 27 letters, a block for the plunger's bar, then the digits, each two above each other"""
    out = np.zeros((60, 8), np.uint8)
    for k, f in enumerate(FONT.values()): out[k] = list(bytes.fromhex(f))
    out[27, :7] = 0xFE
    for k, f in enumerate(DIGITS): out[28 + k * 2:30 + k * 2] = np.repeat(list(bytes.fromhex(f)), 2).reshape(2, 8)      # each line twice
    return out


def message(text):
    return [0 if c == " " else config.LETTER + list(FONT).index(c) for part in (text + "/").split("/")[:2] for c in part.ljust(14)]


def rail(i):
    at = [config.seen(i, 0, x, y, z + BALL) for x, y, z in physics.ROAD]
    return bytes(max(0, min(255, round(y + TOP_LINE - 10))) if 0 < s < 4 else 255 for _, y, s in at) + bytes(min(255, round(s * 64)) if s > 0 else 255 for _, _, s in at)


def lamp_list(lamps):
    """Where each group of 6 rows ends, then for each character its place in the group and which lamp it belongs to"""
    return bytes(2 * sum(k < g * 240 for k, *_ in lamps) for g in (1, 2, 3, 4)) + bytes(b for k, n, _ in sorted(lamps) for b in (k % 240, n))


def packed(colors):
    """920 colours -> 23 x 20 bytes: column x low, x + 20 high"""
    c = colors.reshape(23, 40); return (c[:, :20] | c[:, 20:] << 4).astype(np.uint8)


def follow(y):
    """The place along that the camera should be at for a ball at y, in 1/4"""
    return max(0, min((ALONG - 1) * 4, round((212 - y) / 172 * (ALONG - 1) * 4)))


def tables():
    o = []; w = lambda n, v: o.append(sounds.line(n, v)); lohi = lambda n, v: (w(n + "_lo", [x & 255 for x in v]), w(n + "_hi", [x >> 8 & 255 for x in v]))
    sets = {n: flipper_sprites(n, p, k) for n, p, k in config.pairs()}; lost = [v[2] for v in sets.values()]; np.savez(BUILD / "flippers.npz", **{n: np.frombuffer(v[0], np.uint8) for n, v in sets.items()}, **{n + "_x": np.array(v[1]) for n, v in sets.items()}, **{n + "_drop": np.array(v[3]) for n, v in sets.items()}); show = np.concatenate([v[4] for v in sets.values()]); _, balls = ball_sprites(); P = physics
    sheet = np.zeros((show.shape[0] + 21, max(show.shape[1], balls.shape[1]), 3), np.uint8); sheet[:21, :balls.shape[1]] = balls; sheet[21:, :show.shape[1]] = show; Image.fromarray(sheet).resize((sheet.shape[1] * 3, sheet.shape[0] * 3), 0).save(BUILD / "sprites.png")
    ys = sorted(y for _, y in config.BUMPERS)
    for k, v in dict(ALONG=ALONG, ASIDE=ASIDE, BALLS=BALLS, CHARS=CHARS, MAPB=MAP // 2, FLIPB=FLIP // 2, PROJ=PROJ, VIEW=VIEW, UP_MAPS=UP_MAPS, FLIP_X=P.PAIRS[0][0], FLIP_Y=P.PAIRS[0][1], UP_X=P.PAIRS[1][0], UP_Y=P.PAIRS[1][1], HANG_X=P.PAIRS[2][0] & 255, HANG_Y=P.PAIRS[2][1], LOW_PLACES=FLIPPER_PLACES, UP_PLACES=UP_PLACES, EYES=len(eyes()), RAIL=RAIL, TOP_OF_ROAD=P.TOP_OF_ROAD, RAIL_FASTEST=P.RAIL_FASTEST, RAIL_IN=round(256 / P.GAP), MOUTH_X=round(config.MOUTH_AT[0] * 256), MOUTH_Y=round(config.MOUTH_AT[1] * 256), IN_LEFT=config.BRIDGE_IN[0], IN_RIGHT=config.BRIDGE_IN[1], IN_Y=config.BRIDGE_IN[2], MIDDLE=config.MIDDLE, MOUTH_LINE=int(config.TOP + BALL),
                     MUSIC=MUSIC, PART_1=config.PARTS[1], PART_2=config.PARTS[2], SHAPE_1=3 * (PLACES["low"] + number("up", config.PARTS[1])), SHAPE_2=3 * (PLACES["low"] + number("up", config.PARTS[2])), SHAPES=SHAPES, COLOUR=COLOUR, MID_BALLS=len(MID_BALLS), **{f"MID_SIZE_{k}": d - SMALL for k, d in enumerate(MID_BALLS)}, **{f"MID_PAGE_{k}": p - 0x80 for k, p in enumerate(MID_BALLS.values())}, TITLES=TITLES, LETTER=config.LETTER, BLOCK=config.LETTER + 27, SOFT_PULL=config.SOFT_PULL, WEAKEST=config.WEAKEST, EACH=config.EACH, LAMPS=len(config.LAMPS), TARGETS=len(config.targets()), BEHINDS=len(config.BEHIND),
                     **{"M_" + k: n for n, k in enumerate(config.MESSAGES)}, POSES=config.POSES, GRAVITY=P.GRAVITY, SOFT=P.SOFT, FASTEST=P.FASTEST,
                     FLIP_BOUNCE=P.FLIP_BOUNCE, START_X=round(config.START[0] * 256), START_Y=round(config.START[1] * 256), MIRROR=2 * config.MIDDLE - 1, LAVA=252, OMEN=config.OMEN, FURY=config.FURY, LETTER_EACH=config.LETTER_EACH, ROAR_AT=config.ROAR_AT, BUMPER_Y1=ys[0] + ys[1] >> 1, BUMPER_Y2=ys[1] + ys[2] >> 1, BLADE_1=BLADE[0], BLADE_2=BLADE[1], BLADE_OWN=BLADE[2], BALL_PAGES=BIG - SMALL + 1).items(): o.append(f"{k} = {v}")
    o += [f".define SHADE_LIST_{k + 1} " + ", ".join(str(s[k]) for s in config.SHADES) for k in (0, 1)]; o.append('.segment "RODATA"\n.align 256')
    sq = [i * i // 4 for i in range(512)]; ms = [(i - 255) ** 2 // 4 for i in range(512)]; lohi("sq", sq[:512]); lohi("ms", ms)
    w("cam_of", [follow(y) for y in range(256)])
    w("aside_of", [max(0, min((ASIDE - 1) * 32, round((x - 28) / 72 * (ASIDE - 1) * 32))) for x in range(136)])
    size = [max(SMALL, min(BIG, round(2 * BALL * s / 64))) - SMALL for s in range(256)]; w("size_of", size)
    w("nx_abs", [abs(v) for v in P.NX]); w("ny_abs", [abs(v) for v in P.NY]); w("nx_neg", [255 * (v < 0) for v in P.NX]); w("ny_neg", [255 * (v < 0) for v in P.NY])
    w("bounce", P.BOUNCE); lohi("kick", P.KICK); lohi("from", [f if k else 32767 for f, k in zip(P.KICK_FROM, P.KICK)])
    lohi("place", [i * ASIDE for i in range(ALONG)]); w("cam_x", [config.camera(0, j)[0] for j in range(ASIDE)]); [w(f"{n}_x{side}", sets[n][1][k]) for n in sets for k, side in enumerate("lr")]; w("third_of", [third(j) for j in range(ASIDE)]); w("eye_at", eyes())
    for n, at in (("road_x", 0), ("road_y", 1)): lohi(n, [round(p[at] * 256) for p in P.ROAD] + [round(P.ROAD[-1][at] * 256)])
    w("flip_bank", [(FLIP + 2 * k) // 2 for k in range(3)] + [(UP_MAPS + k) // 2 for k in range(3)]); w("flip_page", [0x80] * 3 + [0xA0 if UP_MAPS + k & 1 else 0x80 for k in range(3)])       # near, for 4 positions each: of the lower ones, of the upper
    w("slope", P.SLOPE); w("lamp_off", [8 + l[1] for l in config.LAMPS]); w("lamp_lit", [8 + l[2] for l in config.LAMPS]); [w("behind_" + n, [b[k] for b in config.BEHIND]) for k, n in enumerate(("x0", "x1", "y0", "y1"))]; [w("target_" + n, [round(b[k]) for b in config.targets()]) for k, n in enumerate(("x0", "x1", "y0", "y1"))]; w("rows_of", rows_of(sets["low"][0] + sets["up"][0]))
    texts = [message(t) for t in config.MESSAGES.values()]; o.append("text_lo: .lobytes " + ", ".join(f"text_{n}" for n in range(len(texts)))); o.append("text_hi: .hibytes " + ", ".join(f"text_{n}" for n in range(len(texts)))); [w(f"text_{n}", t) for n, t in enumerate(texts)]
    first = []; bars = []; again = []; songs = music.build()[1]
    for order, _, back in songs.values(): first.append(len(bars)); again.append(len(bars) + back); bars += order + [255]
    [o.append(f"SONG_{n} = {k}") for k, n in enumerate(songs)]; at = len(o); w("song_first", first); w("song_again", again); w("song_pages", [t for _, t, _ in songs.values()]); w("song_bars", bars); (BUILD / "songs.inc").write_text("\n".join(o[at:]) + "\n"); del o[at:]            # these lie behind music.s, there is room
    [w("shade_" + n, [shift(d)[k] for d in range(SMALL, BIG + 1)]) for k, n in enumerate("xy")]
    w("shown_of", [min(range(4), key=lambda k: (abs(SHOWN[k] - p), -k)) for p in range(config.POSES)])
    wave = lambda top, start: [round(top * 128 * (1 - math.cos((k / 256 + start) * 2 * math.pi))) for k in range(256)]
    low = dict(shape_up=[3 * (PLACES["low"] + number("up", i)) for i in range(UP_PLACES)], shape_low=[3 * number("low", i) for i in range(FLIPPER_PLACES)], drop_0=sets["up"][3][0], drop_1=sets["up"][3][1], drop_2=sets["low"][3][0],
               ball_mid=[(MID_BALLS[min(MID_BALLS, key=lambda m: (abs(m - d), m))] - 0x80) * 4 for d in range(SMALL, BIG + 1)]); at = 0; assert sets["low"][3][0] == sets["low"][3][1]
    for n, v in low.items(): o.append(f"{n} = LOW_AT + {at}"); at += len(v)
    assert at < 256; o += ["LOW_AT = $0700", f"LOW_SIZE = {at}"]                    # copied there once, by title_boot
    o += sounds.memory(); main, o = o, []; title, word, made = logo.sprites(); w("low_tables", sum(map(list, low.values()), [])); w("logo", title + b"".join(made)); w("word", word + bytes(len(title) - len(word))); lohi("sail_i", wave(ALONG - 1, .1)); lohi("sail_j", wave(ASIDE - 1, .6)); w("text_best", message("FIRE OR SPACE/RECORD BY")); w("text_music", message("M OR STICK UP/MUSIC IS ON")); w("text_name", message("WELL PLAYED!/YOUR NAME")); o += sounds.source(); w("text_power", message("POWER")[:14]); w("first_names", [list(FONT).index(c) for c in "ODITHOLOK"])
    (BUILD / "title.inc").write_text("\n".join(o) + "\n"); o = main
    (BUILD / "data.inc").write_text("\n".join(o) + '\n.segment "CODE"\n'); print(f"{LAST} of 128 chunks; pixels of the flippers that do not fit in their sprites: {lost}; {len(eyes())} characters of eyes")


def link():
    rom = [bytearray(b"\xff" * 8192) for _ in range(128)]; prog = (CART / "main.bin").read_bytes(); boot = (BUILD / "boot.bin").read_bytes(); d = np.load(BUILD / "enc/table.npz"); m = physics.table.maps()
    assert len(boot) == 8192 and not boot[1024:8186].strip(b"\xff")               # the code that starts it, and the vectors
    chars = d["charset"].copy(); chars[:, 0, config.LETTER:] = digits(); lit = json.loads((BUILD / "enc/lamps.json").read_text())
    def put(chunk, at, b): assert at + len(b) <= 8192; rom[chunk][at:at + len(b)] = bytes(b)
    put(0, 0, prog[:8192]); put(1, 0, boot); put(2, 0, prog[8192:]); put(TITLES, 0, (CART / "title.bin").read_bytes()); put(BALLS, 0, ball_sprites()[0]); put(CHARS, 0, chars[0].tobytes()); put(CHARS + 1, 0, chars[1].tobytes()); put(CHARS + 2, 0, chars[2].tobytes())
    for b in range(4): put(MAP + 2 * b, 0, m["near"][b * 64:b * 64 + 64].tobytes()); put(MAP + 2 * b + 1, 0, m["face"][b * 64:b * 64 + 64].tobytes())
    for p in range(config.POSES): c, k = FLIP + p // 4 * 2, p % 4 * 1024; put(c, k, m["low_near"][p].tobytes()); put(c, 4096 + k, m["low_face"][p].tobytes()); put(c + 1, k, m["low_arm"][p].tobytes()); put(c + 1, 4096 + k, m["up_arm"][p].tobytes()); put(UP_MAPS + p // 4, k, m["up_near"][p].tobytes()); put(UP_MAPS + p // 4, 4096 + k, m["up_face"][p].tobytes())
    for i in range(ALONG): put(PROJ + i // 16, i % 16 * 512, projection(i)); put(RAIL + i // 32, i % 32 * 256, rail(i))
    tunes = music.build()[0]; title = (CART / "title.bin").read_bytes(); room = [[7, 0, 8192], [LISTS, 0, 8192], [MUSIC + len(tunes) // 8192, len(tunes) % 8192, 8192], [TITLES, len(title), 8192], [1, 1024, 8186], *([k, 0, 8192] for k in range(MUSIC + len(tunes) // 8192 + 1, TITLES))]; there = {}      # chunk, from, to
    for v in sorted(range(VIEWS), key=lambda v: -len(lit[v])):                   # the lists of the lamps; the same one only once
        b = lamp_list(lit[v])
        if b not in there: slot = next(r for r in room if r[1] + len(b) <= r[2]); there[b] = tuple(slot[:2]); put(*there[b], b); slot[1] += len(b)
        chunk, at = there[b]; c = packed(d["colors"][v]); put(VIEW + v // 8, v % 8 * 1024, d["screens"][v].tobytes() + c[18:].tobytes() + struct.pack("<HB", (0xA000 if chunk & 1 else 0x8000) + at, chunk // 2))
        for g in range(3): h = v % 21 * 3 + g; put(COLOUR + v // 21, h // 2 * 256 + h % 2 * 120, c[g * 6:g * 6 + 6].tobytes())
    sets = all_flippers(); shapes = sets["low"][0] + sets["up"][0]; [put(SHAPES + k // 8192, 0, shapes[k:k + 8192]) for k in range(0, len(shapes), 8192)]
    print("bytes left for lists of lamps:", sum(r[2] - r[1] for r in room))
    [put(MUSIC + k // 8192, 0, tunes[k:k + 8192]) for k in range(0, len(tunes), 8192)]
    out = b"C64 CARTRIDGE   " + struct.pack(">IHHBB6x", 0x40, 0x100, 32, 1, 0) + b"JOTUN PINBALL".ljust(32, b"\0")
    for i, c in enumerate(rom):
        if c.count(0xff) != 8192: out += b"CHIP" + struct.pack(">IHHHH", 0x2010, 2, i // 2, 0xA000 if i & 1 else 0x8000, 0x2000) + bytes(c)
    (CART / "pinball.crt").write_bytes(out); np.save(CART / "rom.npy", np.frombuffer(b"".join(map(bytes, rom)), np.uint8))
    ends = {n: int(e, 16) + 1 for n, e in re.findall(r"^(CODE|RODATA|INIT) +\w+ +(\w+)", (CART / "main.map").read_text(), re.M)}
    print(f"pinball.crt {len(out) // 1024} KB. Bytes free: {-ends['CODE'] % 256} in CODE before the tables move a page, {0x4000 - ends['RODATA']} behind them, {0x43F0 - ends['INIT']} in INIT")


if __name__ == "__main__": {"tables": tables, "link": link}[sys.argv[1]]()
