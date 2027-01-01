"""The sound effects, worked out in advance: src/sound.s only steps through them.

Each effect has two versions. With the music on it gets one voice, as the music needs the others (the flippers get the bass for a moment).
With the music off it has all three, and sounds like a real machine: voice 1 the coils, voice 2 the chimes, voice 3 what is hit, and the ball that rolls.
An effect is a few steps for each of its voices. A step: waveform, frames, pitch, and how fast pitch and loudness fall.

    sounds.py        -> how many steps there are, and the sizes
"""
import music
from music import NOISE, PULSE, SAW, TRIANGLE

RING, STRIKE, GATE, CHIP = 4, 8, 1, 2                 # CHIP: the chip's own envelope, else loudness falls frame by frame (that bit of the waveform is not used)
CHIME = .88                                       # a chime's second tone: voice 1 swings at this part of its pitch, and that gives 1 and 2.76 times it, as a bar of steel has
FIELDS = "ctl len lo hi slide sr fade cut".split()            # fade: or attack and decay, with CHIP
IN_MEMORY = "ctl len lo hi".split()
CLOCK = 985248                                    # the European C64's, also for the American one: both cartridges have the same tables, and there everything is 4% higher
fr = lambda hz: music.register(hz, CLOCK)


def s(form, frames, hz, vol=15, fade=0, slide=0, strike=True, cut=255):
    """Envelope as fast as it can be, loudness set frame by frame: it starts loud at once and then falls by `fade` a frame (of 15). slide: Hz a frame"""
    return form | GATE | STRIKE * strike, frames, fr(hz) & 255, fr(hz) >> 8, max(-128, min(127, round(slide * 2 ** 24 / CLOCK / 16))) & 255, vol << 4, round(fade * 16), cut
def rest(frames): return 0x10, frames, 0, 0, 0, 0, 0, 255
def bell(hz, other, frames, ad): return TRIANGLE | RING | GATE | STRIKE | CHIP, frames, fr(hz) & 255, fr(hz) >> 8, 0, 0, ad, fr(other) >> 8
def ding(hz, frames=45, ad=0x09):
    """A chime rings by itself. Two frames of silence first: that is how long the chip needs to forget the last one, and the hammer needs as long to get there"""
    return [rest(2), bell(hz * (1 + CHIME), hz * CHIME, frames, ad)]
def old(ad, sr, *steps):
    """An effect with the music on: the chip's own envelope, pitch in 256ths"""
    return [(w | CHIP | STRIKE * (k == 0), n, 0, hz, (slide * 16) & 255, sr, ad, 255) for k, (w, hz, slide, n) in enumerate(steps)]
note = lambda name: music.hertz(music.pitch(name))

CRACK = [s(NOISE, 1, 3400, 9), s(NOISE, 2, 1900, 4, 2, strike=False)]                             # metal on metal: one short snap
def thump(hz, frames, vol=15, fade=2.5, slide=None): return [s(TRIANGLE, frames, hz, vol, fade, -hz / 9 if slide is None else slide)]
CLACK = [s(NOISE, 1, 1500, 9), s(TRIANGLE, 4, 190, 9, 4)]                                         # a relay

BOOM = [s(NOISE, 1, 800, 15), s(PULSE, 8, 150, 15, .3, -11, strike=False), s(TRIANGLE, 6, 64, 15, 2, -3, strike=False)]
BLOW = [s(NOISE, 2, 3200, 15), s(PULSE, 4, 150, 15, 0, -18, strike=False), s(NOISE, 8, 500, 11, 1.2, -40, strike=False)]
FLIP_MUSIC = [s(NOISE, 1, 620, 12), s(TRIANGLE, 2, 150, 11, 4, -20)]                                # with the music on a flipper has the bass's voice so long
TOCK = old(0x00, 0x42, (0x11, 0x1C, -4, 2), (0x10, 0x14, 0, 3))
BUMPER = old(0x00, 0xA8, (0x81, 0x60, 0, 1), (0x11, 0x50, -3, 5), (0x11, 0x64, -2, 5), (0x10, 0x58, 0, 8))
BUMPER_COIL = [s(PULSE, 1, 190, 13), *thump(165, 5)]
GROWL = old(0x28, 0xA9, (0x21, 0x04, 0, 5), (0x81, 0x07, 0, 3), (0x21, 0x05, 0, 5), (0x81, 0x06, 0, 3), (0x20, 0x04, 0, 10))
THUNDER = old(0x00, 0xDA, (0x81, 0x60, 0, 2), (0x81, 0x0C, 0, 4), (0x81, 0x1C, -2, 8), (0x81, 0x07, 0, 10), (0x80, 0x05, 0, 30))
ROAR = old(0x48, 0xCB, (0x21, 0x05, 1, 8), (0x21, 0x0D, 0, 6), (0x81, 0x10, 0, 4), (0x21, 0x0C, 0, 8), (0x81, 0x0E, 0, 4), (0x21, 0x0A, 0, 12), (0x81, 0x0B, 0, 6), (0x21, 0x08, 0, 12), (0x81, 0x09, -1, 6), (0x20, 0x06, 0, 40))
KNOCKER = [s(NOISE, 1, 1900, 15), *thump(230, 4, 15, 3.5)]
KICK = [s(PULSE, 1, 170, 12), *thump(140, 5, 14)]

def horn(notes):
    """A short note falls off quickly, the last one is held"""
    return [s(SAW, frames, note(n), 14, .3 if frames > 20 else .7) for n, frames in zip(notes.split(), (5, 5, 10, 5, 5, 36))]
FANFARE, SECOND_HORN = horn("C5 F5 A5 F5 A5 C6"), horn("A4 C5 F5 C5 F5 A5")

# name: how important (a voice is not taken from something more important), the one voice with music, {voice: steps} without
EFFECTS = dict(
    FLIP=(1, FLIP_MUSIC, {1: [s(PULSE, 1, 170, 13), s(TRIANGLE, 5, 150, 15, 2.6, -11, strike=False)], 3: [s(NOISE, 1, 2600, 10), s(NOISE, 2, 1300, 4, 2, strike=False, cut=110)]}),
    DROP=(1, None, {1: [s(NOISE, 1, 700, 5), *thump(150, 3, 8, 2.5)]}),                                                         # a flipper falls back
    TICK=(1, None, {1: [s(NOISE, 1, 500, 3), s(TRIANGLE, 1, 240, 3)]}),                              # the spring of the plunger
    TAP=(2, TOCK, {3: [s(NOISE, 1, 700, 6, cut=70), s(TRIANGLE, 3, 260, 8, 2.5, -25, cut=80)]}),
    KNOCK=(2, TOCK, {3: [s(NOISE, 1, 1100, 11, cut=130), s(TRIANGLE, 4, 300, 13, 3, -30, cut=130)]}),
    CLINK=(3, TOCK, {3: [s(TRIANGLE, 1, 3300, 13), s(TRIANGLE, 3, 2700, 8, 2.5)]}),      # two balls
    SLING=(4, old(0x00, 0x86, (0x81, 0x50, 0, 1), (0x41, 0x20, 6, 4), (0x40, 0x38, 0, 5)), {1: [s(PULSE, 1, 260, 12), *thump(210, 4, 14, 3)], 2: ding(note("D6"), 30), 3: CRACK}),
    BUMPER=(5, BUMPER, {1: BUMPER_COIL, 2: ding(note("C6")), 3: CRACK}),                     # the one at the top, and below it
    BUMPER_2=(5, BUMPER, {1: BUMPER_COIL, 2: ding(note("A5")), 3: CRACK}),
    BUMPER_3=(5, BUMPER, {1: BUMPER_COIL, 2: ding(note("F5")), 3: CRACK}),
    STONE=(6, old(0x00, 0xA9, (0x11, 0x3C, 0, 4), (0x11, 0x4B, 0, 4), (0x11, 0x5A, 0, 4), (0x10, 0x78, 0, 14)), {1: [s(NOISE, 1, 900, 11), *thump(330, 3, 12, 4)], 2: ding(note("D5"), 50), 3: [s(NOISE, 1, 2200, 7, cut=180)]}),
    LAUNCH=(7, old(0x00, 0xA8, (0x81, 0x18, 5, 10), (0x80, 0x50, -3, 12)), {1: [s(NOISE, 1, 800, 13), *thump(150, 6)], 3: [s(NOISE, 1, 2400, 10), s(NOISE, 9, 800, 7, .7, -60, strike=False, cut=60)]}),
    SERVE=(7, None, {1: KICK, 3: [s(NOISE, 1, 1800, 7), s(NOISE, 14, 160, 9, .6, -5, strike=False, cut=26)]}),            # a new ball comes up from below
    NUDGE=(8, old(0x00, 0xA6, (0x81, 0x08, 0, 2), (0x11, 0x08, -1, 5), (0x80, 0x04, 0, 8)), {1: [s(TRIANGLE, 7, 95, 15, 2, -7)], 3: [s(NOISE, 6, 130, 12, 2, -8, cut=40)]}),
    RAIL=(12, FANFARE, {1: SECOND_HORN, 2: FANFARE, 3: [s(NOISE, 1, 2600, 7)]}),                      # up the rainbow road; also when thunder still rings
    LANDS=(9, None, {1: thump(150, 5, 13), 3: [s(NOISE, 1, 1000, 9, cut=120)]}),                     # from the rails on to the table
    GROWL=(10, GROWL, {3: GROWL}),
    THUNDER=(11, THUNDER, {1: [s(PULSE, 1, 120, 15), *thump(110, 8, 15, 1.6, -6)], 2: ding(430, 70, 0x0A), 3: THUNDER}),
    GOAL=(12, old(0x00, 0xC8, (0x21, 0x22, 0, 6), (0x21, 0x2B, 0, 6), (0x21, 0x33, 0, 6), (0x21, 0x44, 0, 12), (0x20, 0x44, 0, 16)), {1: [rest(26), *KNOCKER], 2: [*ding(note("D5"), 6)[1:], *ding(note("F5"), 6), *ding(note("A5"), 6), *ding(note("D6"), 60)[1:]], 3: [rest(26), *CRACK]}),
    LOST=(13, old(0x00, 0xBA, (0x21, 0x20, -1, 14), (0x21, 0x16, -1, 14), (0x81, 0x06, 0, 6), (0x80, 0x05, 0, 24)), {1: [*thump(120, 13, 15, 2), *thump(105, 8, 11, 2), *thump(95, 5, 7, 2)], 3: [s(NOISE, 1, 900, 10, cut=90), s(NOISE, 34, 190, 10, .3, -3, strike=False, cut=30)]}),
    START=(13, None, {1: CLACK * 6 + KICK, 2: [rest(28), *ding(note("D5"), 50)]}),   # the counters go back to nought, and the first ball comes
    KNOCKER=(13, None, {1: KNOCKER, 3: CRACK}),            # one of the best scores: a hammer inside the cabinet
    # the letters of Ragnarok's name. Thor's hammer: a boom, the anvil, roughened by it, and a crash. With music the crash and the boom in one voice
    HAMMER=(14, BLOW, {1: BOOM, 2: [s(TRIANGLE | RING, 15, 1650, 15, .9)], 3: [s(NOISE, 2, 3600, 15), s(NOISE, 4, 1500, 14, 1, -200, strike=False), s(NOISE, 9, 420, 10, 1.1, -25, strike=False, cut=150)]}),
    HAMMER_LAST=(14, BLOW, {1: BOOM, 2: ding(330, 100, 0x0B), 3: [s(NOISE, 3, 3600, 15), s(NOISE, 6, 1500, 15, .7, -150, strike=False), s(NOISE, 22, 420, 12, .5, -12, strike=False, cut=170)]}),
    ROAR=(14, ROAR, {1: thump(80, 12, 15, 1.2, -2), 3: ROAR}),
)


def build():
    """-> {field: bytes of all steps}, {list: the first step of each effect, 0 = none}, importance. The same steps are stored once"""
    steps = [(0,) * len(FIELDS)]; stored = {}
    def put(seq):
        """-> where these steps are. They may be the end of others"""
        if not seq: return 0
        seq = tuple(seq); assert all(step[1] < 128 for step in seq)
        for known, at in stored.items():
            if known[-len(seq):] == seq: return at + len(known) - len(seq)
        at = stored[seq] = len(steps); *some, (ctl, frames, *rest_of_it) = seq; steps.extend([*some, (ctl, frames | 128, *rest_of_it)])
        return at
    first = {k: [] for k in ("with", "alone_1", "alone_2", "alone_3")}
    for _, with_music, alone in EFFECTS.values():
        first["with"].append(put(with_music))
        for v in (1, 2, 3): first[f"alone_{v}"].append(put(alone.get(v)))
    assert len(steps) < 256; return dict(zip(FIELDS, zip(*steps))), first, [weight for weight, _, _ in EFFECTS.values()]


line = lambda n, v: f"{n}: .byte " + ", ".join(str(int(b) & 255) for b in v)
def memory():
    """The tables in the C64's own memory: the cartridge bank is full"""
    steps, first, _ = build(); return [*(line("step_" + f, steps[f]) for f in IN_MEMORY), *(line("fx_" + n, v) for n, v in first.items())]
def source():
    """The others, for the assembler"""
    steps, _, weight = build()
    return [*(f"FX_{n} = {k + 1}" for k, n in enumerate(EFFECTS)), *(line("step_" + f, v) for f, v in steps.items() if f not in IN_MEMORY), line("fx_weight", weight)]


if __name__ == "__main__":
    steps, first, _ = build(); n = len(steps["ctl"]); print(f"{len(EFFECTS)} effects, {n} steps, {n * len(FIELDS) + len(EFFECTS) * 5} bytes")
