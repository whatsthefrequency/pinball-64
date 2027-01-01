import pytest
from machine import *
import config, mkcrt, music
from test_game import in_play, points, said

OVER, NAME, TITLE = 3, 4, 5; at = lambda g, name, n: bytes(g.m[labels()[name]:labels()[name] + n])
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
names = lambda g: ["".join(LETTERS[c] for c in at(g, "best_name", 9)[k:k + 3]) for k in (0, 3, 6)]
scores = lambda g: [int("".join(f"{b:02x}" for b in at(g, "best_score", 9)[k:k + 3][::-1])) for k in (0, 3, 6)]


def title():
    """The machine has been switched on, and the main program has loaded the logo"""
    g = Game(); g.titles("title_boot"); g.frames(3); assert g["logo_due"] and not g["logo_on"] and not g.m[0xD015]; g.titles("load_logo"); return g
def lose(score, g=None):
    """The last ball is lost with this score"""
    g = g or title(); g["state"] = 0; g["logo_on"] = 0; g["low_on"] = 0; g["ball_no"] = 1; g["lost"] = 1; g["state"] = 1; g["timer"] = 1; g["saving"] = 0
    for k in range(3): g.m[labels()["score"] + k] = int(f"{score:06d}"[4 - 2 * k:6 - 2 * k], 16)
    g.frame(); return g
def press(g, key): g.frame(key); g.frames(2)


def test_the_camera_sails_over_the_whole_table_and_the_best_are_shown():
    g = title(); seen = set(); best = set(); worst = 0
    for _ in range(1500): worst = max(worst, g.frame()); seen.add((g["v_i"], g["v_j"])); best.add((g["ball_no"], points(g), said(g)[1])); assert g["state"] == TITLE and g.m[0xD015] == 63 and g["low_on"] == 128
    assert {i for i, _ in seen} == set(range(config.ALONG)) and {j for _, j in seen} == set(range(7)) and len(seen) > 100
    assert {(1, 30000, "RECORD BY ODI"), (2, 20000, "RECORD BY THO"), (3, 10000, "RECORD BY LOK")} <= best and worst < 5500, (best, worst)


def test_who_made_it_and_when_take_turns_below_the_picture():
    g = title(); g.frames(2); seen = {}
    for f in range(0, 512, 32):
        g.word("frames", f); g.titles("title_credit"); m = g.m; first = m[0x43F8]; assert m[0xD015] == m[0xD01D] == 7 and m[0xD01C] == m[0xD010] == 0 and all([m[a + k] for k in range(3)] == [first, first + 1, first + 2] for a in (0x43F8, 0x47F8, 0x83F8, 0x87F8, 0xC3F8, 0xC7F8))
        for bank in (0x4000, 0x8000, 0xC000): seen.setdefault(f & 255, set()).add(bytes(m[bank + first * 64:bank + first * 64 + 192]))
    made = mkcrt.logo.sprites()[2]; assert all(seen[f] == {made[f >= 128]} for f in seen)


def test_fire_begins_a_game_once_the_logo_is_there():
    g = Game(); g.titles("title_boot"); press(g, FIRE); assert g["state"] == TITLE; g.titles("load_logo"); g.frame(FIRE)
    assert g["state"] == 0 and g["ball_no"] == 3 and points(g) == 0 and not g["logo_on"] and [g.m[a] for a in (0xD017, 0xD01D, 0xD01C)] == [0, 0, 0x78]
    g.frames(3); assert g["low_on"] == (g["v_i"] < config.FLIPPER_PLACES) and g.m[0xD015] & 0x78 == 0x78 and said(g)[0] == "HOLD TO LAUNCH"
    for f in range(4): assert g.m[labels()["slot_shape"] + g.m[labels()["front"] + f]] != 255 or f > 1 and not g["low_on"]


@pytest.mark.parametrize("score,place", ((30010, 0), (30000, 1), (20500, 1), (10010, 2), (10000, 3), (9990, 3), (990000, 0)))
def test_who_is_one_of_the_best(score, place):
    g = lose(score); before = names(g), scores(g); assert g["state"] == (NAME if place < 3 else OVER)
    if place == 3: return
    assert said(g)[1][:9] == "YOUR NAME" or g["say_due"]; press(g, 0)
    for _ in range(10): press(g, RIGHT); g.frames(2)                                              # K
    press(g, FIRE); [press(g, RIGHT) for _ in range(4)]; press(g, FIRE); press(g, LEFT); assert at(g, "name", 3) == bytes((10, 4, 25)); [press(g, RIGHT) for _ in range(14)]; g.frame(); assert said(g) == ["WELL PLAYED!", "YOUR NAME  KEN"]
    press(g, FIRE); assert g["state"] == TITLE
    want = [list(b) for b in before]; want[0].insert(place, "KEN"); want[1].insert(place, score); assert (names(g), scores(g)) == (want[0][:3], want[1][:3])


def test_a_key_that_is_held_goes_on_through_the_letters():
    g = lose(50000); g.frames(3, RIGHT); assert g["name"] == 1; g.frames(14, RIGHT); assert g["name"] == 1; g.frames(30, RIGHT); assert 5 <= g["name"] <= 7


def test_after_the_game_the_title_comes_back():
    g = lose(500); g.frames(400); assert g["state"] == OVER; g.frames(250); assert g["state"] == TITLE and g["logo_due"] and list(music.SONGS)[g["song"]] == "KING"


def test_the_list_lasts_from_game_to_game():
    g = lose(40000); [press(g, FIRE) for _ in range(3)]; g.titles("load_logo"); g.frames(2); press(g, FIRE); assert g["state"] == 0 and names(g) == ["AAA", "ODI", "THO"]


@pytest.mark.parametrize("score", (0, 50000))
def test_the_colours_of_ragnarok_end_with_the_game(score):
    g = title(); g["level"] = 4; g["goals"] = 15; g.word("fury", 500); lose(score, g); assert g["state"] in (OVER, NAME) and g["level"] == 0 == g.word("fury")


def test_the_bar_shows_how_far_the_plunger_is_pulled():
    g = Game(); g.frames(5); block = config.LETTER + 27; row = lambda s: list(g.m[s + 66:s + 80]); worst = 0
    for n in range(1, 40):
        worst = max(worst, g.frame(FIRE if n % 2 else DOWN)); full = (min(n, 26) + 1) // 2; soft = (config.SOFT_PULL + 1) // 2; assert g["charge"] == min(n, 26)
        assert all(row(s) == [block] * 13 + [0] for s in (0x4000, 0x4400, 0x8000, 0x8400, 0xC000, 0xC400)) and said(g)[0] == "POWER" and list(g.m[0xD842:0xD84F]) == [6 if k >= full else 7 if k >= soft else 5 for k in range(13)], n
    g.frames(30); assert g.signed("vy") < 0 or g["gate"]; assert said(g)[0] == "POWER"                      # it stays for a while
    g.frames(90); assert said(g)[0] != "POWER" and block not in row(0x4000) and set(g.m[0xD842:0xD850]) == {1} and worst < 7300, worst


def test_the_title_says_how_to_switch_the_music():
    g = title(); seen = set()
    for _ in range(600): g.frame(); seen.add(tuple(said(g)))
    assert ("M OR STICK UP", "MUSIC IS ON") in seen and len({b for a, b in seen if a == "FIRE OR SPACE"}) == 3
    g.frame(UP); g.frames(3); assert g["quiet"] == 1 and said(g) == ["M OR STICK UP", "MUSIC IS OFF"] and g["state"] == TITLE; g.frames(30, UP); assert g["quiet"] == 0 and said(g)[1] == "MUSIC IS ON"; g.frames(2)
    g.keys = (M_KEY,); g.frames(5); g.keys = (); g.frames(2); assert g["quiet"] == 1 and said(g)[1] == "MUSIC IS OFF"
    g.frame(FIRE); assert g["state"] == 0 and g["quiet"] == 1
