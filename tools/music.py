"""The music, worked out in advance: 16 bytes for each 1/50 second, which src/music.s copies to the sound chip.

    music.py [song]      -> build/music.wav: a rough preview (squares and noise, not the real chip)

A tune is a list of bars, a bar is 16 ticks (sixteenth notes) of 3 to 6 frames, so 3 to 6 pages of 16 frames. The same bar is stored once.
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
# In the Hall of the Mountain King, Edvard Grieg, 1875 (op. 23), arranged for three voices. In D minor here, as the chimes and the fanfare are; Grieg has B minor.
# It goes faster and faster, as it should: with the things that are done on the table
CHORDS = {"Dm": "D3 F3 A3", "E": "E3 G#3 B3", "D#": "D#3 G3 A#3", "F": "F3 A3 C4", "A": "C#3 E3 A3", "A+": "C#3 F3 A3"}
ROOT = {"Dm": "D2", "E": "E2", "D#": "D#2", "F": "F2", "A": "A1", "A+": "A1"}

# Melody: note:ticks, - = rest. One line a bar, first the chord (or two, half a bar each)
THEME = """Dm  D4:2 E4:2 F4:2 G4:2 A4:2 F4:2 A4:4
E D# G#4:2 E4:2 G#4:4 G4:2 D#4:2 G4:4
Dm  D4:2 E4:2 F4:2 G4:2 A4:2 F4:2 A4:2 D5:2
F   C5:2 A4:2 F4:2 A4:2 C5:8"""
ANSWER = """A   A4:2 B4:2 C#5:2 D5:2 E5:2 C#5:2 E5:4
A+ A F5:2 C#5:2 F5:4 E5:2 C#5:2 E5:4
A   A4:2 B4:2 C#5:2 D5:2 E5:2 C#5:2 E5:4
A+ A F5:2 C#5:2 F5:4 E5:8"""
THE_END = "Dm  D5:2 -:2 D5:2 -:2 D4:8"
SILENCE = "- -:16"
def higher(tune): return re.sub(r"(\d):", lambda m: f"{int(m[1]) + 1}:", tune)
# name: [(bars, how)], frames a tick, bar it goes on from at the end. The first two: nothing or one thing done, two or three; then Ragnarok, and its last 20 seconds
SONGS = dict(KING=([(THEME, "tiptoe"), (THEME, "march"), (ANSWER, "march"), (ANSWER, "march"), (higher(THEME), "march"), (higher(THEME), "march")], 6, 4),
             KING_2=([(THEME, "march"), (ANSWER, "march"), (higher(THEME), "march")], 5, 0),
             RAGNAROK=([(THEME, "storm"), (ANSWER, "storm"), (higher(THEME), "storm")], 4, 0),
             RAGNAROK_2=([(higher(THEME), "storm"), (ANSWER, "storm")], 3, 0),
             OVER=([(THEME, "tiptoe"), (THE_END, "tiptoe"), (SILENCE, "tiptoe")], 6, 5), SILENCE=([(SILENCE, "tiptoe")], 6, 0))
# ticks of the bass (low, high = an octave up, fifth), and what is heard in each eighth: K, S, h = a drum, . = the chord, - = nothing
BASS = {"tiptoe": "l:4 f:4 l:4 f:4", "march": "l:2 h:2 f:2 h:2 l:2 h:2 f:2 h:2", "storm": "l:1 l:1 h:1 l:1 l:1 l:1 h:1 l:1 l:1 l:1 h:1 l:1 l:1 h:1 f:1 h:1"}
DRUMS = {"tiptoe": "-.-.-.-.", "march": "K.S.K.Sh", "storm": "KhShKKSh"}
PLUCKED = 12, 11, 9, 8, 7, 6, 5, 5, 4, 4, 3; BOWED = 12, 12, 11, 10, 9, 9, 8, 8, 7


def pitch(name):
    m = re.fullmatch(r"([A-G]#?)(\d)", name); return NOTES[m[1][0]] + ("#" in m[1]) + 12 * int(m[2])
def hertz(note): return 440 * 2 ** ((note - 57) / 12)
def register(hz, clock=PAL): return min(65535, max(0, round(hz * 2 ** 24 / clock)))
def freq(note): return register(hertz(note))
def loud(shape, t): return shape[min(t, len(shape) - 1)]


def bar(line, tick, how):
    """-> frames of 16 bytes. Everything starts afresh at the bar line, so equal bars are equal"""
    words = line.split(); chords = [w for w in words if ":" not in w]; tune = [w.split(":") for w in words if ":" in w]
    n = 16 * tick; f = np.zeros((n, 16), np.uint8); assert sum(int(l) for _, l in tune) == 16, line
    def put(voice, t, hz, volume, form): f[t, voice * 5:voice * 5 + 5] = hz & 255, hz >> 8, 0, volume << 4, form
    if chords == ["-"]: return f
    chord = lambda t: chords[t * len(chords) // n]
    at = 0                                        # bass: the last frame of each note is let go, so that the next one strikes
    for kind, ticks in (w.split(":") for w in BASS[how].split()):
        length = int(ticks) * tick
        for t in range(length): put(0, at + t, freq(pitch(ROOT[chord(at)]) + dict(l=0, h=12, f=7)[kind]), max(0, loud((11, 10, 9, 8, 8, 7), t) - t // 24), PULSE + (t < length - 1))
        at += length
    at = 0
    for name, ticks in tune:
        length = int(ticks) * tick
        for t in range(length):
            if name == "-": continue
            shake = 1 + .006 * np.sin((t - 14) * .9) if t >= 14 else 1
            put(1, at + t, round(freq(pitch(name)) * shake), max(2, loud(PLUCKED if how == "tiptoe" else BOWED, t) - t // 20), PULSE + (t < length - 1))
        at += length
    for k in range(8):                            # chords: its three notes in turn. A drum begins some of them
        length = 2 * tick; at = k * length; drum = DRUMS[how][k]; notes = [pitch(x) + 12 for x in CHORDS[chord(at)].split()]
        for t in range(length * (drum != "-")):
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
    for name, (parts, tick, again) in SONGS.items():
        order = []
        for line, how in ((line, how) for score, how in parts for line in score.splitlines()):
            b = bar(line, tick, how).tobytes()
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
    data, songs = build(); print(len(data) // 256, "pages;", {n: f"{len(o)} bars, {len(o) * 16 * t / 50:.0f} s" for n, (o, t, _) in songs.items()}); preview(sys.argv[1] if len(sys.argv) > 1 else "KING")
