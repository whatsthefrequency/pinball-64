"""Turns the rendered pictures into C64 tiles.

    encode.py            everything: 8 processes, 4 at a time, for each half of the table and band of the screen
    encode.py H N        only half H, band N, into build/enc/band<H><N>.npz

The picture is rows 2-24 of the screen, above it is the score. It is cut into 4 bands. For each of them there is one library of 256
multicolour characters for the near half of the table and one for the far half (the first band has fewer: the rest is for
the score and the words). The three shared colours are the same for all. A picture is then 920 character codes and 920 colours.

A character with a part of a lamp in it gets the lamp's own colour, so the game can switch the lamp on by changing that.

Writes build/enc/table.npz and build/preview/NNN.png.
"""
import itertools, json, os, pathlib, subprocess, sys, time
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_v, "3")               # 4 segments run at once; more threads only fight each other
import numpy as np
from PIL import Image
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import config
from config import BUILD
from c64color import PALETTE_RGB, palette_oklab, srgb_to_linear, linear_to_oklab

BANDS = [(0, 4), (4, 10), (10, 16), (16, 23)]     # rows of the picture
TILES = [config.LETTER, 256, 256, 256]
LAMP_PART = .20                                   # of a character that has to be lamp
RAW_W, CONTRAST, CALM, KEEP = .45, .09, .0002, 1.15       # tuning, see comments below
# How a character can be shown: its own colour, and 1 = in wide dots with the shared colours too, 0 = in fine dots on black
# (Blue in wide dots is there already)
MODES = [(c, 1) for c in (0, 1, 2, 3, 4, 5, 7)] + [(c, 0) for c in range(1, 8)]
COVER, HOLE = float(os.environ.get("COVER", .15)), .25    # what it costs when a dot is in a colour that covers the ball and should not be, or the other way; the same for the dots of a lamp
BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + .5) / 16


def load_cells(views):
    """-> OkLab cells [views, 23, 40, 64 dots, 3]"""
    lin = np.stack([srgb_to_linear(np.asarray(Image.open(BUILD / f"frames/table/{v:03d}.png").convert("RGB"))) for v in views]); cells = lin.reshape(-1, 23, 8, 40, 8, 3).transpose(0, 1, 3, 2, 4, 5).reshape(-1, 23, 40, 64, 3)
    return linear_to_oklab(cells).astype(np.float32)


def hues(views):
    """Which own colours each cell can have: only those that are in it, so that no yellow edge gets a green square -> [views, 23, 40, 8]"""
    out = []
    for v in views:
        r, g, b = np.moveaxis(np.asarray(Image.open(BUILD / f"frames/table/{v:03d}.png").convert("RGB")).astype(np.float32), -1, 0); top = np.maximum(np.maximum(r, g), b); low = np.minimum(np.minimum(r, g), b); there = top > 45; grey = low > top * .72
        has = [top >= 0, grey & (top > 150), (r > g * 1.5) & there, (g > r * 1.12) & (b > r * 1.12) & (top > 90), (b > g * 1.25) & (r > g * 1.1) & there, (g > r * 1.12) & (g > b * 1.12) & there, top >= 0, (r >= g * .88) & (g > b * 1.35) & (top > 110)]
        out.append(np.stack(has).reshape(8, 23, 8, 40, 8).sum((2, 4)).transpose(1, 2, 0) > 2)
    return np.stack(out)


def rules(views, lit):
    """What it costs for each dot of each cell to be in a colour that covers the ball, and to be in the cell's own colour -> 2 x [views, 23, 40, 64]"""
    import hidden; cut = lambda a: a.reshape(23, 8, 40, 8).transpose(0, 2, 1, 3).reshape(23, 40, 64); cover = []; own = []
    for v in views:
        front, back = hidden.wants(v); n = front + back; cover.append(cut(COVER * (back - front) / np.maximum(n, 1) * np.minimum(1, n / 4))); o = np.zeros((23, 40, 64), np.float32); seen = lamp_dots(v)
        for k, n, _ in lit[v]: o[k // 40, k % 40] = np.where(cut(seen[n])[k // 40, k % 40], -HOLE, HOLE)
        own.append(o)
    return np.stack(cover).astype(np.float32), np.stack(own)


def lamp_dots(v):
    from PIL import ImageDraw
    out = {}
    for n, (outline, off, _) in enumerate(config.LAMPS):
        p = [config.seen(v // config.ASIDE, v % config.ASIDE, x, y, .3) for x, y in outline]
        if min(q[2] for q in p) <= 0: continue
        m = Image.new("L", (320, 184)); ImageDraw.Draw(m).polygon([q[:2] for q in p], 255); out[n] = np.asarray(m) > 0
    return out


def lamps(v):
    """The characters of picture v that belong to a lamp -> [(cell, lamp, share of it)]. Only where it can be seen: nothing is in front"""
    from PIL import ImageDraw
    im = np.asarray(Image.open(BUILD / f"frames/table/{v:03d}.png").convert("RGB")).astype(int); out = {}
    for n, (outline, off, _) in enumerate(config.LAMPS):
        p = [config.seen(v // config.ASIDE, v % config.ASIDE, x, y, .3) for x, y in outline]
        if min(q[2] for q in p) <= 0: continue
        m = Image.new("L", (320, 184)); ImageDraw.Draw(m).polygon([q[:2] for q in p], 255); on = (np.asarray(m) > 0) & (np.abs(im - PALETTE_RGB[off]).sum(-1) < 40)
        share = on.reshape(23, 8, 40, 8).mean((1, 3)).ravel()
        for k in np.nonzero(share > LAMP_PART)[0]:
            if share[k] > out.get(k, (0, 0))[1]: out[k] = (n, share[k])
    most = sorted(out.items(), key=lambda c: -c[1][1])[:config.LAMP_CELLS]; return [(int(k), n, float(s)) for k, (n, s) in sorted(most)]


def codes(tiles):
    """8 bytes -> the 64 dots in wide dots (0-3) and in fine ones (0 or 3)"""
    b = np.asarray(tiles)[..., None]; w = (b >> np.array([6, 4, 2, 0]) & 3).repeat(2, -1); f = (b >> np.arange(7, -1, -1) & 1) * 3; return np.stack([f, w]).reshape(2, -1, 64)


def own_pattern(cells, cover, own, mode, shared, pal):
    """The best 8 bytes for each cell alone, shown in this way: dots mixed of two colours"""
    c, wide = MODES[mode]; cols = [*shared, c]; use = (0, 1, 2, 3) if wide else (0, 3); thr = (np.tile(BAYER.repeat(2, 1), (2, 1)) if wide else np.tile(BAYER, (2, 2))).ravel()
    ab = [(i, i, 0.) for i in use] + [(i, j, t) for i, j in itertools.combinations(use, 2) for t in (.25, .5, .75)]; a, b, t = (np.array(x) for x in zip(*ab)); pa, pb = pal[np.array(cols)[a]], pal[np.array(cols)[b]]
    # Strong contrasts between dots look noisy in motion, so they cost a little
    val = (pa + (pb - pa) * t[:, None]).astype(np.float32); pen = (CONTRAST * 4 * t * (1 - t) * ((pa - pb) ** 2).sum(1) + CALM * (t > 0)).astype(np.float32); hides = ((a >= 2) * (1 - t) + (b >= 2) * t).astype(np.float32); mine = ((a == 3) * (1 - t) + (b == 3) * t).astype(np.float32); out = []
    pair = (lambda x: x.reshape(len(x), 8, 4, 2, *x.shape[2:]).mean(3).repeat(2, 2).reshape(x.shape)) if wide else (lambda x: x)
    for i in range(0, len(cells), 8192):
        d = ((pair(cells[i:i + 8192])[:, :, None] - val) ** 2).sum(-1) + pen + pair(cover[i:i + 8192])[..., None] * hides + pair(own[i:i + 8192])[..., None] * mine; k = d.argmin(-1); q = np.where(t[k] > thr, b[k], a[k]).reshape(-1, 8, 8)
        out.append((q[:, :, ::2] << np.array([6, 4, 2, 0])).sum(-1) if wide else ((q > 0) << np.arange(7, -1, -1)).sum(-1))
    return np.concatenate(out).astype(np.uint8)


def build_band(cells, can, lamp, cover, own, shared, pal, ntiles, seed=0, iters=14):
    """k-medoids in a blurred perceptual space -> tiles [ntiles, 8 bytes], and cost(cells from, to) for every tile in every mode"""
    import torch
    dev = "mps" if torch.backends.mps.is_available() else "cpu"; torch.manual_seed(seed); torch.set_num_threads(2); T = lambda x: torch.as_tensor(np.asarray(x), device=dev); n = len(cells); M = len(MODES)
    # Feature = blurred dots + a little of the sharp ones: mixed dots are judged by the shade they make, while edges still count.
    k1 = np.array([[max(0, 2 - abs(a - b)) for b in range(8)] for a in range(8)], np.float32); k1 /= k1.sum(1, keepdims=True); F = T(np.concatenate([np.kron(k1, k1), np.eye(64, dtype=np.float32) * RAW_W]).astype(np.float32)); feat = lambda px: (F @ px).flatten(-2)
    cols = np.stack([pal[[*shared, c]] for c, _ in MODES]).astype(np.float32); wide = np.array([w for _, w in MODES])
    def shown(tiles):                             # -> features [n, modes, 384], its squares, covers a sprite, own colour [n, modes, 64]
        q = codes(tiles)[wide]; R = feat(T(np.stack([cols[m][q[m]] for m in range(M)], 1))); return R, (R * R).sum(-1), T((q >= 2).transpose(1, 0, 2).astype(np.float32)), T((q == 3).transpose(1, 0, 2).astype(np.float32))
    X = torch.cat([feat(T(cells[i:i + 8192])) for i in range(0, n, 8192)]); X2 = (X * X).sum(1); C, O = T(cover), T(own); no = np.where(can[:, [c for c, _ in MODES]], 0, 9e3).astype(np.float32); no[lamp >= 0] = 9e3; no[lamp >= 0, [MODES.index((c, 1)) for c in lamp[lamp >= 0]]] = 0; no = T(no)       # a lamp's characters: its colour when it is off, in wide dots
    def cost(R, at): r, r2, h, o = (x.flatten(0, 1) for x in R); return r2 - 2 * X[at] @ r.T + X2[at, None] + C[at] @ h.T + O[at] @ o.T + no[at].repeat(1, len(r2) // M)
    def assign(tiles):
        R = shown(tiles); e = [cost(R, slice(i, i + 4096)).min(1) for i in range(0, n, 4096)]; return torch.cat([x.values for x in e]), torch.cat([x.indices for x in e]).cpu().numpy()
    each = np.stack([own_pattern(cells, cover, own, m, shared, pal) for m in range(M)], 1); best = []
    for i in range(0, n, 4096):
        s = slice(i, min(n, i + 4096)); e = []
        for m in range(M): r, r2, h, o = (x[:, m] for x in shown(each[s, m])); e.append(r2 - 2 * (X[s] * r).sum(1) + X2[s] + (C[s] * h).sum(1) + (O[s] * o).sum(1) + no[s, m])
        best.append(torch.stack(e, 1).argmin(1).cpu().numpy())
    mine = each[np.arange(n), np.concatenate(best)]; uniq, cnt = np.unique(mine, axis=0, return_counts=True); order = np.argsort(-cnt); tiles = uniq[order[:ntiles // 2]] if len(uniq) > ntiles else np.resize(uniq, (ntiles, 8)); rng = np.random.default_rng(seed)
    pick = lambda e, k: mine[rng.choice(n, k, p=(lambda w: w / w.sum())(np.maximum(e.cpu().numpy(), 0).astype(float) + 1e-9))]
    while len(tiles) < ntiles: e, _ = assign(tiles); tiles = np.concatenate([tiles, pick(e, min(max(16, ntiles // 12), ntiles - len(tiles)))])
    for it in range(iters):                       # each tile becomes the one of its cells' own patterns that suits them all best
        e, k = assign(tiles); t = k // M; new = tiles.copy(); order = np.argsort(t + rng.random(n) * .999); start = np.searchsorted(t[order], np.arange(ntiles + 1)); dead = []
        for j in range(ntiles):
            mem = order[start[j]:start[j + 1]][:128]
            if not len(mem): dead.append(j); continue
            cand = np.concatenate([tiles[j:j + 1], mine[mem[:24]]]); R = shown(cand); d = cost(R, T(mem)).view(len(mem), len(cand), M).min(2).values.mean(0); new[j] = cand[int(d.argmin())]
        if dead and it < iters - 2: new[dead] = pick(e, len(dead))
        tiles = new
    # Swaps: the tiles that would be missed least go, new ones come where the picture is most wrong. Kept only if the whole band gets better
    def per_tile(ts, at): R = shown(ts); return cost(R, at).view(-1, len(ts), M).min(2).values
    def settle(ts):
        _, k = assign(ts); t = k // M; new = ts.copy(); order = np.argsort(t + rng.random(n) * .999); start = np.searchsorted(t[order], np.arange(len(ts) + 1))
        for j in range(len(ts)):
            mem = order[start[j]:start[j + 1]][:256]
            if not len(mem): continue
            cand = np.concatenate([ts[j:j + 1], mine[mem[:32]]]); d = cost(shown(cand), T(mem)).view(len(mem), len(cand), M).min(2).values.mean(0); new[j] = cand[int(d.argmin())]
        return new
    total = lambda ts: float(assign(ts)[0].sum()); was = first = total(tiles); many = ntiles // 6; swapped = 0
    for turn in range(int(os.environ.get("SWAPS", 24))):
        two = [torch.topk(per_tile(tiles, slice(i, i + 4096)), 2, 1, largest=False) for i in range(0, n, 4096)]; e = torch.cat([x.values for x in two]); at = torch.cat([x.indices for x in two]).cpu().numpy(); missed = np.bincount(at[:, 0], (e[:, 1] - e[:, 0]).cpu().numpy().astype(float), ntiles)
        gone = np.zeros(ntiles, bool); heir = [np.bincount(at[at[:, 0] == t, 1], minlength=1).argmax() if (at[:, 0] == t).any() else -1 for t in range(ntiles)]; needed = set()
        for t in np.argsort(missed):              # not the one that has to do its work instead
            if gone.sum() >= many: break
            if t in needed or (tiles[t] == 0).all() or heir[t] >= 0 and gone[heir[t]]: continue
            gone[t] = True; needed.add(heir[t])
        left = tiles[~gone]; now, _ = assign(left); cand = np.unique(pick(now, 700), axis=0); D = torch.cat([per_tile(cand, slice(i, i + 4096)) for i in range(0, n, 4096)]); came = []
        for _ in range(int(gone.sum())): g = (now[:, None] - D).clamp(min=0).sum(0); j = int(g.argmax()); came.append(cand[j]); now = torch.minimum(now, D[:, j])
        del D; trial = settle(settle(np.concatenate([left, np.array(came)]))); e = total(trial)
        if e < was: tiles, was = trial, e; swapped += len(came)
        else: many = many * 2 // 3
        if many < 2: break
    print(f"swaps: error {first / n:.4f} -> {was / n:.4f} a cell, {swapped} tiles changed in {turn + 1} turns", flush=True)
    # Tile 0 is black in every band: then a band edge that comes a little late cannot be seen in the dark.
    e, k = assign(tiles); black = np.nonzero((tiles == 0).all(1))[0]; drop = int(black[0]) if len(black) else int(np.bincount(k // M, minlength=ntiles).argmin()); tiles = np.concatenate([np.zeros((1, 8), np.uint8), tiles[:drop], tiles[drop + 1:]]); R = shown(tiles)
    return tiles, lambda a, b: cost(R, slice(a, b))


def choose(dists, good_enough):
    """Best tile and colour per cell, view after view. -> choices [views, cells], total error

    A cell keeps the choice of the view before if good_enough(its error now, the best error): less shimmer.
    """
    import torch
    prev = None; out = []; total = 0
    for d in dists:
        e, k = d.min(1)
        if prev is not None:
            kept = d.gather(1, prev[:, None])[:, 0]; keep = good_enough(kept, e)
            k = torch.where(keep, prev, k); e = torch.where(keep, kept, e)
        prev = k; out.append(k); total = total + e.sum()
    return torch.stack(out).cpu().numpy(), float(total)


def encode(half, b):
    t0 = time.time(); pal = palette_oklab(); r0, r1 = BANDS[b]; views = range(config.PARTS[half] * config.ASIDE, config.PARTS[half + 1] * config.ASIDE); per = (r1 - r0) * 40; shared = np.load(BUILD / "enc" / "shared.npy"); lit = json.loads((BUILD / "enc/lamps.json").read_text())
    V = load_cells(views); cover, own = rules(views, lit); lamp = np.full(V.shape[:3], -1)
    for i, v in enumerate(views):
        for k, n, _ in lit[v]: lamp[i, k // 40, k % 40] = config.LAMPS[n][1]
    flat = lambda a: a[:, r0:r1].reshape(-1, *a.shape[3:]); cover, own = flat(cover), flat(own); tiles, cost = build_band(flat(V), flat(hues(views)), flat(lamp), cover, own, shared, pal, TILES[b])
    k, e = choose((cost(i * per, (i + 1) * per) for i in range(len(V))), lambda kept, best: kept <= best + (KEEP - 1) * abs(best) + .004); M = len(MODES); mode = k % M; look = np.array([c + 8 * w for c, w in MODES])[mode]
    q = codes(tiles)[np.array([w for _, w in MODES])[mode].ravel(), (k // M).ravel()]; asked = np.abs(cover) > COVER * .5; wrong = (q >= 2) != (cover < 0)
    np.savez(BUILD / "enc" / f"band{half}{b}.npz", screens=(k // M).astype(np.uint8), colors=look.astype(np.uint8), charset=tiles, error=e)
    print(f"part {half} band {b}  error {e / len(V) / per:.4f} a cell, wrong side of the ball {(wrong & asked).sum() / max(1, asked.sum()) * 100:.1f}% of {asked.sum() / len(V):.0f} dots  {time.time() - t0:.0f}s", flush=True)


def decode_index(screen, color, charset, shared):
    """What the VIC-II shows: 184 x 320 colour numbers."""
    screen, color = np.asarray(screen).reshape(23, 40), np.asarray(color).reshape(23, 40)
    out = np.zeros((23, 8, 40, 8), np.uint8)
    for b, (r0, r1) in enumerate(BANDS):
        g = charset[b][screen[r0:r1]]; c = color[r0:r1]                          # [rows, 40, 8 bytes]
        cl = (g[..., None] >> np.array([6, 4, 2, 0])) & 3
        lut = np.concatenate([np.broadcast_to(shared, (*c.shape, 3)), (c & 7)[..., None]], -1)
        mc = np.take_along_axis(lut[:, :, None, :], cl.reshape(*c.shape, 1, 32), -1).reshape(*c.shape, 8, 4).repeat(2, -1)
        hi = np.where((g[..., None] >> np.arange(7, -1, -1)) & 1, c[..., None, None], shared[0])
        out[r0:r1] = np.where((c >= 8)[..., None, None], mc, hi).transpose(0, 2, 1, 3)
    return out.reshape(184, 320)


def decode(*view):
    """The same as 184 x 320 x 3 RGB. Used for previews and tests."""
    return PALETTE_RGB[decode_index(*view)]


def preview(todo):
    d = np.load(BUILD / "enc/table.npz"); lit = json.loads((BUILD / "enc/lamps.json").read_text()); screens, colors, charset, shared = (d[k] for k in ("screens", "colors", "charset", "shared"))
    for v in todo:
        c = colors[v].copy(); g = charset[config.part(v // config.ASIDE)]; Image.fromarray(decode(screens[v], c, g, shared)).save(BUILD / f"preview/{v:03d}.png")
        for n, lamp, _ in lit[v]: c[n] = 8 + config.LAMPS[lamp][2]
        if v % config.ASIDE == 3: Image.fromarray(decode(screens[v], c, g, shared)).save(BUILD / f"preview/{v:03d}.lit.png")       # and with all lamps on


def follow_floor(screens, colors, charset):
    """All blue in fine dots looks the same as the floor's blue, which changes in Ragnarok: then it is better to be the floor"""
    for v in range(len(screens)):
        for b, (r0, r1) in enumerate(BANDS):
            s = slice(r0 * 40, r1 * 40); g = charset[config.part(v // config.ASIDE), b]; floor = np.nonzero((g == 0x55).all(1))[0]
            if len(floor): k = np.nonzero((colors[v, s] == 6) & (g[screens[v, s]] == 0xFF).all(1))[0] + r0 * 40; screens[v, k] = floor[0]; colors[v, k] = 8


def plain(v):
    """The cells of picture v that are one colour all over"""
    c = np.asarray(Image.open(BUILD / f"frames/table/{v:03d}.png").convert("RGB")).astype(np.int16).reshape(23, 8, 40, 8, 3).transpose(0, 2, 1, 3, 4).reshape(920, 64, 3); return np.abs(c - np.median(c, 1)[:, None]).max((1, 2)) < 26


def clean(screens, colors, charset, shared, flat, lit):
    """There a few loose dots of another colour go: such a cell gets the tile without any, where its band has it"""
    done = 0
    for v in range(len(screens)):
        sets = charset[config.part(v // config.ASIDE)]; im = decode_index(screens[v], colors[v], sets, shared).reshape(23, 8, 40, 8).transpose(0, 2, 1, 3).reshape(920, 64); lamp = {k for k, _, _ in lit[v]}
        for k in np.nonzero(flat[v])[0]:
            n = np.bincount(im[k], minlength=16); c = int(n.argmax()); g = sets[next(b for b, (_, r1) in enumerate(BANDS) if k < r1 * 40)]
            if not 0 < 64 - n[c] <= 12 or k in lamp: continue
            byte, look = (0x55 * list(shared).index(c), colors[v, k]) if c in shared else (0xFF, 8 + c); t = np.nonzero((g == byte).all(1))[0]
            if byte in (0x55, 0xAA) and look < 8: look = 8
            if len(t): screens[v, k], colors[v, k] = t[0], look; done += 1
    print(done, "plain cells cleaned")


def main():
    if sys.argv[1:]: return encode(int(sys.argv[1]), int(sys.argv[2]))
    from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
    enc = BUILD / "enc"; enc.mkdir(exist_ok=True); shared = np.array(config.SHARED, np.uint8); np.save(enc / "shared.npy", shared); views = range(config.ALONG * config.ASIDE)
    with ProcessPoolExecutor(6) as pool:
        lit = list(pool.map(lamps, views, chunksize=8)); (enc / "lamps.json").write_text(json.dumps(lit)); print("characters with lamps, most in a picture:", max(map(len, lit)), flush=True)
        with ThreadPoolExecutor(5) as few:
            if any(few.map(lambda j: subprocess.call([sys.executable, __file__, *map(str, j)]), [(h, b) for h in range(3) for b in range(4)])): sys.exit(1)
        parts = [[np.load(enc / f"band{h}{b}.npz") for b in range(4)] for h in range(3)]; whole = lambda n: np.concatenate([np.concatenate([p[n] for p in q], 1) for q in parts]); charset = np.zeros((3, 4, 256, 8), np.uint8)
        for q, c in zip(parts, charset):
            for a, p in zip(c, q): a[:len(p["charset"])] = p["charset"]
        screens, colors = whole("screens"), whole("colors"); follow_floor(screens, colors, charset); clean(screens, colors, charset, shared, list(pool.map(plain, views, chunksize=16)), lit); np.savez(enc / "table.npz", screens=screens, colors=colors, charset=charset, shared=shared)
        d = BUILD / "preview"; d.mkdir(exist_ok=True); [f.unlink() for f in d.glob("*.png")]; list(pool.map(preview, [views[i::6] for i in range(6)]))


if __name__ == "__main__": main()
