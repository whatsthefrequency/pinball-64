"""The music, worked out in advance: 16 bytes for each 1/50 second, which src/music.s copies to the sound chip.

    music.py [song]      -> build/music.wav: a rough preview (squares and noise, not the real chip)

A tune is a list of bars, a bar is 16 ticks (sixteenth notes) of 5 or 6 frames, so 5 or 6 pages of 16 frames. The same bar is stored once.
Frame: bass, melody, chords and drums, each frequency low, high, attack/decay, sustain/release, waveform; then the pulse widths,
bass in the high half. The flippers' knock is heard instead of the bass, the effects instead of the chords.

All rates of the envelopes are 0, and the volume is set frame by frame. So the chip's envelope is always ready, and an effect that
takes over a voice begins at once.
"""
import re, sys, wave
import numpy as np
import config

PAL = 1022727 if config.NTSC else 985248; NOTES = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
PULSE, NOISE, TRIANGLE, SAW = 0x40, 0x80, 0x10, 0x20
CHORDS = dict(Dm="D3 F3 A3", C="C3 E3 G3", F="F3 A3 C4", Gm="D3 G3 A#3", Bb="D3 F3 A#3", A="C#3 E3 A3", Am="C3 E3 A3")
ROOT = dict(Dm="D2", C="C2", F="F2", Gm="G1", Bb="A#1", A="A1", Am="A1")

# Melody: note:ticks, - = rest. One line a bar, first the chord (or two, half a bar each)
INTRO = """Dm  D4:2 D4:1 D4:1 A4:2 D4:2 F4:2 D4:2 A4:2 D4:2
Dm  D4:2 D4:1 D4:1 A4:2 D4:2 F4:2 G4:2 A4:2 F4:2
C   C4:2 C4:1 C4:1 G4:2 C4:2 E4:2 C4:2 G4:2 C4:2
A   A3:2 A3:1 A3:1 E4:2 A3:2 C#4:2 E4:2 A4:2 G4:2"""
SAGA = """Dm  D4:4 F4:2 G4:2 A4:6 G4:2
C   G4:4 E4:2 F4:2 G4:4 E4:2 C4:2
Dm  D4:4 F4:2 G4:2 A4:4 C5:4
F C A4:6 G4:2 G4:4 E4:4
Dm  D5:4 C5:2 A4:2 C5:4 A4:2 G4:2
C   G4:4 A4:2 G4:2 E4:4 C4:4
Bb C D4:4 F4:4 E4:4 G4:4
Dm  D4:10 -:2 A3:2 C4:2"""
SAGA_2 = """Dm  D5:4 F5:2 G5:2 A5:6 G5:2
C   G5:4 E5:2 F5:2 G5:4 E5:2 C5:2
Dm  D5:4 F5:2 G5:2 A5:4 C6:4
F C A5:6 G5:2 G5:4 E5:4
Dm  D6:4 C6:2 A5:2 C6:4 A5:2 G5:2
C   G5:2 A5:1 G5:1 E5:2 G5:2 E5:4 C5:4
Bb C D5:4 F5:4 E5:4 G5:4
Dm  D5:12 -:4"""
SEA = """F   A4:4 C5:4 F5:6 E5:2
C   E5:4 D5:2 C5:2 G4:8
Gm  A#4:4 D5:4 G5:6 F5:2
Dm  F5:4 E5:2 D5:2 A4:8
F   A4:4 C5:4 F5:4 G5:4
C   G5:6 E5:2 C5:4 E5:4
Bb  D5:6 C5:2 A#4:4 D5:4
A   C#5:8 E5:4 A4:4"""
RAGNAROK = """Dm  D5:2 D5:1 D5:1 F5:2 D5:2 A5:2 G5:2 F5:2 E5:2
Bb  D5:2 D5:1 D5:1 F5:2 D5:2 A#5:2 A5:2 G5:2 F5:2
C   E5:2 E5:1 E5:1 G5:2 E5:2 C6:2 A#5:2 A5:2 G5:2
A   E5:4 C#5:4 A4:4 C#5:2 E5:2
Dm  D5:2 D5:1 D5:1 F5:2 D5:2 A5:2 G5:2 F5:2 E5:2
Bb  D5:2 D5:1 D5:1 F5:2 D5:2 A#5:2 A5:2 G5:2 F5:2
Gm  G5:2 F5:2 E5:2 F5:2 G5:2 A5:2 A#5:2 G5:2
A   A5:8 C#6:4 E6:4"""
FAREWELL = """Dm  A4:4 F4:4 E4:4 D4:4
Bb  F4:8 D4:8
A   E4:8 C#4:8
Dm  D4:16"""
SILENCE = "- -:16"
# name: bars, frames a tick, bar it goes on from at the end, drums
SONGS = dict(SAGA=("\n".join((INTRO, SAGA, SAGA_2, SEA)), 6, 0, "march"), RAGNAROK=(RAGNAROK, 5, 0, "storm"),
             OVER=(FAREWELL + "\n" + SILENCE, 6, 4, None), SILENCE=(SILENCE, 6, 0, None))
# ticks of the bass (low, high = an octave up, fifth) and what the drums play in each eighth
BASS = {"march": "l:2 l:1 l:1 h:2 l:2 l:2 l:1 l:1 h:2 f:2", "storm": "l:1 l:1 h:1 l:1 l:1 l:1 h:1 l:1 l:1 l:1 h:1 l:1 l:1 h:1 f:1 h:1", None: "l:16"}
DRUMS = {"march": "K.S.K.Sh", "storm": "KhShKKSh", None: "........"}


def pitch(name):
    m = re.fullmatch(r"([A-G]#?)(\d)", name); return NOTES[m[1][0]] + ("#" in m[1]) + 12 * int(m[2])
def freq(note): return min(65535, round(440 * 2 ** ((note - 57) / 12) * 2 ** 24 / PAL))
def loud(shape, t): return shape[min(t, len(shape) - 1)]


def bar(line, tick, drums):
    """-> frames of 16 bytes. Everything starts afresh at the bar line, so equal bars are equal"""
    words = line.split(); chords = [w for w in words if ":" not in w]; tune = [w.split(":") for w in words if ":" in w]
    n = 16 * tick; f = np.zeros((n, 16), np.uint8); assert sum(int(l) for _, l in tune) == 16, line
    def put(voice, t, hz, volume, form): f[t, voice * 5:voice * 5 + 5] = hz & 255, hz >> 8, 0, volume << 4, form
    if chords == ["-"]: return f
    chord = lambda t: chords[t * len(chords) // n]
    at = 0                                        # bass: the last frame of each note is let go, so that the next one strikes
    for kind, ticks in (w.split(":") for w in BASS[drums].split()):
        length = int(ticks) * tick
        for t in range(length): put(0, at + t, freq(pitch(ROOT[chord(at)]) + dict(l=0, h=12, f=7)[kind]), max(0, loud((11, 10, 9, 8, 8, 7), t) - t // 24), PULSE + (t < length - 1))
        at += length
    at = 0
    for name, ticks in tune:
        length = int(ticks) * tick
        for t in range(length):
            if name == "-": continue
            shake = 1 + .006 * np.sin((t - 14) * .9) if t >= 14 else 1
            put(1, at + t, round(freq(pitch(name)) * shake), max(3, loud((11, 11, 10, 9, 9, 8, 8, 8, 7), t) - t // 20), PULSE + (t < length - 1))
        at += length
    for k in range(8):                            # chords: its three notes in turn. A drum begins some of them
        length = 2 * tick; at = k * length; drum = DRUMS[drums][k]; notes = [pitch(x) + 12 for x in CHORDS[chord(at)].split()]
        for t in range(length):
            hz, volume, form = freq(notes[t % 3]), loud((7, 6, 6, 5, 5, 4), t), PULSE
            if drum == "K" and t < 4: hz, volume, form = (0x1800, 0x0C00, 0x0700, 0x0480)[t], (12, 11, 9, 8)[t], (NOISE, TRIANGLE, TRIANGLE, TRIANGLE)[t]
            if drum == "S" and t < 5: hz, volume, form = (0x3000, 0x1000, 0x4000, 0x3800, 0x3000)[t], (12, 11, 9, 7, 5)[t], (NOISE, TRIANGLE, NOISE, NOISE, NOISE)[t]
            if drum == "h" and t < 2: hz, volume, form = 0xD000, (6, 4)[t], NOISE
            put(2, at + t, hz, volume, form + (t < length - 1))
    for t in range(n): f[t, 15] = (3 + abs(t // 12 % 4 - 2)) << 4 | 4 + abs(t // 8 % 8 - 4)          # the widths drift: a warmer tone
    return f


def build():
    """-> data of all pages, {song: (pages of its bars, pages a bar, bar to go on from)}"""
    data = []; seen = {}; songs = {}
    for name, (score, tick, again, drums) in SONGS.items():
        order = []
        for line in score.strip().splitlines():
            b = bar(line, tick, drums).tobytes()
            if b not in seen: seen[b] = sum(map(len, data)) // 256; data.append(b)
            order.append(seen[b])
        songs[name] = order, tick, again
    data = b"".join(data); assert len(data) <= 65536 and max(max(o) for o, *_ in songs.values()) < 255; return data, songs


def preview(name):
    data, songs = build(); order, tick, _ = songs[name]; rate = 44100; per = rate // 50; phase = np.zeros(3); out = []; rnd = np.random.default_rng(1)
    for p in order:
        for f in np.frombuffer(data[p * 256:(p + tick) * 256], np.uint8).reshape(-1, 16).astype(int):
            mix = np.zeros(per)
            for v in range(3):
                lo, hi, _, sr, form = f[v * 5:v * 5 + 5]; hz = (lo | hi << 8) * PAL / 2 ** 24; ph = phase[v] + np.arange(per) * hz / rate; phase[v] = (ph[-1] + hz / rate) % 1; ph %= 1
                width = (f[15] >> 4 if v == 0 else f[15] & 15 if v == 1 else 8) / 16
                s = np.where(ph < width, 1, -1) if form & PULSE else rnd.uniform(-1, 1, per) if form & NOISE else 4 * abs(ph - .5) - 1
                mix += s * (sr >> 4) / 15 * (form & 1)
            out.append(mix)
    w = wave.open(str(config.BUILD / "music.wav"), "wb"); w.setparams((1, 2, rate, 0, "NONE", "")); w.writeframes((np.concatenate(out) * 9000).astype("<i2").tobytes()); w.close()


if __name__ == "__main__":
    data, songs = build(); print(len(data) // 256, "pages;", {n: f"{len(o)} bars, {len(o) * 16 * t / 50:.0f} s" for n, (o, t, _) in songs.items()}); preview(sys.argv[1] if len(sys.argv) > 1 else "SAGA")
