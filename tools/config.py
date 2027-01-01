"""The table, the camera and the numbers that the renderer, the physics and the game agree on.

Table: x 0..128 from left to right, y 0..256 from the far end to the drain, one unit = one cell of the bounce map.
A real table is 51 x 107 cm, so a unit is 4 mm.
"""
import collections, functools, math, os, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
NTSC = bool(os.environ.get("NTSC")); CART = BUILD / (os.environ["NTSC"] if NTSC and os.environ["NTSC"] != "1" else "ntsc") if NTSC else BUILD / os.environ.get("CART", "")          # NTSC=1: the cartridge for American machines
BALL = 3.6                                        # radius of the ball

# ------------------------------------------------------------------ the table. Everything the ball can hit
LEFT, RIGHT, TOP, CORNER = 3, 125, 4, 44          # the outer wall: round corners at the far end
MIDDLE = 58                                       # of the part between the outer wall and the lane where the ball starts
WALL, BUMPER, SLING, GATE = range(4)              # what it is made of
mirror = lambda p: (2 * MIDDLE - p[0], p[1])
MOUTH = (49, 69)                                  # Jotun's mouth: here the far wall is open, and MOUTH_DEEP further away
MOUTH_DEEP = 4
HAMMER, HAMMER_R = (50, 124), 6.5                 # Thor's hammer on its rock
BUMPERS = [(31, 60), (47, 44), (40, 81)]; BUMPER_R = 7.5
LANE = (74, 98)                                   # the lanes up the sides: from y, to y
APRON = [(LEFT, 214), (46, 245)]
ROAD_X, ROAD_WIDE, FUNNEL = 76, 7, (89, 93)   # the bridge at its beginning: middle, how far its sides are from there, the end of its right side
def island(): return [(ROAD_X + ROAD_WIDE, 90), (100, 90), (100, 62), (88, 50), (ROAD_X - ROAD_WIDE, 62)]     # the rock that carries the bridge, right of it and behind it


def shapes():
    """-> [(points, radius, material, height)]: 1 point = a disc, 2 = a bar with round ends, 3 = a triangle with round corners"""
    s = [([(114.5, 62), (114.5, 256)], 1.5, WALL, 5),                   # between the table and the starting lane
         ([(114.5, 61), (126, 47)], 1, GATE, 0),                        # closed when the ball has come through
         ([(120.5, 247)], 6, WALL, 0)]                                  # the plunger, under the ball
    for m in (lambda p: p, mirror):
        s += [([m((14.5, 178)), m((14.5, 201))], 1.4, WALL, 4), ([m((14.5, 201)), m((34.5, 219))], 1.4, WALL, 4),      # down to the flipper
              ([m(APRON[0]), m(APRON[1])], 1.2, WALL, 5), ([m(APRON[1]), m((46, 262))], 1.2, WALL, 0),               # what is lost at the side rolls down here, under the flipper to the hole in the middle
              ([m((27, 172)), m((27, 192)), m((40, 204))], 1.4, SLING, 5),
              ([m((16, LANE[0])), m((16, LANE[1]))], 1.4, WALL, 5)]             # a lane up the side: what falls down it lands on the upper flipper
    s += [([c], BUMPER_R, BUMPER, 8) for c in BUMPERS] + [([HAMMER], HAMMER_R, WALL, 0)]
    a, b = ROAD_X - ROAD_WIDE, ROAD_X + ROAD_WIDE
    s += [([(a - 6, 104), (a, 90)], 1.2, WALL, 5), ([FUNNEL, (b, 88)], 1.2, WALL, 5), ([(a, 90), (a, 62)], 1.2, WALL, 0)]                            # the bridge's left side
    s += [([a, b], 1.2, WALL, 0) for a, b in zip(island(), island()[1:])] + [([(b, 90), (b, 66)], 1.2, WALL, 0)]
    return s


# Three rune stones at each side
STONES = [(x, y + k) for x, y in ((LEFT, 143), (113, 142)) for k in (0, 12, 24)]
STONE_LONG, STONE_DEEP = 11, 2.5

# ------------------------------------------------------------------ the bridge: in at the middle, up, over the lane on the right, and down to the right flipper
BRIDGE = [(76, 92, 0), (76, 77, 4), (76, 68, 8), (79, 59, 11), (88, 52, 13), (100, 50, 13.5), (113, 53, 13.5), (123.5, 63, 13.5), (129, 78, 13.5), (129.5, 100, 13), (129.5, 124, 12), (129.5, 148, 10.5), (127, 163, 10), (117, 171, 9.5), (106, 172.5, 8), (97.5, 176, 5.5), (95.5, 184, 0)]
BRIDGE_IN = (70, 82, 92)                          # caught between these x, above this y


def bridge(n):
    """n + 1 points along it at even distances, its length"""
    p = [spline(i / 600, BRIDGE) for i in range(601)]; run = [0]
    for a, b in zip(p, p[1:]): run.append(run[-1] + math.dist(a, b))
    out = []; k = 0
    for i in range(n + 1):
        want = run[-1] * i / n
        while k < 599 and run[k + 1] < want: k += 1
        f = min(1, (want - run[k]) / (run[k + 1] - run[k])); out.append([u + (v - u) * f for u, v in zip(p[k], p[k + 1])])
    return out, run[-1]


# ------------------------------------------------------------------ the lamps in the floor: outline, colour when it is off and on (0..7, not one of SHARED)
SHIELD, SHIELD_R = (58, 167), 20
polar = lambda c, r, a: (c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a)))
disc = lambda c, r, n=24: [polar(c, r, 360 * i / n) for i in range(n)]
arrow = lambda x, y, w, h: [(x, y - h / 2), (x + w / 2, y + h * .1), (x + w * .24, y + h * .1), (x + w * .24, y + h / 2), (x - w * .24, y + h / 2), (x - w * .24, y + h * .1), (x - w / 2, y + h * .1)]
LAMPS = [([(x + s * 3.5, y), (x + s * 12.5, y - 4.5), (x + s * 12.5, y + 4.5)], 2, 7) for x, y in STONES for s in [1 if x == LEFT else -1]]    # 0-5 the runes
LAMPS += [(arrow(76, y, 8, 9), 2, 7) for y in (121, 110.5, 100)]                              # 6-8 the bridge
LAMPS += [(disc(polar(HAMMER, 13, a), 3.6, 14), 4, 1) for a in (145, 90, 35)]   # 9-11 the hammer
LAMPS += [(arrow(59, 27, 11, 13), 2, 7)]                                                                # 12 the mouth
LAMPS += [(disc(polar(SHIELD, 11, a), 5, 14), 4, 7) for a in (225, 315, 135, 45)]   # 13-16 the shield: runes, bridge, hammer, giant
LAMPS += [(disc((MIDDLE, 233), 5.5, 14), 2, 7)]                                                          # 17 the ball is saved
OFF = [2] * 9 + [4] * 3 + [2] + [4] * 4 + [2]; ON = [3] * 6 + [7] * 3 + [7] * 3 + [7] + [3, 5, 7, 1] + [5]     # runes, bridge, hammer, mouth, shield (runes, bridge, hammer, giant), saved
LAMPS = [(o, off, on) for (o, _, _), off, on in zip(LAMPS, OFF, ON)]

# A left flipper; the right one is its mirror image. rest, up: angles in degrees below level. room: how far above its pivot the map round it starts
class Flipper(collections.namedtuple("Flipper", "pivot long base_r tip_r rest up room")):
    def angle(self, pose): return math.radians(self.rest + (self.up - self.rest) * pose / (POSES - 1))
    def end(self, pose, more=0): a = self.angle(pose); return self.pivot[0] + (self.long + more) * math.cos(a), self.pivot[1] + (self.long + more) * math.sin(a)
LOWER = Flipper((37, 222), 17, 3.0, 1.8, 28, -24, 18)
UPPER = Flipper((5, 123), 18, 2.5, 1.6, 61, -8, 10)        # the upper right one, right under its lane: a soft launch comes to it, and it shoots at the bridge. See shots.py
HANGING = Flipper((3, 104), 18, 2.5, 1.6, 90 - UPPER.up, 90 - UPPER.rest, 8)       # the upper left one hangs along the wall. A full launch rolls past it: it knocks the ball to Thor's hammer or up to the giant.
                                                  # Its angles are those of the other one with x and y swapped, so it needs no maps of its own
POSES, STEPS = 12, 4                              # positions of a flipper; small steps a frame. One position a step
SHOWN = (0, 4, 8, 11)                             # the positions that are drawn
START = (120.5, 237.4)

SUN = (.75, .45, -.75)                            # where the light on everything goes: to the right, away from the player, down. The ball's shadow too

# ------------------------------------------------------------------ the camera
ALONG, ASIDE = 64, 7
WIDE, HIGH, F, SQUEEZE = 320, 184, 300, .9365     # the picture: 23 rows below the score. F: pixels at distance 1. A C64 pixel's width / height
SIDE = 3.0                                        # units between the places sideways
FLIPPER_PLACES, UP_PLACES = 20, 50                # from the first ones along, the lower and the upper flippers can be seen
THIRDS = (1, 3, 5)                                # places aside that the flippers are drawn for: from the ones next to them they look the same


def spline(t, keys):
    t *= len(keys) - 1; i = min(int(t), len(keys) - 2); f = t - i; p = [keys[min(max(i + d, 0), len(keys) - 1)] for d in (-1, 0, 1, 2)]
    return [.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3) for a, b, c, d in zip(*p)]


# from the flippers to the giant: y it looks at, distance to there, degrees down
CAMERA = [(202, 136, 38), (166, 158, 38), (122, 150, 37), (78, 128, 32), (30, 124, 23)]


def camera(i, j):
    """-> place of the camera x, y, z (z up, y as on the table), its tilt in radians"""
    aim, far, down = spline(i / (ALONG - 1), CAMERA); a = math.radians(down)
    return 64 + (j - ASIDE // 2) * SIDE, aim + far * math.cos(a), far * math.sin(a), a


def pairs(): return (("up", (HANGING, UPPER), UP_PLACES), ("low", (LOWER, LOWER), FLIPPER_PLACES))       # left, right (seen in the mirror)
SHAPES = dict(low=7, up=17)                       # so many sets of flippers are drawn: each is used from a few places along, that see it nearly the same
BELOW = 48                                        # they are rendered so many lines above and below the picture too


@functools.cache
def groups(name):
    """Which places along share a set of flippers -> [(first, last, the one it is drawn for)]. None goes over the edge of a part"""
    two, places = next((t, p) for n, t, p in pairs() if n == name); edges = {p for p in PARTS if 0 < p < places}
    def looks(i): return [c for k, f in enumerate(two) for pose in SHOWN for a, b in [(seen(i, 3, *(mirror(q) if k else q), 2)[:2] for q in (f.pivot, f.end(pose, f.tip_r)))] for c in (b[0] - a[0], b[1] - a[1])]
    look = [looks(i) for i in range(places)]; far = lambda a, b: sum((u - v) ** 2 for u, v in zip(look[a], look[b]))
    def one(a, b): return min((sum(far(i, k) for i in range(a, b)), k) for k in range(a, b))
    best = {0: (0, [])}
    for n in range(SHAPES[name]):
        best = {b: min((best[a][0] + c, best[a][1] + [(a, b - 1, k)]) for a in best if a < b and b - a < 12 and not any(a < e < b for e in edges) for c, k in [one(a, b)]) for b in range(1, places + 1) if any(a < b and b - a < 12 and not any(a < e < b for e in edges) for a in best)}
    return best[places][1]


def flip_now(balls, i):
    """Is one of these balls, (x, y), where a player would press flipper i?"""
    return any((208 < y < 236 or near_upper(x, y)) and (x < MIDDLE) == (i == 0) for x, y in balls)
EXTRA = 2                                         # balls besides the one in the zero page, as in multi.s
def more_balls(m, L):
    """Ragnarok's other balls that are out, in the C64's memory m with the labels L -> {number: (x, y), in units}"""
    byte = lambda k, n: m[L["ex_ball"] + EXTRA * n + k]; return {k: tuple(byte(k, n) / 256 + byte(k, n + 1) for n in (0, 2)) for k in range(EXTRA) if m[L["ex_on"] + k]}
def near_upper(x, y): f = HANGING if x < MIDDLE else UPPER; return f.pivot[1] - 6 < y < f.pivot[1] + 15 and not 27 < x < 86          # time to flip


def seen(i, j, x, y, z=0):
    """Where a point is in picture i, j -> x, y in pixels, pixels a unit"""
    cx, cy, cz, a = camera(i, j); ahead, up = cy - y, z - cz
    deep = ahead * math.cos(a) - up * math.sin(a); s = F / deep
    return WIDE / 2 + (x - cx) * s, HIGH / 2 - (up * math.cos(a) + ahead * math.sin(a)) * s * SQUEEZE, s


# Where the ball's middle is when it hits a rune stone, and last the hammer: x from, to, y from, to
def targets():
    face = STONE_DEEP + BALL + 1.4; end = [(-10, 6), (-6, 6), (-6, 10)]; near = HAMMER_R + BALL + 1.4
    return [((LEFT, LEFT + face) if x == LEFT else (x - face, x)) + (y + end[k % 3][0], y + end[k % 3][1]) for k, (x, y) in enumerate(STONES)] + [(HAMMER[0] - near, HAMMER[0] + near, HAMMER[1] - near, HAMMER[1] + near)]


# Where the ball can be behind something that is higher: x from, to, y from, to. There the C64 hides it behind the two light
# colours, so what is behind the ball is drawn in the two dark ones (tools/hidden.py works out which is which, dot by dot)
BEHIND = [(114, 127, 40, 230), (78, 127, 6, 64), (42, 58, 98, 119), (22, 40, 39, 54), (39, 57, 22, 37), (33, 49, 57, 74)]
MOUTH_AT = ((MOUTH[0] + MOUTH[1]) / 2, 14)        # it spits the ball out here
EYES = [(49, -14, 21), (69, -14, 21)]

WEAKEST, EACH = 6536, 21                         # speed of the shortest pull of the plunger, what each frame of it adds. A launch is always the same for the same pull: these numbers are from a search, together with the places of the flippers and the bumpers
SOFT_PULL = 6                                     # the plunger, pulled so many frames of 26 or fewer: a soft launch, green in its bar. More is yellow
LETTER = 196                                      # in the first band, the letters and digits start at this character
LAMP_CELLS = 56                                   # a picture has room for so many characters with lamps
# Next to the score: two lines of 14 letters. The first four say what is still to be done, in the order of the shield's lamps
# Ragnarok begins with its name across the table, 50 frames a second: nothing for 8 frames, its eight letters, a rest, he roars, and the game goes on
LETTER_EACH = 16                                  # frames from one letter to the next
ROAR_AT = 50                                      # so long before the end he roars
OMEN = 8 + 8 * LETTER_EACH + 26 + ROAR_AT; assert OMEN < 256
FURY = 1000 + OMEN // 2                           # then it lasts 40 seconds: this runs from the beginning of the name, 25 a second
MESSAGES = dict(HINT="HIT THE SIX/RUNE STONES", HINT_BRIDGE="SHOOT THE/RAINBOW BRIDGE", HINT_HAMMER="STRIKE THORS/HAMMER", HINT_GIANT="FEED THE GIANT/THE BALL",
                RUNES="ALL RUNES LIT!", CROSSED="BRIDGE CROSSED", BRIDGE="THE BRIDGE/IS YOURS!", THUNDER="THUNDER!", HAMMER="THE HAMMER/IS YOURS!", EATEN="SWALLOWED!", RAGNAROK="RAGNAROK!/FIVE TIMES ALL",
                SAVED="BALL SAVED/SHOOT AGAIN", TILT="T I L T/JOTUN IS AWAKE", OVER="GAME OVER/FIRE OR SPACE", START="HOLD TO LAUNCH/FIRE OR SPACE", GROWL="JOTUN GROWLS/STOP NUDGING", MUSIC_ON="MUSIC ON", MUSIC_OFF="MUSIC OFF")

PARTS = (0, 20, 42, 64)                           # the pictures from each of these places along have characters of their own: in three banks of the VIC. In the first the lower flippers can be seen
part = lambda i: sum(i >= p for p in PARTS[1:-1])
# The floor and the walls: blue and orange. Only in Ragnarok they run through eight others, 16 frames each: ember, fire, bronze, moss, forest, steel, ice, purple
SHADES = [(6, 8)] + [(2, 10), (2, 8), (9, 8), (9, 5), (11, 5), (11, 14), (6, 14), (4, 10)]
def shade(level, frames): return SHADES[0 if level < 4 else 1 + (frames >> 4 & 7)]
SHARED = [0, 6, 8]                                # the three colours of the whole picture: black, blue, orange. Each character has one more


if __name__ == "__main__":
    for i in range(0, ALONG, 4):
        c = camera(i, 3); rows = [y for y in range(-60, 257) if 0 <= seen(i, 3, 64, y)[1] < HIGH]
        print(i, [round(v, 1) for v in c], "sees y", rows[0], "to", rows[-1], "scale", *(round(seen(i, 3, 64, y)[2], 2) for y in (rows[0], rows[-1])), "flipper", round(seen(i, 3, 36, 222)[2], 2), round(seen(i, 3, 64, 215)[1]))
