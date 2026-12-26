import json, random, sys
import numpy as np, pytest
from machine import *
import config, mkcrt, physics

WAIT, EATEN, OVER = 1, 2, 3
LANE = (config.START[0] * 256, config.START[1] * 256)


def launch(g, frames=40):
    g.frames(5); g.frames(frames, DOWN); g.frame()
    return g


def player(g, held, rnd, skill=.3):
    """Presses the flipper the ball is near, not always at the right moment"""
    x, y = g.word("bx") / 256, g.word("by") / 256
    if g["rail"]: return 0
    if g["state"] or x > 115 and y > 228: return DOWN if not g["state"] and g["charge"] < held[2] else 0
    if y < 100: held[2] = rnd.randint(4, 26)
    for i in (0, 1): held[i] = max(0, held[i] - 1) or (12 if (208 < y < 236 or 95 < y < 118 and not 38 < x < 78) and (x < 58) == (i == 0) and rnd.random() < skill else 0)
    return LEFT * (held[0] > 0) + RIGHT * (held[1] > 0) + FIRE * (rnd.random() < .006)


@pytest.mark.parametrize("seed", range(4))
def test_the_c64_moves_the_ball_exactly_like_the_python_version(seed):
    rnd = random.Random(seed); g = Game(); frames = 0
    while frames < 12000:
        b = physics.Ball(rnd.uniform(20, 100), rnd.uniform(20, 130), rnd.randint(-6000, 6000), rnd.randint(-6000, 6000)); held = [0, 0]
        if physics.MAPS["near"][b.y >> 8, b.x >> 8]: continue
        b.gate = 1; b.tick = g["tick"]; b.pose = [g["pose"], g.m[labels()["pose"] + 1]]; g["gate"] = 1; g["lost"] = 0
        for n, v in zip(("bx", "by", "vx", "vy"), (b.x, b.y, b.vx, b.vy)): g.word(n, v)
        for _ in range(1000):
            for i in (0, 1): held[i] = max(0, held[i] - 1) or (10 if b.y > 85 * 256 and rnd.random() < .06 else 0)
            g["button"] = held[0] > 0; g.m[labels()["button"] + 1] = held[1] > 0
            b.frame(held[0] > 0, held[1] > 0); g.call("physics"); frames += 1
            assert (*g.ball, g["pose"], g["lost"]) == (b.x, b.y, b.vx, b.vy, b.pose[0], b.lost)
            if b.lost: break


@pytest.mark.parametrize("seed", range(6))
def test_whole_games(seed):
    """The ball stays on the table, never gets stuck, and is drawn where it is"""
    rnd = random.Random(seed); g = Game(); held = [0, 0, 24]; still = 0; score = tilts = was = bridges = eaten = on = saves = 0; cycles = []
    for n in range(9000):
        cycles.append(g.frame(player(g, held, rnd))); x, y, vx, vy = g.ball
        if g["state"] == OVER: break
        bridges += on and not g["rail"] and y > 180 * 256; on = g["rail"]; eaten += g["state"] == EATEN and g["timer"] == 100; saves += g["saving"] and g["timer"] == 60 and g["state"] == WAIT
        tilts += g["tilted"] and not was; was = g["tilted"]
        if g["lost"]: still = 0; continue
        assert 3 * 256 < x < (130 if on else 125) * 256 and 0 < y < 253 * 256
        still = still + 1 if abs(vx) + abs(vy) < 300 and x < 114 * 256 else 0; assert still < 250, f"stuck at {x / 256}, {y / 256}"
        px, py, s = config.seen(g["v_i"], g["v_j"], x / 256, y / 256, config.BALL + (physics.height(g.word("rs")) if on else 0)); at = g.shown()
        if at: assert abs(at[0] - px) < 3 and abs(at[1] - py) < (3.5 if on else 2.5), (n, at, px, py)
        else: assert not (0 < px < 320 and 0 < py < 170), f"hidden at {px}, {py}"
        now = points(g); assert now >= score; score = now
    print(f"\nseed {seed}: {n / 50:.0f} seconds, score {score}, tilts {tilts}, bridges {bridges}, eaten {eaten}, saved {saves}, goals {g["goals"]:04b}, runes {g["runes"]:06b}, hammer {g["struck"]}, cycles 99% {sorted(cycles)[len(cycles) * 99 // 100]} most {max(cycles)}")
    assert score > 0 and max(cycles) < 20000 and sorted(cycles)[len(cycles) * 99 // 100] < 13000


@pytest.mark.parametrize("side,key", ((0, LEFT), (1, RIGHT), (0, UP), (1, UP)))
def test_a_flipper_moves_in_the_frame_of_the_press(side, key):
    g = Game(); g.frames(30); pose = lambda: g.m[labels()["pose"] + side]; y = lambda: g.m[0xD007 + 4 * side], g.m[0xD009 + 4 * side]
    shapes = lambda: [bytes(g.m[0x4000 + 64 * g.m[labels()['at_shape'] + 2 * k]:][:128]) for k in (side, side + 2)]      # of the upper and of the lower one
    assert pose() == 0; before = shapes(); g.frame(key); assert pose() == 4 and all(a != b for a, b in zip(shapes(), before))      # and it is drawn at once
    g.frames(2, key); assert pose() == config.POSES - 1
    g.frames(20, key); assert pose() == config.POSES - 1; g.frames(6); assert pose() == 0


def test_both_flippers_and_shift_keys():
    g = Game(); g.frames(5); g.frames(4, LEFT | RIGHT); assert g["pose"] == g.m[labels()["pose"] + 1] == 11
    g = Game(); g.keys = (LEFT_SHIFT,); g.frames(4); assert (g["pose"], g.m[labels()["pose"] + 1]) == (11, 0)
    g = Game(); g.keys = (RIGHT_SHIFT,); g.frames(4); assert (g["pose"], g.m[labels()["pose"] + 1]) == (0, 11)


def test_when_you_press_decides_where_it_goes():
    def shot(t):
        b = physics.Ball(20, 190)
        for i in range(200):
            b.frame(t <= i < t + 12, 0)
            if i > t and b.y < 140 * 256: return b.x / 256
    x = [shot(t) for t in range(34, 44)]; hit = [v for v in x if v]; print(x); assert len(hit) >= 7 and max(hit) - min(hit) > 30


@pytest.mark.parametrize("pull", (4, 12, 20, 28, 40, 90))
def test_every_launch_works_out(pull):
    """Too weak: it comes back to the plunger. Else it gets on the table, and cannot come back into the lane"""
    g = launch(Game(), pull); assert g["charge"] == 0 and g.signed("vy") < -3000
    for n in range(1500):
        g.frame()
        if g["gate"] or g["lost"]: break
        if n > 60 and g.word("by") > 230 * 256 and abs(g.signed("vy")) < 200: break
    if pull > 12: assert g["gate"]
    while g["gate"] and not g["lost"] and n < 4000: g.frame(); n += 1; assert not (g.word("bx") > 116 * 256 and g.word("by") > 70 * 256)


def test_a_game_ends_and_starts_again():
    g = Game(); g["score"] = 0x50; g.frames(3); balls = [g["ball_no"]]
    for _ in range(3):
        g.word("bx", 58 * 256); g.word("by", 250 * 256); g.word("vy", 3000); g["gate"] = 1; g["fresh"] = 0; g.frames(90); balls.append(g["ball_no"])
    assert balls == [3, 2, 1, 0] and g["state"] == OVER and g["score"] == 0x50; g.frames(30); assert g["state"] == OVER
    g.frame(FIRE); assert g["state"] == 0 and g["ball_no"] == 3 and g["score"] == 0; g.frames(2); assert not g["lost"]


def test_every_picture_obeys_the_c64():
    d = np.load(config.BUILD / "enc/table.npz"); assert d["screens"].shape == (280, 920) and d["screens"][:, :160].max() < 196 and set(d["colors"].ravel()) <= set(range(8, 16)) and d["charset"].shape == (2, 4, 256, 8)


def said(g, screen=0x4000): return ["".join(" " if c == 0 else "ABCDEFGHIJKLMNOPQRSTUVWXYZ!"[c - config.LETTER] for c in g.m[screen + a:screen + a + 14]).strip() for a in (26, 66)]
def points(g): a = labels()["score"]; return int(bytes(g.m[a:a + 3][::-1]).hex())


def in_play(x=58, y=150, vx=0, vy=0):
    g = Game(); g.frames(3); g["gate"] = 1; g["fresh"] = 0; g.word("bx", x * 256); g.word("by", y * 256); g.word("vx", vx); g.word("vy", vy); g.frame(); return g


@pytest.mark.parametrize("x,keys,way", ((8, 0, 1), (108, 0, -1), (54, 0, -1), (62, 0, 1), (50, LEFT, -1), (66, RIGHT, 1), (66, LEFT, -1)))
def test_a_nudge_pushes_the_ball(x, keys, way):
    g = in_play(x, 170); before = g.ball; g.frame(FIRE | keys); after = g.ball
    assert (after[2] - before[2]) * way > 900 and after[3] - before[3] < -1000 and g["jolt"] > 0; g.frames(12, FIRE); assert g["jolt"] == 0 and not g["tilted"]


def test_nudging_too_much_wakes_jotun():
    g = in_play(58, 60)
    for k in range(3): g["by"] = 0; g.word("by", 60 * 256); g.frame(FIRE); assert g["tilted"] == (k == 2); g.frames(5)
    assert g["lost"] and said(g)[0] == "T I L T"
    g.frames(5, LEFT | RIGHT); assert g["pose"] == 0                                                        # the flippers are dead
    g.frames(60); assert (g["v_i"], g["v_j"]) == (39, 3); burning = {g.m[0xD800 + 80 + k] for k in mkcrt.eyes()}; assert len(burning) == 1 and burning <= {9, 10, 15}
    g.frames(70); assert g["ball_no"] == 2 and not g["tilted"] and not g["lost"] and said(g)[0] != "T I L T"; g.frames(5, LEFT); assert g["pose"] == 11


def test_slow_nudging_is_allowed():
    g = in_play(58, 60)
    for _ in range(6): g.word("by", 60 * 256); g.word("vy", 0); g.frame(FIRE); [(g.word("by", 60 * 256), g.word("vy", 0), g.frame()) for _ in range(200)]
    assert not g["tilted"]


def test_after_a_tilt_on_the_last_ball_you_can_play_again():
    g = in_play(58, 60); g["ball_no"] = 1; g["tilt"] = 250; g.frame(FIRE); assert g["tilted"]; g.frames(140); assert g["state"] == OVER; g.frame(FIRE); assert g["state"] == 0 and g["ball_no"] == 3


def test_the_two_pairs_of_flippers_never_share_a_line():
    """They are the same four sprites: the upper ones have to be done before line 145, the lower ones begin after it"""
    for i in range(config.FLIPPER_PLACES):
        for j in range(config.ASIDE):
            g = Game(); g["cam_i"] = 0; g["v_i"], g["v_j"] = i, j; at = labels()["at_y"]
            for key in (0, LEFT | RIGHT):
                g["view_new"] = 1
                for f in range(4): g["pose"] = 11 * (key > 0); g.m[labels()["pose"] + 1] = 11 * (key > 0); g.call("draw_flipper", x=f)
                assert all(y + 21 < 144 for y in g.m[at:at + 4]) and all(y > 150 for y in g.m[at + 4:at + 8]), (i, j, list(g.m[at:at + 8]))


def test_over_the_bridge():
    """Up the rainbow and down the rails to the right flipper; seen all the way"""
    g = in_play(76, 95, 0, -5000); seen = 0; n = 0
    while not g["rail"]: g.frame()
    while g["rail"]:
        g.frame(); n += 1; at = g.shown(); seen += at is not None and 0 < at[0] < 320 and 0 < at[1] < 180
        assert n < 200
    assert n > 60 and seen > n * .97 and g["crossed"] == 1 and points(g) == 3000 and said(g)[0] == "BRIDGE CROSSED"; x, y = g.ball[:2]; assert abs(x / 256 - 95.5) < 1 and y > 180 * 256
    for _ in range(2): g.word("bx", 76 * 256); g.word("by", 95 * 256); g.word("vx", 0); g.word("vy", -5000); g.frames(130)
    assert g["goals"] == 2 and said(g, 0xC400)[0] == "THE BRIDGE" and g["crossed"] == 3


@pytest.mark.parametrize("speed", (1200, 2200, 3000))
def test_too_slow_for_the_bridge(speed):
    g = in_play(76, 95, 0, -speed); been = 0
    for _ in range(120): g.frame(); been |= g["rail"]
    assert not g["rail"] and g["crossed"] == 0 and (been or speed < 2000) and g.word("by") > 88 * 256


def test_jotun_swallows_the_ball_and_spits_it_out():
    g = in_play(59, 22, 0, -4000); g.frames(12); assert g["state"] == EATEN and g["goals"] == 8 and said(g)[0] == "SWALLOWED!" and g.shown() is None
    g.frames(60); assert (g["v_i"], g["v_j"]) == (39, 3); g.frames(60); assert g["state"] == 0 and not g["lost"] and g.word("by") > 14 * 256 and g["ball_no"] == 3


def test_runes_hammer_and_ragnarok():
    g = in_play()
    for k, (x, y) in enumerate(config.STONES):
        left = x == config.LEFT; g.word("bx", (12 if left else 104) * 256); g.word("by", y * 256); g.word("vx", -4000 if left else 4000); g.word("vy", 0); g.frames(5); assert bin(g["runes"]).count("1") == k + 1, k
    assert g["goals"] == 1; g["goals"] = 11
    for k in range(3): g.word("bx", 50 * 256); g.word("by", 142 * 256); g.word("vx", 0); g.word("vy", -5000); g.frames(12)
    assert g["goals"] == 15 and g.word("fury") > 900 and said(g) == ["RAGNAROK!", "FIVE TIMES ALL"]
    before = points(g); g.word("bx", 42 * 256); g.word("by", 97 * 256); g.word("vx", 0); g.word("vy", -4000); g["hit"] = 0
    while points(g) == before: g.frame()
    assert (points(g) - before) % 500 == 0; g.word("fury", 1); g.frames(4); assert g["goals"] == g["runes"] == g["struck"] == 0


def test_a_ball_that_is_lost_at_once_is_given_back():
    g = Game(); g.frames(3); g.word("bx", 58 * 256); g.word("by", 150 * 256); g.frame(); assert g["save"] > 190
    for n in range(2): g.word("bx", 58 * 256); g.word("by", 249 * 256); g.word("vy", 3000); g["gate"] = 1; g.frames(85); assert g["ball_no"] == 3 - n; g.word("bx", 58 * 256); g.word("by", 150 * 256); g.frame()
    

def test_the_lamps_change_colour_where_they_are_seen():
    g = in_play(); g["runes"] = 0b101; g.frames(5); col = lambda n: g.m[labels()["lamp_col"] + n]
    assert [col(n) for n in range(6)] == [8 + config.LAMPS[n][1 + (n in (0, 2))] for n in range(6)] and g["lamp_dirty"]
    lit = json.loads((config.BUILD / "enc/lamps.json").read_text()); colors = np.load(config.BUILD / "enc/table.npz")["colors"]
    for v, cells in enumerate(lit): assert all(colors[v][k] == 8 + config.LAMPS[n][1] for k, n, _ in cells)
    for n in range(len(config.LAMPS)): assert sum(any(c[1] == n for c in cells) for cells in lit) > 60, n


@pytest.mark.parametrize("v", (3, 100, 139, 140, 200, 276))
def test_the_main_program_draws_the_picture_with_its_lamps(v):
    g = in_play(); g["n_i"], g["n_j"] = v // 7, v % 7; page = 0xC4 if v >= 140 else 0x44; a = labels()["lamp_col"]; g.m[a:a + 18] = bytes(range(8, 26)); g.call("find_picture"); g["dst_base"] = page; g.call("draw_screen"); g.call("draw_colors")
    d = np.load(config.BUILD / "enc/table.npz"); want = d["colors"][v].copy(); lit = json.loads((config.BUILD / "enc/lamps.json").read_text())[v]
    for k, n, _ in lit: want[k] = 8 + n
    assert bytes(g.m[page * 256 + 80:page * 256 + 1000]) == d["screens"][v].tobytes() and bytes(g.m[0xD850:0xD850 + 920]) == want.tobytes()


@pytest.mark.parametrize("x,vx,vy", [(x, vx, vy) for x in (8, 108) for vx, vy in ((0, 0), (900, 3000), (-900, 6000))])
def test_a_ball_lost_at_the_side_rolls_to_the_hole_in_the_middle(x, vx, vy):
    g = in_play(x, 180, vx, vy); path = []
    while not g["lost"]: g.frame(); path.append((g.word("bx") / 256, g.word("by") / 256)); assert len(path) < 300
    assert 50 < path[-1][0] < 66 and len(path) > 20 and max(b[1] - a[1] for a, b in zip(path, path[1:])) < 8, path[-1]
    assert any(20 < px < 40 and 222 < py < 242 for px, py in (p if x < 58 else (116 - p[0], p[1]) for p in path))        # on the way it is under the flipper


def test_a_nudge_after_the_bridge_or_the_mouth_is_an_ordinary_one():
    """The tilt sinks there too, and holding fire all the time is not a new press"""
    g = in_play(59, 22, 0, -4000); g["tilt"] = 200; g["fire_old"] = 16; g.frames(120, FIRE); assert g["state"] == 0 and not g["tilted"] and g["tilt"] < 160
    g.frame(); g.word("by", 60 * 256); g.frame(FIRE); assert g["jolt"] and not g["tilted"]


def test_the_end_of_the_game_stays_until_fire_is_pressed_again():
    g = in_play(58, 250, 0, 3000); g["ball_no"] = 1; a = labels()["score"]; g.m[a + 1] = 0x50; g.frames(200, FIRE)
    assert g["state"] == OVER and points(g) >= 5000 and said(g)[0] == "GAME OVER"; g.frames(3); g.frame(FIRE); assert g["state"] == 0 and points(g) == 0


def test_ragnarok_is_not_announced_longer_than_it_lasts():
    g = in_play(); g["goals"] = 15; g.word("fury", 30); g["said"] = 1; seen = 0
    for _ in range(90): g.word("bx", 58 * 256); g.word("by", 60 * 256); g.word("vx", 0); g.word("vy", 0); g.frame(); seen += said(g)[0] == "RAGNAROK!"
    assert 40 < seen < 75 and g.word("fury") == 0 and said(g)[0] != "RAGNAROK!"


def test_each_stone_lights_its_own_rune():
    """Wherever it is hit, and from any side; and the post of the bridge is not the hammer"""
    rnd = random.Random(5); wrong = missed = 0
    for n in range(150):
        k = n % 6; x, y = config.STONES[k]; left = x == config.LEFT; at = rnd.uniform(-5, 5); fast = rnd.randint(3000, 7000); up = rnd.randint(-3000, 3000)
        if not n: g = in_play()
        g["runes"] = g["goals"] = 0; g.word("bx", (13 if left else 103) * 256); g.word("by", round((y + at) * 256)); g.word("vx", -fast if left else fast); g.word("vy", up)
        hit = None
        for _ in range(4):
            if g["runes"]: break
            g.frame()
            if g["hit"] & 1: hit = min(range(3), key=lambda i: abs(config.STONES[i][1] - g["hit_y"] - .5)) + 3 * (not left)
        missed += hit is not None and not g["runes"]; wrong += g["runes"] not in (0, 1 << (hit or 0))
    assert wrong == 0 and missed < 8, (wrong, missed)
    g = in_play(63, 113, 0, -5000); g.frames(4); assert g["struck"] == 0


def test_space_is_fire():
    g = Game(); g.frames(5); g.frame(); assert not g["joy"]; g.keys = (SPACE,); g.frame(); assert g["joy"] == FIRE and not g["button"]; g.frames(30); assert g["charge"] > 20
