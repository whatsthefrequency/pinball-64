"""The name of the game as sprites for the title screen: JOTUN in six wide and tall ones, PINBALL in eight small ones below it.

    logo.py      -> build/logo.png

Letters are lines between points in a box of 1 x 1. Three colours: the letters' own, a black edge and a red shadow.
"""
import numpy as np
from PIL import Image, ImageDraw
from config import BUILD

OUTLINE, OWN, SHADOW = 1, 2, 3                    # the bit pairs of a multicolour sprite: $d025, its own colour, $d026
STROKES = dict(
    J="35,4 88,4/72,4 72,72 46,96 10,72", O="50,3 90,30 90,70 50,97 10,70 10,30 50,3", T="4,24 4,4 96,4 96,24/50,4 50,97", U="10,3 10,70 50,97 90,70 90,3", N="10,97 10,3 90,97 90,3",
    P="12,97 12,4 70,4 88,28 70,54 12,54", I="50,3 50,97", B="12,4 66,4 84,26 64,48 12,48/64,48 88,72 66,96 12,96 12,4", A="8,97 50,3 92,97/24,66 76,66", L="12,3 12,96 88,96",
    X="8,3 92,97/92,3 8,97", D="12,4 56,4 88,36 88,64 56,96 12,96 12,4", **{"R": "12,97 12,4 70,4 88,28 70,52 12,52/52,52 90,97", "G": "88,22 66,4 34,4 10,28 10,72 34,96 66,96 90,74 90,52 56,52", "K": "12,3 12,97/88,3 14,54/38,40 90,97", "3": "10,4 86,4 46,42 86,68 62,96 10,96"})


def draw(words, wide, dot, box, thick):
    """-> 21 lines of colour numbers. words: [(text, x of the first letter, step)], dot = size of a point of the sprite on the screen"""
    k = 8; big = Image.new("L", (wide * dot[0] * k, 21 * dot[1] * k)); d = ImageDraw.Draw(big); w, h, top = box
    for text, x, step in words:
        for n, c in enumerate(text):
            for line in STROKES[c].split("/"):
                p = [((x + n * step + float(a) / 100 * w) * k, (top + float(b) / 100 * h) * k) for a, b in (q.split(",") for q in line.split())]
                d.line(p, 255, round(thick * k)); [d.ellipse((a - thick * k / 2, b - thick * k / 2, a + thick * k / 2, b + thick * k / 2), 255) for a, b in p]
    ink = np.asarray(big, float).reshape(21, dot[1] * k, wide, dot[0] * k).mean((1, 3)) > 115
    def moved(a, dx, dy): b = np.zeros_like(a); h, w = a.shape; b[max(0, dy):h + min(0, dy), max(0, dx):w + min(0, dx)] = a[max(0, -dy):h - max(0, dy), max(0, -dx):w - max(0, dx)]; return b
    out = np.zeros((21, wide), np.uint8); shade = moved(ink, 1, 1) | moved(ink, 1, 2)
    for a in (ink, shade):
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1): out[moved(a, dx, dy)] = OUTLINE
    out[shade] = SHADOW; out[ink] = OWN; return out


JOTUN = lambda: draw([("JOTUN", 10, 55)], 72, (4, 2), (44, 28, 5), 10)
SMALL = lambda: draw([("PINBALL", 10, 26)], 96, (2, 1), (16, 14, 3), 3.6)

RAGNAROK = lambda: np.concatenate([draw([(c, 4, 0)], 12, (2, 2), (14, 30, 5), 4.4) for c in "RAGNAROK"], 1)      # a sprite for each letter

# Who made it, and when: in the border below the picture, in turn. As in You vs Him Boxing
CREDIT = "BY WTF AS", "2026-27"
BLOCKS = dict(
    B="111110 110011 110011 111110 110011 110011 110011 111110", Y="110011 110011 110011 011110 001100 001100 001100 001100", W="1100011 1100011 1100011 1101011 1101011 1101011 1111111 0110110", T="111111 111111 001100 001100 001100 001100 001100 001100",
    F="111111 111111 110000 111110 111110 110000 110000 110000", A="011110 111111 110011 110011 111111 110011 110011 110011", S="011111 111111 110000 111110 011111 000011 111111 111110", **{" ": " ".join(["000"] * 8), "-": "0000 0000 0000 1111 1111 0000 0000 0000",
    "2": "111110 111111 000011 011111 111110 110000 111111 111111", "0": "011110 111111 110011 110011 110011 110011 111111 011110", "6": "011111 111111 110000 111110 111111 110011 111111 011110", "7": "111111 111111 000011 000110 001100 001100 001100 001100"})


def credit(text):
    """-> 21 x 72 dots, in the middle"""
    a = np.concatenate([np.array([[int(c) for c in r] + [0] for r in BLOCKS[t].split()]) for t in text], 1)[:, :-1]; out = np.zeros((21, 72), np.uint8); x = (72 - a.shape[1]) // 2; out[:8, x:x + a.shape[1]] = a; return out


def sprites():
    """-> the 14 of the title, the 8 of Ragnarok, and for each text about who made it 3: 64 bytes each"""
    cut = lambda a, wide, bits: b"".join(bits(a[:, x:x + wide]).tobytes() + b"\0" for x in range(0, a.shape[1], wide)); four = lambda a: (a.reshape(21, 3, 4) * [64, 16, 4, 1]).sum(2).astype(np.uint8)
    return cut(JOTUN(), 12, four) + cut(SMALL(), 12, four), cut(RAGNAROK(), 12, four), [cut(credit(t), 24, lambda a: np.packbits(a, 1)) for t in CREDIT]


if __name__ == "__main__":
    pal = np.array([(46, 44, 155), (0, 0, 0), (237, 241, 113), (129, 51, 56)], np.uint8); o = np.full((140, 320, 3), pal[0])
    for n in range(8): o[90:132, 36 + 32 * n:60 + 32 * n] = pal[RAGNAROK()[:, 12 * n:12 * n + 12].repeat(2, 0).repeat(2, 1)]
    o[4:46, 16:304] = pal[JOTUN().repeat(2, 0).repeat(4, 1)]; o[56:77, 64:256] = pal[SMALL().repeat(2, 1)]; Image.fromarray(o).resize((1280, 560), 0).save(BUILD / "logo.png")
