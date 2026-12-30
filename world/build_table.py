"""Builds the pinball table in Blender and renders it from every place the camera can be.

    Blender -b -P world/build_table.py -- [--part 0/5] [--only 0,140] [--save] [table: without the flippers]

Writes build/frames/table/NNN.png (320 x 184, C64 pixel shape; number = place along x ASIDE + place aside) and, where
they can be seen, build/flippers/up|low.NNN.P.png: only that pair of flippers, in each of the positions that are drawn.

x is to the right, -y towards the player, z up. One unit is a cell of the bounce map, see tools/config.py.
"""
import bmesh, bpy, math, os, random, sys
from mathutils import Matrix, Vector, noise

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.dont_write_bytecode = True
import config
from c64color import PALETTE_RGB
from config import LEFT, RIGHT, TOP, CORNER, BUMPER, SLING, GATE, MIDDLE, disc, polar
OUT = str(config.BUILD)
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = lambda n, d=None: argv[argv.index(n) + 1] if n in argv else d
bpy.ops.wm.read_factory_settings(use_empty=True); scene = bpy.context.scene; random.seed(3)

# (r, g, b in sRGB, 1 = shines by itself: always exactly this colour). Names of C64 colours are exactly those
C64 = dict(zip("black white red cyan purple green blue yellow orange brown pink dark grey lime sky silver".split(), PALETTE_RGB.tolist()))
MATS = {k: (tuple(v / 255 for v in c), 1) for k, c in C64.items()}
LIT = "yellow orange red blue purple green cyan brown silver".split()                                       # these take light and shadow; p_... is the pure colour
MATS |= {"p_" + k: MATS[k] for k in LIT}; MATS |= {k: (tuple(min(1, c * 1.02) for c in MATS[k][0]), 0) for k in LIT}
MATS |= {"g_stone": ((.80, .45, .20), 0), "g_dark": ((.50, .26, .12), 0), "g_pale": ((1, .75, .42), 0), "rock": ((.70, .38, .18), 0), "fire": ((.93, .60, .22), 1), "ice": ((.75, 1, 1), 0)}
lin = lambda c: c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
_mats = {}
def mat(name):
    if name not in _mats:
        rgb, glow = MATS[name]; m = _mats[name] = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial"); s = nt.nodes.new("ShaderNodeEmission" if glow else "ShaderNodeBsdfDiffuse")
        s.inputs["Color"].default_value = (*map(lin, rgb), 1); nt.links.new(s.outputs[0], out.inputs[0])
    return _mats[name]
def add(name, bm, mats, at=None):
    me = bpy.data.meshes.new(name); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(mat(m))
    o = bpy.data.objects.new(name, me); scene.collection.objects.link(o)
    if at is not None: o.matrix_world = at
    return o
def slab(outline, z0, z1, side, top, name="slab"):
    """An outline [(x, y on the table)] pulled up from z0 to z1"""
    bm = bmesh.new(); a = [bm.verts.new((x, -y, z0)) for x, y in outline]; b = [bm.verts.new((x, -y, z1)) for x, y in outline]; n = len(a)
    for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(b).material_index = 1; return add(name, bm, (side, top))
def flat(outline, m, z=.05):
    bm = bmesh.new(); bm.faces.new([bm.verts.new((x, -y, z)) for x, y in outline]); o = add("flat", bm, (m,)); return o
def ring(c, r0, r1, m, z=.05, a0=0, a1=360, n=48):
    p = [(c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a))) for r, way in ((r1, 1), (r0, -1)) for a in [a0 + (a1 - a0) * i / n for i in range(n + 1)][::way]]
    bm = bmesh.new(); v = [bm.verts.new((x, -y, z)) for x, y in p]; k = n + 1
    for i in range(n): bm.faces.new((v[i], v[i + 1], v[2 * k - 2 - i], v[2 * k - 1 - i]))
    return add("ring", bm, (m,))
def round_bar(points, r0, r1=None, n=10):
    """Outline of a shape with round corners: what the ball hits, exactly"""
    r1 = r0 if r1 is None else r1; pts = [p for q, r in zip(points, [r0, r1, r0]) for p in disc(q, r, 40)]
    pts = sorted(set((round(x, 4), round(y, 4)) for x, y in pts)); hull = []
    for part in (pts, pts[::-1]):
        h = []
        for p in part:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0: h.pop()
            h.append(p)
        hull += h[:-1]
    return hull
def rock(at, size, m, seed=0, rough=.16, detail=2, turn=(0, 0, 0)):
    """A faceted boulder. at = x, y on the table, height"""
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1)
    for v in bm.verts:
        p = v.co.normalized(); box = 1 / max(map(abs, p)); k = (1 + (min(box, 1.35) - 1) * .75) * (1 + rough * 1.6 * noise.noise(p * 1.7 + Vector((seed * 3.1, seed, 7))))
        v.co = Vector(a * b for a, b in zip(p, size)) * k
    t = [math.radians(a) for a in turn]
    return add("rock", bm, (m,), Matrix.Translation((at[0], -at[1], at[2])) @ Matrix.Rotation(t[2], 4, "Z") @ Matrix.Rotation(t[1], 4, "Y") @ Matrix.Rotation(t[0], 4, "X"))
def line(a, b, w, m, z=.05):
    dx, dy = b[0] - a[0], b[1] - a[1]; k = w / 2 / math.hypot(dx, dy); return flat([(a[0] - dy * k, a[1] + dx * k), (b[0] - dy * k, b[1] + dx * k), (b[0] + dy * k, b[1] - dx * k), (a[0] + dy * k, a[1] - dx * k)], m, z)

def stroke(points, w, m, z=.05, closed=True):
    for a, b in zip(points, points[1:] + points[:1] if closed else points[1:]):
        k = w * .3 / max(math.dist(a, b), 1e-6); d = ((b[0] - a[0]) * k, (b[1] - a[1]) * k); line((a[0] - d[0], a[1] - d[1]), (b[0] + d[0], b[1] + d[1]), w, m, z)
def art(outline, m, z=.1, edge=.9):
    """A painted shape with a black outline"""
    flat(outline, m, z)
    if edge: stroke(outline, edge, "black", z + .02)
def post(p, r=1.5, h=5.5, top="white"): slab(disc(p, r, 10), 0, h, "orange", top)
def tube(points, r, m, n=6):
    """A wire through [(x, y, z)]"""
    p = [Vector((x, -y, z)) for x, y, z in points]; bm = bmesh.new(); rings = []
    for i, c in enumerate(p):
        d = (p[min(i + 1, len(p) - 1)] - p[max(i - 1, 0)]).normalized(); u = d.cross(Vector((0, 0, 1))).normalized(); v = u.cross(d); rings.append([bm.verts.new(c + (u * math.cos(math.tau * k / n) + v * math.sin(math.tau * k / n)) * r) for k in range(n)])
    for a, b in zip(rings, rings[1:]):
        for k in range(n): bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    return add("tube", bm, (m,))
def offset(points, w, up=0):
    out = []
    for i, p in enumerate(points): q, r = points[min(i + 1, len(points) - 1)], points[max(i - 1, 0)]; dx, dy = q[0] - r[0], q[1] - r[1]; k = w / math.hypot(dx, dy); out.append((p[0] - dy * k, p[1] + dx * k, p[2] + up))
    return out
def band(points, a, b, m, dz=0):
    """The strip of a road between a and b units to the right of its middle"""
    bm = bmesh.new(); v = [[bm.verts.new((x, -y, z)) for x, y, z in offset(points, w, dz)] for w in (a, b)]
    for i in range(len(points) - 1): bm.faces.new((v[0][i], v[1][i], v[1][i + 1], v[0][i + 1]))
    return add("band", bm, (m,))

# ------------------------------------------------------------------ the table
def inner(grow=0):
    """The outer wall's inside, from the bottom left round the far end to the bottom right"""
    a, b = config.HANGING.pivot[1] - 3.5, config.HANGING.end(0)[1] + 3; deep = 4.5 * max(0, 1 - grow / 6)     # a niche that the hanging flipper rests in
    p = [(LEFT - grow, 262), (LEFT - grow, b), (LEFT - grow - deep, b - 1), (LEFT - grow - deep, a + 1), (LEFT - grow, a)]
    for cx, a in ((LEFT + CORNER, 180), (RIGHT - CORNER, 270)): p += [(cx + (CORNER + grow) * math.cos(math.radians(a + 90 * i / 16)), TOP + CORNER + (CORNER + grow) * math.sin(math.radians(a + 90 * i / 16))) for i in range(17)]
    return p + [(RIGHT + grow, 262)]
flat(inner(1), "blue", 0)
def wall(inside, levels):
    """levels: [(how far out, height, material of what leads there)]"""
    v = []; bm = bmesh.new(); names = [m for _, _, m in levels[1:]]
    for grow, z, _ in levels: v.append([bm.verts.new((x, -y, z)) for x, y in inside(grow)])
    n = len(v[0])
    for k in range(len(v) - 1):
        for j in range(n - 1): bm.faces.new((v[k][j], v[k][j + 1], v[k + 1][j + 1], v[k + 1][j])).material_index = k
    return add("wall", bm, names)
wall(inner, [(0, 0, None), (0, 5, "black"), (.2, 6, "yellow"), (1.4, 6.3, "yellow"), (1.9, 6.3, "black"), (6, 6.3, "orange"), (6.5, 6.3, "black"), (7.5, 6, "yellow"), (8, -30, "black")])
# what is painted on the floor -----------------------------------------------
cx, cy = config.SHIELD; R = config.SHIELD_R; M = config.MIDDLE
def both(points): return points, [config.mirror(p) for p in points]
for side in both([(LEFT, config.LANE[0] - 12), (14, config.LANE[0] - 12), (14, config.LANE[1] + 6), (LEFT, config.LANE[1] + 11)]): flat(side, "purple", .04)                       # the lanes at the sides
for x in (8.6, 107.4):
    for y in range(config.LANE[0], config.LANE[1] + 6, 11): flat([(x, y - 5), (x + 4.6, y + 1), (x + 4.6, y + 4), (x, y - 2), (x - 4.6, y + 4), (x - 4.6, y + 1)], "yellow", .08)
for side in both([(LEFT, 169), (13, 175), (13, 202), (35, 222), (35, 256), (LEFT, 256)]): flat(side, "red", .04); stroke(side[:4], 1.2, "black", .06, False)     # where the ball is lost, and the metal below
for side in both([(16, 176), (25, 171), (25.5, 193), (38, 206), (36, 217), (16, 200)]): flat(side, "purple", .04)
for m in (lambda p: p, config.mirror): flat([m((20.5, 180)), m((24, 187)), m((20.5, 185.5)), m((17, 187))], "yellow", .09); art([m(p) for p in ((5, 186), (12, 186), (8.5, 194))], "black", .09, 0)
for m in (lambda p: p, config.mirror):            # the metal plates at the bottom
    (x0, y0), (x1, y1) = config.APRON; at = lambda f, d: (x0 + (x1 - x0) * f, y0 + (y1 - y0) * f + d)
    slab([m(p) for p in (at(0, 0), at(1, 0), (x1, 262), (x0, 262))], 0, 3.5, "black", "orange")
    for f in (.12, .37, .62, .87): flat(disc(m(at(f, 6)), 1.4, 10), "yellow", 3.6)
    stroke([m(p) for p in (at(.05, 12), at(.82, 11), (x1 - 3, 253))], 1.3, "yellow", 3.6, False)
flat([(45, 242), (71, 242), (71, 262), (45, 262)], "black", .1)

# the world serpent round a shield
for k in range(36):
    a = k * 10; wave = 23.6 + .9 * math.sin(math.radians(a * 6))
    if 262 <= a < 285: continue
    art([polar((cx, cy), wave + 2.7, a), polar((cx, cy), wave + 2.7, a + 10.6), polar((cx, cy), wave - 2.3, a + 10.6), polar((cx, cy), wave - 2.3, a)], "green", .1, 0); flat(disc(polar((cx, cy), wave + .2, a + 5), 1.1, 6), "black", .14)
ring((cx, cy), 26.4, 27.3, "black", .12); ring((cx, cy), 20.3, 21.2, "black", .12)
art([(cx - 6.5, cy - 27), (cx + 2, cy - 29.5), (cx + 9, cy - 25), (cx + 2, cy - 23.5), (cx + 7, cy - 20.5), (cx - 6.5, cy - 20.5)], "green", .16, 1); flat(disc((cx - .5, cy - 26.2), 1.2, 8), "yellow", .2)
ring((cx, cy), 18, R, "yellow", .1)
for k in range(4): flat([(cx, cy)] + [polar((cx, cy), 18, k * 90 + i * 9) for i in range(11)], "orange" if k % 2 else "red", .1)
for k in range(4): line(polar((cx, cy), 4, k * 90), polar((cx, cy), 18, k * 90), 1.4, "black", .14)
for k in range(12): flat(disc(polar((cx, cy), 19, k * 30 + 15), .7, 6), "black", .16)
art(disc((cx, cy), 4.6), "yellow", .16); flat(disc((cx, cy), 2), "orange", .2)
# the giant's name
LETTERS = {"J": [[(0, 0), (4, 0), (4, 6), (2, 8), (0, 6)]], "O": [[(2, 0), (4, 3), (4, 5), (2, 8), (0, 5), (0, 3), (2, 0)]], "T": [[(0, 1.5), (2, 0), (4, 1.5)], [(2, 0), (2, 8)]], "U": [[(0, 0), (0, 6), (2, 8), (4, 6), (4, 0)]], "N": [[(0, 8), (0, 0), (4, 8), (4, 0)]]}
for k, c in enumerate("JOTUN"):
    for q in LETTERS[c]: stroke([(M - 21 + 9.3 * k + u * 1.25, 206 + v * 1.2) for u, v in q], 2.1, "yellow", .12, False)
# lightning round the hammer
hx, hy = config.HAMMER
for k, a in enumerate(range(0, 360, 30)):
    r = 12 if k % 2 else 16.5
    if 30 <= a <= 150: r = 9.6
    art([polar((hx, hy), 6, a - 13), polar((hx, hy), r, a), polar((hx, hy), 6, a + 13)], "cyan" if k % 2 else "white", .1, .7)
# ice under the bumpers, with cracks
ice = [(17, 42), (28, 44), (36, 32), (49, 32), (60, 34), (60, 52), (65, 62), (56, 72), (56, 92), (43, 97), (29, 90), (24, 74), (17, 72)]
art(ice, "purple", .05, 1.2)
for p in config.BUMPERS:
    for k in range(8): flat([polar(p, 7, k * 45 + 9), polar(p, 13.4, k * 45 + 22), polar(p, 7, k * 45 + 35)], "black", .09)
# embers before the mouth
lava = [(41, 5), (77, 5), (74, 14), (69, 19), (71, 30), (66, 26), (59, 38), (52, 26), (47, 30), (49, 19), (44, 14)]
art(lava, "red", .07, 1.1); flat([(50, -2), (68, -2), (66, 12), (59, 17), (52, 12)], "yellow", .1)
# the bridge's colours lead up to it
HALF_ROAD = config.ROAD_WIDE - 1.1; RAINBOW = [("p_" + c, HALF_ROAD * 2 * w) for c, w in (("red", .25), ("orange", .09), ("yellow", .17), ("green", .19), ("blue", .11), ("purple", .19))]
def rainbow(points):
    at = -HALF_ROAD
    for c, w in RAINBOW: band(points, at, at + w, c); at += w
approach = [(65 + 11 * math.sin(min(1, i / 14) * math.pi / 2), 138 - i * 2.6, .08) for i in range(20)]
band(approach, -6, 6, "black")
for e in (-5.6, 4.2): band(approach, e, e + 1.4, "yellow", .03)
for y in range(80, 230, 24): art([(120.5, y - 6), (124, y + 2), (120.5, y), (117, y + 2)], "yellow", .08, 0)
stroke([(116.5, 256), (116.5, 66)], .7, "purple", .06, False); stroke([(124.5, 256), (124.5, 66)], .7, "purple", .06, False)
for outline, off, _ in config.LAMPS: flat(outline, "p_" + list(C64)[off], .3); stroke(outline, 1.0, "black", .33)

# what stands on it ----------------------------------------------------------
for pts, r, kind, high in config.shapes():
    if not high: continue
    if kind == BUMPER:
        c = pts[0]; slab(disc(c, r), 0, 1.2, "black", "orange"); slab(disc(c, r - 1.8), 1.2, 6, "red", "red"); slab(disc(c, r + .8), 6, 7.6, "orange", "yellow"); flat(disc(c, r - 1), "black", 7.7); flat(disc(c, r - 1.7), "red", 7.75)
        flat([polar(c, 5.4 if k % 2 else 2.2, k * 36 + 18) for k in range(10)], "white", 7.85)
    elif kind == SLING:
        g = [sum(q[k] for q in pts) / 3 for k in (0, 1)]; toward = lambda f: [(g[0] + (q[0] - g[0]) * f, g[1] + (q[1] - g[1]) * f) for q in pts]
        slab(round_bar(pts, r), 0, 1.6, "black", "black"); slab(round_bar(pts, r), 1.6, high - .6, "white", "white"); slab(round_bar(toward(.92), r), high - .6, high, "red", "red"); art(toward(.62), "orange", high + .06, .9); flat(toward(.2), "yellow", high + .12)
        for q in pts: slab(disc(q, 1.2, 10), high, high + 1, "yellow", "yellow")
    else: slab(round_bar(pts, r), 0, high - 1, "orange", "orange"); slab(round_bar(pts, r * .75), high - 1, high, "yellow", "yellow")
for side, m in enumerate((lambda p: p, config.mirror)):
    for _, two, _ in config.pairs(): f = two[side]; slab(disc(m(f.pivot), f.base_r), 0, 3.4, "black", "red"); slab(disc(m(f.pivot), f.base_r / 2), 0, 4.2, "white", "white")   # the flippers turn on these
    for p in ((16, config.LANE[0] - 1), (14.5, 176.5)): post(m(p), 1.9)
for x, y in config.STONES:                        # rune stones, with a rune each
    left = x == LEFT; d = config.STONE_DEEP; h = config.STONE_LONG / 2; x1 = x + d if left else x - d
    slab([(x, y - h), (x1, y - h), (x1, y + h), (x, y + h)], 0, 9, "black", "yellow"); f = x1 + (.08 if left else -.08)
    def cut(a, b):                                # a stroke on the face
        a, b = Vector((f, -y - a[0], a[1])), Vector((f, -y - b[0], b[1])); s = (b - a).cross(Vector((1, 0, 0))).normalized() * .75; bm = bmesh.new(); bm.faces.new([bm.verts.new(p) for p in (a - s, a + s, b + s, b - s)]); add("cut", bm, ("cyan",))
    cut((0, 1), (0, 8)); cut((0, 8), (2.6, 5)); cut((0, 8), (-2.6, 5))
slab(disc((120.5, 247), 4.2), 0, 7, "silver", "silver")

# Thor's hammer, stuck head down in a rock
rock((hx, hy, 1.5), (config.HAMMER_R + .6, config.HAMMER_R + .6, 4), "g_dark", 5, .1, 2)
def box(x, y, z, a, b, c, side, top): return slab([(x - a, y - b), (x + a, y - b), (x + a, y + b), (x - a, y + b)], z, z + c, side, top)
box(hx, hy, 4.2, 6.6, 3, 6, "cyan", "white"); box(hx, hy, 5.4, 6.8, 3.2, .9, "black", "black"); box(hx, hy, 8, 6.8, 3.2, .9, "black", "black")
for s in (-1, 1): box(hx + s * 5.8, hy, 4, 1.2, 3.4, 6.5, "yellow", "yellow")
box(hx, hy, 10.2, 1.2, 1.2, 6, "orange", "orange"); box(hx, hy, 12.4, 1.35, 1.35, .9, "black", "black"); box(hx, hy, 16, 1.7, 1.7, 1.4, "yellow", "yellow")

# the rock that carries the bridge, and the bridge
side = config.ROAD_X + config.ROAD_WIDE; isle = [(side + .7, 89.5), (99.5, 89.5), (99.5, 62.5), (88, 51), (config.ROAD_X - config.ROAD_WIDE + 1, 62.5), (side - .5, 68)]
slab(isle, 0, 4.5, "orange", "black"); flat([(85, 87.5), (97.5, 87.5), (97.5, 63), (88, 55), (85, 64)], "blue", 4.6)
stroke([(side, 90), (100, 90), (100, 62), (88, 50)], 1.6, "yellow", 5, False)
line((99.8, 90), (99.8, config.LANE[1]), 2.6, "orange", 4.6); slab(round_bar([config.mirror((16, y)) for y in config.LANE], 1.4), 0, 4.8, "orange", "yellow")
for k, (x, y, r) in enumerate(((92, 80, 4.5), (91.5, 67, 5.5))): rock((x, y, 6), (r, r, 7 - k), "ice", 70 + k, .3, 1); art(disc((x, y), r + 1.2, 10), "white", 4.7, .8)
road, _ = config.bridge(100); cutoff = 46; r0 = [(x, y, z + .4) for x, y, z in road[:cutoff + 1]]; rails = road[cutoff:97]
rainbow(r0)
for e in (.1 - HALF_ROAD, HALF_ROAD - .1):
    tube(offset(r0, e, 2.6), .75, "yellow"); side = offset(r0, e); bm = bmesh.new(); v = [[bm.verts.new((x, -y, z)) for z in (max(0, h - 1.4), h + 2.2)] for x, y, h in side]
    for a, b in zip(v, v[1:]): bm.faces.new((a[0], a[1], b[1], b[0]))
    add("side", bm, ("orange" if e < 0 else "black",))
for i in range(4, cutoff, 9): q = offset(r0, HALF_ROAD + .5, 0)[i], offset(r0, -HALF_ROAD - .5, 0)[i]; [slab(disc((x, y), 1, 8), 0, z + 3.6, "orange", "white") for x, y, z in q if x < 92]
for e in (-3, 3): tube(offset(rails, e, 1.2), .6, "yellow")
for i in range(3, len(rails), 5):                 # hoops under the rails
    a, b = offset(rails, -3, 1.2)[i], offset(rails, 3, 1.2)[i]; m = [(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] - 3 * math.sin(math.pi * f)) for f in (0, .2, .5, .8, 1)]; tube(m, .5, "orange")
flat([(-600, -600), (700, -600), (700, 500), (-600, 500)], "black", -31)

# ------------------------------------------------------------------ the giant that the table belongs to: it leans over the far end
rock((64, -58, -10), (52, 26, 30), "g_stone", 4); rock((14, -44, 4), (20, 18, 18), "g_pale", 9); rock((114, -44, 4), (20, 18, 18), "g_pale", 11)
rock((59, -32, 18), (21, 18, 19), "g_stone", 50); rock((59, -13, 27), (22, 7, 4.5), "g_dark", 51, .1); rock((59, -9, 17), (5, 7, 6), "g_pale", 52, .08, 1)
slab([(45, -12), (73, -12), (73, 3), (45, 3)], -2, 13, "fire", "fire"); slab([(50, -12), (68, -12), (67, 3.2), (51, 3.2)], -2, 10, "yellow", "yellow")
for k in range(5): x = 48 + k * 5.5; slab([(x - 1.8, 1), (x + 1.8, 1), (x + 1.8, 4), (x - 1.8, 4)], 9.5, 13.5, "white", "white")       # teeth over the way in
rock((59, -2, 14.5), (17, 6, 2.6), "g_dark", 58, .1)
for s in (1, -1):
    rock((59 + 10 * s, -13, 21), (5.5, 3, 3.6), "white", 56 + s, .02, 1); rock((59 + 27 * s, -30, 29), (12, 5, 5), "g_pale", 60 + s, .05, 1, (0, -25 * s, 0))
    rock((64 + 54 * s, -14, 5), (13, 13, 8), "g_stone", 22 + s)                                         # a hand on each corner
    for k in range(3): rock((64 + (45 + 8 * k) * s, -1 + 5 * k, 7), (4.2, 6, 4), "g_pale", 30 + k + 4 * s, .1, 1)

# ------------------------------------------------------------------ the flippers
def flipper(pose, f, right):
    p, t = f.pivot, f.end(pose); m = config.mirror if right else lambda q: q
    return [slab(round_bar([m(p), m(t)], f.base_r, f.tip_r), 0, 3, "red", "red", "flipper"), slab(round_bar([m(p), m(t)], f.base_r - 1, f.tip_r - .7), 3, 3.4, "white", "white", "flipper")]

# ------------------------------------------------------------------ light and camera
def sun(power, colour, direction):
    l = bpy.data.lights.new("sun", "SUN"); l.energy, l.color, l.angle = power, colour, .05
    o = bpy.data.objects.new("sun", l); o.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler(); scene.collection.objects.link(o)
sun(4.2, (1, .97, .9), config.SUN); sun(.5, (1, .6, .4), (-1, .5, -.5)); sun(.3, (.7, .8, 1), (0, .9, -.25))
w = scene.world = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
r = scene.render; r.resolution_x, r.resolution_y, r.resolution_percentage = config.WIDE, config.HIGH, 100; r.pixel_aspect_x, r.pixel_aspect_y = 1, 1 / config.SQUEEZE
r.image_settings.file_format = "PNG"; r.engine = "BLENDER_EEVEE"; scene.view_settings.view_transform = "Standard"
try: scene.eevee.taa_render_samples = 16
except AttributeError: pass
cd = bpy.data.cameras.new("cam"); cd.clip_start, cd.clip_end = 5, 2000; cd.sensor_fit = "HORIZONTAL"; cd.angle = 2 * math.atan(config.WIDE / 2 / config.F)
cam = bpy.data.objects.new("cam", cd); scene.collection.objects.link(cam); scene.camera = cam
if "--save" in argv: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "table.blend"))

part, parts = map(int, opt("--part", "0/1").split("/")); only = opt("--only"); todo = [int(n) for n in only.split(",")] if only else list(range(part, config.ALONG * config.ASIDE, parts))
for d in ("frames/table", "flippers"): os.makedirs(os.path.join(OUT, d), exist_ok=True)
def shoot(n, name):
    x, y, z, a = config.camera(n // config.ASIDE, n % config.ASIDE); cam.location = (x, -y, z); cam.rotation_euler = (math.pi / 2 - a, 0, 0)
    r.filepath = os.path.join(OUT, name); bpy.ops.render.render(write_still=True)
if "--depth" in argv:
    m = bpy.data.materials.new("far"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); o = nt.nodes.new("ShaderNodeOutputMaterial"); e = nt.nodes.new("ShaderNodeEmission"); d = nt.nodes.new("ShaderNodeCameraData"); k = nt.nodes.new("ShaderNodeMath"); k.operation = "MULTIPLY"; k.inputs[1].default_value = 1 / 400
    nt.links.new(d.outputs["View Z Depth"], k.inputs[0]); nt.links.new(k.outputs[0], e.inputs["Color"]); nt.links.new(e.outputs[0], o.inputs[0]); scene.view_layers[0].material_override = m
    scene.view_settings.view_transform = "Raw"; r.image_settings.color_mode = "BW"; r.image_settings.color_depth = "16"; r.filter_size = 0; scene.eevee.taa_render_samples = 1; os.makedirs(os.path.join(OUT, "depth"), exist_ok=True)
    for n in todo: shoot(n, f"depth/{n:03d}.png")
    sys.exit(0)
for n in todo: shoot(n, f"frames/table/{n:03d}.png")
for o in scene.collection.objects: o.hide_render = o.type == "MESH"
r.resolution_y = config.HIGH + 2 * config.BELOW; r.film_transparent = True; r.image_settings.color_mode = "RGBA"
for name, two, places in () if "table" in argv else config.pairs():
    for p in config.SHOWN:
        pair = flipper(p, two[0], False) + flipper(p, two[1], True)
        for n in todo:
            if n // config.ASIDE in [g[2] for g in config.groups(name)] and n % config.ASIDE in config.THIRDS: shoot(n, f"flippers/{name}.{n:03d}.{p}.png")
        for o in pair: o.hide_render = True
