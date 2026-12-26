import numpy as np, pytest
from machine import *
import music

DATA, SONGS = music.build(); NAMES = list(SONGS)


def written(g, joy=0):
    """The sound chip's registers that are written in a frame -> their last value"""
    g.sid.clear(); g.frame(joy); return dict(g.sid)
def frames_of(name, n):
    """The first n frames of a tune, over and over"""
    order, pages, again = SONGS[name]; out = b""; todo = list(order)
    while len(out) < n * 16: out += b"".join(DATA[p * 256:(p + pages) * 256] for p in todo); todo = order[again:]
    return [out[k * 16:k * 16 + 16] for k in range(n)]

def test_the_whole_tune_is_played_and_begins_again():
    g = Game(); n = 28 * 96 + 200; want = frames_of("SAGA", n + 1); a = labels(); g.m[a["song"]] = 255
    for k in range(n):
        w = written(g); f = want[k]
        assert [w[r] for r in (0, 1, 5, 6, 4, 7, 8, 12, 13, 11, 14, 15, 19, 20, 18)] == list(f[:15]) and (w[3], w[10]) == (f[15] >> 4, f[15]), k


def test_the_right_tune():
    g = Game(); song = lambda: NAMES[g["song"]]; g.frames(3); assert song() == "SAGA"
    g["goals"] = 15; g.word("fury", 200); g.frame(); assert song() == "RAGNAROK"; g["goals"] = 0; g.word("fury", 0); g.frame(); assert song() == "SAGA"
    g["tilted"] = 1; g["state"] = 1; g["lost"] = 1; g["timer"] = 60; w = written(g); assert song() == "SILENCE" and w[11] == 0
    g["tilted"] = 0; g["state"] = 3; g["timer"] = 255; g["said"] = 200; heard = []
    for _ in range(4 * 96 + 100): heard.append(written(g)[11] & 1)
    assert song() == "OVER" and any(heard[:96]) and not any(heard[4 * 96 + 1:])


@pytest.mark.parametrize("key,voice", ((LEFT, 0), (RIGHT, 0)))
def test_the_knock_of_a_flipper_is_heard_at_once(key, voice):
    g = Game(); g.frames(40); w = written(g, key); assert (w[4], w[5], w[6]) == (0x81, 2, 0) and 11 in w
    assert 4 not in written(g, key); after = [written(g, key) for _ in range(8)]; assert after[-1][4] & 0xF0 == music.PULSE


def test_an_effect_takes_over_the_chords():
    g = Game(); g.frames(40); g.call("fx", a=9); n = 0            # thunder
    while g["fx_no"]: w = written(g); n += 1; assert g["fx_no"] == 0 or w.get(19, 0) == 0 and w.get(20, 0xDA) == 0xDA and 11 in w
    assert n > 40; assert written(g)[18] & 0xF0


def test_it_costs_little():
    g = Game(); g.frames(5); worst = max(g.call("music_frame") for _ in range(3000)); assert worst < 480, worst; print("music", worst)


def test_every_bar_ends_in_time_and_the_envelopes_are_ready():
    f = np.frombuffer(DATA, np.uint8).reshape(-1, 16)
    assert not f[:, [2, 7, 12]].any() and not (f[:, [3, 8, 13]] & 15).any()       # attack, decay and release as fast as they can be
    for order, pages, _ in SONGS.values():
        for p in order: assert not (f[(p + pages) * 16 - 1, [4, 9, 14]] & 1).any()
