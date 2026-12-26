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
RAW_W, CONTRAST, KEEP = .30, .14, 1.15            # tuning, see comments below
LOUD, STRANGE = {1: 2, 3: 4, 4: 3, 5: 8}, .35     # white, cyan, purple, green: at least so many pixels. The soft edge of gold on blue is green
BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + .5) / 16


def load_cells(name, views):
    """-> OkLab cells [views, 23, 40, 32 pixels, 3]; pixels are double width."""
    out = []
    for f in [BUILD / f"frames/{name}/{v:03d}.png" for v in views]:
        lin = srgb_to_linear(np.asarray(Image.open(f).convert("RGB")))
        lab = linear_to_oklab(lin.reshape(184, 160, 2, 3).mean(2))
        out.append(lab.reshape(23, 8, 40, 4, 3).transpose(0, 2, 1, 3, 4).reshape(23, 40, 32, 3))
    return np.stack(out).astype(np.float32)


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


def mixes(cols, pal):
    """All two-colour dither mixes of `cols`: (index a, index b, share of b), values, penalty."""
    ab = [(i, i, 0.) for i in range(len(cols))]
    ab += [(i, j, t) for i, j in itertools.combinations(range(len(cols)), 2) for t in (.25, .5, .75)]
    a, b, t = (np.array(x) for x in zip(*ab)); pa, pb = pal[np.array(cols)[a]], pal[np.array(cols)[b]]
    # High-contrast dithering looks noisy in motion, so it costs a little.
    return a, b, t, pa + (pb - pa) * t[:, None], CONTRAST * 4 * t * (1 - t) * ((pa - pb) ** 2).sum(1)


def strange(cells, pal):
    """Cost of a cell's own colour if that is a loud one that is not in the cell at all: else gold lines get green specks"""
    out = np.zeros((len(cells), 8), np.float32); near = np.empty(cells.shape[:2], np.uint8)
    for i in range(0, len(cells), 8192): near[i:i + 8192] = ((cells[i:i + 8192, :, None] - pal.astype(np.float32)) ** 2).sum(-1).argmin(-1)
    for c, least in LOUD.items(): out[:, c] = STRANGE * ((near == c).sum(1) < least)
    return out


def dither(cells, shared, pal):
    """Each cell's own best pattern (class 0-3 per pixel) and cell colour."""
    n = len(cells); thr = np.tile(BAYER, (2, 1)).reshape(-1)
    err = np.zeros((8, n), np.float32); pats = np.zeros((8, n, 32), np.uint8)
    for c in range(8):
        a, b, t, val, pen = mixes([*shared, c], pal)
        d = ((cells[:, :, None] - val.astype(np.float32)) ** 2).sum(-1) + pen.astype(np.float32)
        k = d.argmin(-1); err[c] = d.min(-1).sum(-1)
        pats[c] = np.where(t[k] > thr, b[k], a[k])
    c = err.argmin(0)
    return pats[c, np.arange(n)], c


def build_band(cells, shared, pal, ntiles, seed=0, iters=14):
    """k-medoids in a blurred perceptual space.

    -> tiles [ntiles, 32], then what `distances` needs: features and squared norms of all cells and
    of every tile in each of the 8 cell colours."""
    import torch
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    torch.manual_seed(seed); T = lambda x: torch.as_tensor(np.asarray(x), device=dev)
    n = len(cells); own, _ = dither(cells, shared, pal)
    # Feature = blurred pixels + a little of the sharp ones: dithering is judged
    # by the shade it makes, while edges still count.
    idx = np.arange(32).reshape(8, 4); blur = np.zeros((32, 32), np.float32)
    for y in range(8):
        for x in range(4):
            for dy, wy in ((-1, 1), (0, 2), (1, 1)):
                for dx, wx in ((-1, 1), (0, 2), (1, 1)):
                    blur[idx[y, x], idx[min(max(y + dy, 0), 7), min(max(x + dx, 0), 3)]] += wx * wy / 16
    F = T(np.concatenate([blur, np.eye(32, dtype=np.float32) * RAW_W]))          # 64 x 32
    feat = lambda px: (F @ px).flatten(-2)                                       # [..., 32, 3] -> [..., 192]
    cols = np.stack([pal[[*shared, c]] for c in range(8)]).astype(np.float32); C = T(cols)
    rend = lambda p: C[:, p.long()].movedim(0, -3)                               # [..., 32] -> [..., 8, 32, 3]
    X = feat(T(cells)); X2 = (X * X).sum(1); own_t = T(own); odd1 = T(strange(cells, pal))

    def assign(tiles):
        R = feat(rend(tiles)).flatten(0, 1); R2 = (R * R).sum(1)
        e = []; k = []; odd = odd1.repeat(1, len(tiles))
        for i in range(0, n, 8192):
            v, j = (R2 - 2 * X[i:i + 8192] @ R.T + odd[i:i + 8192]).min(1); e.append(v); k.append(j)
        return torch.cat(e) + X2, torch.cat(k)

    uniq, cnt = np.unique(own, axis=0, return_counts=True); order = np.argsort(-cnt)
    tiles = T(uniq[order[:ntiles // 2]])
    if len(uniq) <= ntiles: tiles = T(np.resize(uniq, (ntiles, 32)))
    while len(tiles) < ntiles:                    # seed the rest where the error is worst
        e, _ = assign(tiles); m = min(max(16, ntiles // 12), ntiles - len(tiles))
        tiles = torch.cat([tiles, own_t[torch.multinomial(e.clamp(min=0) + 1e-9, m)]])
    M, K = 96, 24
    for it in range(iters):
        e, k = assign(tiles); t = k // 8
        # sample up to M members per tile with one sort on (tile, random)
        r = torch.rand(n, device=dev); o = torch.argsort(t.float() + r * .999); ts = t[o]
        count = torch.bincount(t, minlength=ntiles); start = torch.cumsum(count, 0) - count
        pos = start[:, None] + torch.arange(M, device=dev) % count.clamp(min=1)[:, None]
        mem = o[pos.clamp(max=n - 1)]             # [tiles, M]
        cand = torch.cat([tiles[:, None], own_t[mem[:, :K]]], 1)
        R = feat(rend(cand)); R2 = (R * R).sum(-1)                               # [t, K+1, 8, 192]
        d = R2.flatten(1)[:, :, None] - 2 * torch.bmm(R.flatten(1, 2), X[mem].transpose(1, 2))
        cost = d.view(ntiles, K + 1, 8, M).min(2).values.mean(-1)
        tiles = torch.where((count > 0)[:, None], cand[torch.arange(ntiles, device=dev), cost.argmin(1)], tiles)
        dead = (count == 0).nonzero().flatten()
        if len(dead) and it < iters - 2: tiles[dead] = own_t[torch.multinomial(e.clamp(min=0) + 1e-9, len(dead))]
    # Tile 0 is black in every band: then a band edge that comes a little late cannot be seen in the dark.
    e, k = assign(tiles); black = (tiles == 0).all(1).nonzero().flatten()
    drop = int(black[0]) if len(black) else int(torch.bincount(k // 8, minlength=ntiles).argmin())
    tiles = torch.cat([torch.zeros_like(tiles[:1]), tiles[:drop], tiles[drop + 1:]])
    R = feat(rend(tiles)).flatten(0, 1); R2 = (R * R).sum(1)
    return tiles.cpu().numpy(), X, X2, R, R2, odd1


def distances(work, v):
    """Error of every cell of view v [cells] for every tile and colour [tiles * 8]."""
    X, X2, R, R2, odd, per = work; view = slice(v * per, (v + 1) * per)
    return R2 - 2 * X[view] @ R.T + X2[view, None] + odd[view].repeat(1, len(R2) // 8)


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
    t0 = time.time(); pal = palette_oklab(); r0, r1 = BANDS[b]; views = range(half * config.HALF * config.ASIDE, (half + 1) * config.HALF * config.ASIDE); V = load_cells("table", views)[:, r0:r1]; N = len(V); trio = np.load(BUILD / "enc" / "shared.npy")
    tiles, *features = build_band(V.reshape(-1, 32, 3), trio, pal, TILES[b]); band = (*features, (r1 - r0) * 40); per = band[-1]
    import torch; lit = json.loads((BUILD / "enc/lamps.json").read_text())
    def dists():
        for v in range(N):
            d = distances(band, v); wrong = torch.zeros(per, 8)
            for k, n, _ in lit[views[v]]:
                if r0 * 40 <= k < r1 * 40: wrong[k - r0 * 40] = 9; wrong[k - r0 * 40, config.LAMPS[n][1]] = 0
            yield d + wrong.to(d.device).repeat(1, TILES[b])
    k, e = choose(dists(), lambda kept, best: kept <= best * KEEP + .004)
    np.savez(BUILD / "enc" / f"band{half}{b}.npz", k=k, charset=(tiles.reshape(-1, 8, 4) << np.array([6, 4, 2, 0])).sum(-1).astype(np.uint8), error=e)
    print(f"half {half} band {b}  error {e / N / (r1 - r0) / 40:.4f} a cell  {time.time() - t0:.0f}s", flush=True)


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
        c = colors[v].copy(); g = charset[v // config.ASIDE // config.HALF]; Image.fromarray(decode(screens[v], c, g, shared)).save(BUILD / f"preview/{v:03d}.png")
        for n, lamp, _ in lit[v]: c[n] = 8 + config.LAMPS[lamp][2]
        if v % config.ASIDE == 3: Image.fromarray(decode(screens[v], c, g, shared)).save(BUILD / f"preview/{v:03d}.lit.png")       # and with all lamps on


def main():
    if sys.argv[1:]: return encode(int(sys.argv[1]), int(sys.argv[2]))
    from concurrent.futures import ProcessPoolExecutor
    enc = BUILD / "enc"; enc.mkdir(exist_ok=True); shared = np.array(config.SHARED, np.uint8); np.save(enc / "shared.npy", shared); views = range(config.ALONG * config.ASIDE)
    with ProcessPoolExecutor(6) as pool:
        lit = list(pool.map(lamps, views, chunksize=8)); (enc / "lamps.json").write_text(json.dumps(lit)); print("characters with lamps, most in a picture:", max(map(len, lit)), flush=True)
        for half in (0, 1):
            jobs = [subprocess.Popen([sys.executable, __file__, str(half), str(b)]) for b in range(4)]
            if any([p.wait() for p in jobs]): sys.exit(1)
        parts = [[np.load(enc / f"band{h}{b}.npz") for b in range(4)] for h in (0, 1)]; k = np.concatenate([np.concatenate([p["k"] for p in q], 1) for q in parts]); charset = np.zeros((2, 4, 256, 8), np.uint8)
        for q, c in zip(parts, charset):
            for a, p in zip(c, q): a[:len(p["charset"])] = p["charset"]
        np.savez(enc / "table.npz", screens=(k // 8).astype(np.uint8), colors=(k % 8 + 8).astype(np.uint8), charset=charset, shared=shared)
        d = BUILD / "preview"; d.mkdir(exist_ok=True); [f.unlink() for f in d.glob("*.png")]; list(pool.map(preview, [views[i::6] for i in range(6)]))


if __name__ == "__main__": main()
