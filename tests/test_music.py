import numpy as np, pytest
from machine import *
import music, sounds

DATA, SONGS = music.build(); NAMES = list(SONGS)


def written(g, joy=0):
    """The sound chip's registers that are written in a frame -> their last value"""
    g.sid.clear(); g.frame(joy); return dict(g.sid)
def frames_of(name, n):
    """The first n frames of a tune, over and over"""
    order, pages, again = SONGS[name]; out = b""; todo = list(order)
    while len(out) < n * 16: out += b"".join(DATA[p * 256:(p + pages) * 256] for p in todo); todo = order[again:]
    return [out[k * 16:k * 16 + 16] for k in range(n)]

def setting(g, name):
    """So far in the game that this tune is played"""
    g["level"] = {"KING": 0, "KING_2": 2}.get(name, 4); g["goals"] = 15 * (g["level"] == 4); g.word("fury", {"RAGNAROK": 1100, "RAGNAROK_2": 400}.get(name, 0))
@pytest.mark.parametrize("name", ("KING", "KING_2", "RAGNAROK", "RAGNAROK_2"))
def test_the_whole_tune_is_played_and_begins_again(name):
    g = Game(); order, pages, _ = SONGS[name]; n = min(len(order) * pages * 16, 2000 if name != "KING" else 9999) + 150; want = frames_of(name, n + 1); a = labels(); g.m[a["song"]] = 255; setting(g, name)
    for k in range(n):
        setting(g, name); w = written(g); f = want[k]
        assert [w.get(r, g.m[0xD400 + r]) for r in (0, 1, 5, 6, 4, 7, 8, 12, 13, 11, 14, 15, 19, 20, 18)] == list(f[:15]) and (w[3], w[10]) == (f[15] >> 4, f[15]), k


def test_the_right_tune():
    g = Game(); song = lambda: NAMES[g["song"]]; g.frames(3); assert song() == "KING"
    for name in ("KING_2", "RAGNAROK", "RAGNAROK_2", "KING"): setting(g, name); g.frames(4); assert song() == name
    speed = [SONGS[n][1] for n in ("KING", "KING_2", "RAGNAROK", "RAGNAROK_2")]; assert speed == sorted(set(speed), reverse=True)            # faster and faster
    g["tilted"] = 1; g["state"] = 1; g["lost"] = 1; g["timer"] = 60; g.frames(3); w = written(g); assert song() == "SILENCE" and w[11] == 0
    g["tilted"] = 0; g["state"] = 3; g["timer"] = 255; g["said"] = 200; heard = []
    for _ in range(5 * 96 + 100): heard.append(written(g)[11] & 1)
    assert song() == "OVER" and any(heard[:96]) and not any(heard[5 * 96 + 1:])


FX = {n: k + 1 for k, n in enumerate(sounds.EFFECTS)}; busy = lambda g: [g.m[labels()["v_what"] + 7 * v] for v in range(3)]
def silent():
    """A game with the music switched off"""
    g = Game(); g.frames(40); g.titles("music_switch"); g.frames(2); return g
def press_m(g): g.keys = (M_KEY,); g.frames(2); g.keys = (); g.frames(2)


@pytest.mark.parametrize("key", (LEFT, RIGHT, UP))
def test_the_knock_of_a_flipper_is_heard_at_once(key):
    g = Game(); g.frames(40); w = written(g, key); first = sounds.FLIP_MUSIC[0]; assert (w[4], w[5], w[6], w[1]) == (0x81, 0, first[5], first[3]) and 11 in w
    after = [written(g, key) for _ in range(8)]; assert after[-1][4] & 0xF0 == music.PULSE
    g = silent(); w = written(g, key); assert w[4] & 1 and w[18] & 1 and 11 not in w


def test_an_effect_takes_over_the_chords():
    g = Game(); g.frames(40); g.call("fx", a=FX["THUNDER"]); n = 0
    while n == 0 or busy(g)[2]: w = written(g); n += 1; assert not busy(g)[2] or w.get(19, 0) == 0 and w.get(20, 0xDA) == 0xDA and 11 in w
    assert n > 40; assert written(g)[18] & 0xF0


def test_with_music_a_voice_is_only_taken_by_the_flippers_and_the_effects():
    for name in FX:
        g = Game(); g.frames(40); g.call("fx", a=FX[name]); g.frame(); b = busy(g); assert not b[1] and bool(b[0]) == (name == "FLIP") and bool(b[2]) == (name != "FLIP" and sounds.EFFECTS[name][1] is not None), name


@pytest.mark.parametrize("name", FX)
def test_every_sound_of_the_machine_begins_and_ends(name):
    g = silent(); g["state"] = 1; g["lost"] = 1; g["timer"] = 255; g["said"] = 250; g.call("fx", a=FX[name]); g.frame(); want = [bool(sounds.EFFECTS[name][2].get(v)) for v in (1, 2, 3)]; assert [bool(b) for b in busy(g)] == want
    lengths = [0, 0, 0]; n = 0
    while any(busy(g)): lengths = [l + bool(b) for l, b in zip(lengths, busy(g))]; g.frame(); n += 1; assert n < 150
    steps, first, _ = sounds.build()
    for v in range(3):
        k = first[f"alone_{v + 1}"][FX[name] - 1]; total = 0
        while k: total += steps["len"][k] & 127; k = 0 if steps["len"][k] & 128 else k + 1
        assert lengths[v] == total, (v, lengths)
    g.frames(3); assert not any(g.m[0xD404 + 7 * v] & 1 for v in range(3))


def test_something_important_is_not_interrupted():
    g = silent(); g.call("fx", a=FX["ROAR"]); g.frame(); was = busy(g); g.call("fx", a=FX["TAP"]); g.call("fx", a=FX["FLIP"]); g.frame(); assert busy(g) == was and g["asked"] == 0
    for _ in range(9): g.call("fx", a=FX["TAP"])
    assert g["asked"] == 5; g.frame(); assert g["asked"] == 0


@pytest.mark.parametrize("music_on,voices", ((False, (0, 7)), (True, (14,))))
def test_the_rainbow_road_plays_its_fanfare_also_over_thunder(music_on, voices):
    g = Game() if music_on else silent(); g.frames(40); g.call("fx", a=FX["THUNDER"]); g.frames(5); g.call("fx", a=FX["RAIL"]); heard = []; want = [[step[2] | step[3] << 8 for step in horn] for horn in ((sounds.SECOND_HORN, sounds.FANFARE) if not music_on else (sounds.FANFARE,))]
    for _ in range(66): heard.append(written(g))
    for v, tune in zip(voices, want): assert [w[v] | w[v + 1] << 8 for w in heard if w.get(v + 4) == music.SAW | 1 and v in w and v + 1 in w] == tune


def test_m_switches_the_music_off_and_on():
    g = Game(); g.frames(20); press_m(g); assert g["quiet"] == 1 and g["song"] == 255 and g.m[0xD418] == 0x1F and g.m[0xD417] == 4; assert not {7, 8} & set(written(g)) or busy(g)[1]
    g.keys = (M_KEY,); g.frames(30); assert g["quiet"] == 0 and g.m[0xD418] == 15 and g.m[0xD417] == 0 and NAMES[g["song"]] == "KING"; g.keys = (); g.frames(2); assert g["quiet"] == 0      # held: only once
    press_m(g); g.call("game_init"); g.frames(3); assert g["quiet"] == 1               # it lasts


def test_fire_in_port_1_is_not_taken_for_m():
    """That joystick pulls the same lines as the keyboard, whichever row is asked for"""
    g = Game(); g.frames(20)
    for _ in range(3): g.port_1 = FIRE; g.frames(4); assert g["joy"] & FIRE; g.port_1 = 0; g.frames(4)
    assert not g["quiet"]; press_m(g); assert g["quiet"]


def test_the_rolling_ball_is_heard_only_while_it_rolls():
    def cutoff(speed):
        g = silent(); g.frames(60); heard = []
        for _ in range(12): g.word("vx", 0); g.word("vy", speed * 256); g["v_what"] = 0; g.titles("sound_frame"); heard.append(g.m[0xD412] & 1 and g.m[0xD416])
        return heard[-1]
    low, mid, high = (cutoff(v) for v in (4, 12, 28)); assert 0 < low < mid < high <= 0x60
    g = silent(); g.frames(120); g.sid.clear(); g.frames(20); assert g["rolling"] == 0 and g.m[0xD414] == 0                                       # it lies on the plunger
    g["lost"] = 1; g["state"] = 1; g["timer"] = 200; g.word("vy", 5000); g.frames(20); assert g["rolling"] == 0


def test_it_costs_little():
    g = silent(); worst = 0
    for name in FX: g.call("fx", a=FX[name]); worst = max([worst] + [g.titles("sound_frame") for _ in range(3)])
    print("sounds alone", worst); assert worst < 850, worst
    g = Game(); g.frames(5); worst = max(g.call("music_frame") for _ in range(3000)); assert worst < 480, worst; print("music", worst)


def test_every_bar_ends_in_time_and_the_envelopes_are_ready():
    f = np.frombuffer(DATA, np.uint8).reshape(-1, 16)
    assert not f[:, [2, 7, 12]].any() and not (f[:, [3, 8, 13]] & 15).any()       # attack, decay and release as fast as they can be
    for order, pages, _ in SONGS.values():
        for p in order: assert not (f[(p + pages) * 16 - 1, [4, 9, 14]] & 1).any()


@pytest.mark.parametrize("music_on,voice", ((False, 0), (True, 2)))
def test_every_letter_of_ragnarok_is_a_blow_of_the_hammer_and_then_he_roars(music_on, voice):
    g = Game() if music_on else silent(); g["goals"] = 15; g["level"] = 4; g.word("fury", 1000); g["omen"] = config.OMEN; g["logo_on"] = 1; blows = []; letters = []; roars = None; roar = sounds.build()[1]["with" if music_on else "alone_3"][FX["ROAR"] - 1]
    for n in range(185):
        g.sid.clear(); g.frame(); blows += [n] * ((voice * 7 + 4, 8) in g.sid); letters.append(bin(g.m[0xD015]).count("1"))
        if g.m[labels()["v_step"] + 14] == roar + 1 and roars is None: roars = n
        if len(letters) > 1 and letters[-1] > letters[-2]: assert blows[-1] == n, (n, blows, letters)
    assert max(letters) == 8 and len(blows) == 9 and {b - a for a, b in zip(blows[:8], blows[1:8])} == {16} and blows[8] == roars > blows[7] + 20
