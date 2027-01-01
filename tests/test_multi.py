"""Ragnarok brings more balls. The game's own code in the simulator."""
import random
import pytest
from machine import *

L = labels(); MORE = config.EXTRA


def ragnarok(at=(60, 130), v=(0, -1500)):
    """A game where Ragnarok has just begun, all the balls are out"""
    g = Game(); g["ball_no"] = 3; g["saving"] = 0; g.frames(5); main(g, at, v); g["gate"] = 1; g["fresh"] = 0; g["save"] = 0
    g["goals"], g["level"] = 14, 3; g.call("done", x=0)
    for f in range(400):
        step(g)
        if g["omen"] > 0: main(g, at, v)
        if len(others(g)) == MORE and g["glow"]: return g
    raise AssertionError("they did not come")


def step(g, joy=0):
    if g["logo_due"]: g.titles("load_logo")
    return g.frame(joy)


def main(g, at, v=(0, 0)):
    for n, k in zip(("bx", "by", "vx", "vy"), (*[int(a * 256) for a in at], *v)): g.word(n, k)


def other(g, k, at, v=(0, 0)):
    for n, value in enumerate((*[int(a * 256) for a in at], *v)): value &= 0xFFFF; g.m[(a := L["ex_ball"] + k + 2 * MORE * n)], g.m[a + MORE] = value & 255, value >> 8


def one(g, k, n):
    a = L["ex_ball"] + k + 2 * MORE * n; v = g.m[a] | g.m[a + MORE] << 8; return v - 65536 * (v > 32767)


def others(g): return [*config.more_balls(g.m, L)]


def test_ragnarok_brings_two_more_and_all_are_seen():
    g = ragnarok(); main(g, (30, 170)); other(g, 0, (64, 175)); other(g, 1, (90, 165)); g["w_i"] = g["v_i"]
    for _ in range(80): main(g, (30, 170)); other(g, 0, (64, 175)); other(g, 1, (90, 165)); step(g)
    assert g["ball_on"] == 0b10000111
    xs = [g.m[0xD000 + 2 * k] + 256 * (g.m[0xD010] >> k & 1) for k in (0, 2, 7)]; assert xs == sorted(xs) and xs[2] - xs[0] > 60


def test_the_turn_is_only_over_with_the_last_ball():
    g = ragnarok(); turn = g["ball_no"]
    main(g, (64, 251), (0, 3000)); other(g, 0, (30, 150)); other(g, 1, (90, 150)); step(g)
    assert g["state"] == 0 and len(others(g)) == MORE - 1 and g.word("by") < 200 * 256          # another one took its place
    k = others(g)[0]; other(g, k, (64, 251), (0, 3000)); step(g); assert g["state"] == 0 and not others(g)
    step(g); assert not g["glow"] and not g["multi"] and [g.m[0xD027 + n] & 15 for n in (0, 1, 2, 7)] == [1, 11, 15, 0]    # an ordinary ball
    main(g, (64, 251), (0, 3000)); step(g); assert g["state"] == 1 and g["ball_no"] == turn


def test_two_balls_hit_each_other():
    g = ragnarok(); main(g, (50, 190), (1000, 0)); other(g, 0, (56, 190), (-800, 0)); other(g, 1, (30, 150)); step(g)
    assert g.signed("vx") < -600 and one(g, 0, 2) > 800
    a = g.signed("vx"); step(g); assert g.signed("vx") <= a + 20                                       # and not again on their way apart


def test_the_giant_spits_it_out_at_once():
    g = ragnarok(); other(g, 0, (config.MOUTH_AT[0], config.MOUTH_AT[1]), (0, -2500)); other(g, 1, (30, 170)); main(g, (90, 170))
    for _ in range(6): step(g); assert g["state"] == 0
    assert len(others(g)) == MORE


def test_the_game_waits_for_the_colours():
    g = ragnarok(); main(g, (60, 120), (500, 500)); g["painting"] = 1; before = g.word("bx"), g.word("by"); cycles = step(g)
    assert g["owed"] == 2 and (g.word("bx"), g.word("by")) == before and cycles < 6000
    g["painting"] = 0; g.call("rest_now"); assert g["owed"] == 0 and not g["busy"] and (g.word("bx"), g.word("by")) != before


def test_a_ball_that_falls_back_on_the_plunger_can_be_launched():
    g = ragnarok(); main(g, (64, 150)); other(g, 0, (120.5, 236)); other(g, 1, (90, 150)); step(g)
    assert g.word("bx") > 115 * 256 and not g["gate"] and len(others(g)) == MORE                      # it is the plunger's ball now
    for k in range(60): [other(g, n, (40 + 40 * n, 120)) for n in others(g)]; step(g, DOWN)
    assert g["charge"] and g["state"] == 0
    for k in range(200):
        [other(g, n, (40 + 40 * n, 120)) for n in others(g)]; step(g)
        if g["gate"] and g.word("bx") < 100 * 256: return
    raise AssertionError("the gate was closed for it")


def test_a_ball_in_the_lane_can_be_launched_while_the_others_play():
    g = ragnarok(); g.word("bx", 120 * 256); g.word("by", 237 * 256); g.word("vx", 0); g.word("vy", 0); g["gate"] = 0
    for k in range(50): step(g)
    assert not g["gate"] and g.word("bx") > 115 * 256
    for k in range(40): [other(g, n, (40 + 40 * n, 120)) for n in others(g)]; step(g, DOWN)
    for k in range(200):
        [other(g, n, (40 + 40 * n, 120)) for n in others(g)]; step(g)
        if g["gate"]: return
    raise AssertionError("it fell back")


@pytest.mark.parametrize("seed", range(3))
def test_ragnaroks_with_a_robot(seed):
    rnd = random.Random(seed); most = 0
    for _ in range(2):
        g = ragnarok((rnd.uniform(20, 90), 130), (rnd.randint(-900, 900), -1500)); held = [0, 0]
        for f in range(8000):                     # (a good one can last some minutes)
            balls = [(g.word("bx") / 256, g.word("by") / 256)] + [*config.more_balls(g.m, L).values()]; assert all(-2 < x < 134 and 0 <= y < 256 for x, y in balls), (f, balls)
            for i in (0, 1): held[i] = max(0, held[i] - 1) or (12 if config.flip_now(balls, i) and rnd.random() < .2 else 0)
            most = max(most, step(g, 4 * (held[0] > 0) + 8 * (held[1] > 0)))
            if g["state"] == 1: break
        assert g["state"] == 1 and not g["glow"] and not g["multi"], "never over"
    print("most cycles", most)


@pytest.mark.parametrize("balls", (0, 1))
def test_the_running_light_goes_through_all_the_lamps(balls):
    """Every lamp goes dark in its turn in Ragnarok, also when several balls are out and the lamps are painted half as often"""
    g = Game(); g.word("fury", 900); dark = set()
    for n in range(0, 256):
        if n & g.m[labels()["lamps_each"] + balls] != 1: continue
        g["glow"] = balls; g["frames"] = n; g["lamp_dirty"] = 0; g.titles("show_lamps"); a = labels()["lamp_new"]; dark |= {k for k in range(len(config.LAMPS)) if g.m[a + k] == g.rd(labels()["lamp_off"] + k)}
    assert dark == set(range(len(config.LAMPS)))
