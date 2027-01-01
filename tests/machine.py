"""The assembled game in a 6502 emulator, with the cartridge. The main program's part, showing pictures, is played by Python."""
import functools, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import numpy as np
import config, mkcrt
from cpu6502 import CPU

# Cycles per opcode; branches count 1 more when taken, page crossings are ignored.
CYCLES = [int(c) for c in "7608335532224466258044662224446662583556322544662580446622244466" "6608335532224366258044662224446662583556322544662580446622244466"
          "2626333322224444260644442525555526263333222244442504444242424444" "2608335522224466258044662224446662583355222244662580446622244466"]
BRANCH = {0x10, 0x30, 0x50, 0x70, 0x90, 0xB0, 0xD0, 0xF0}
UP, DOWN, LEFT, RIGHT, FIRE = 1, 2, 4, 8, 16
LEFT_SHIFT, RIGHT_SHIFT, SPACE, M_KEY = (1, 7), (6, 4), (7, 4), (4, 4)                # keys: which line is pulled low, which bit then is


@functools.cache
def labels(): return {n: int(a, 16) for a, n in re.findall(r"^al (\w+) \.(\w+)$", (config.CART / "main.lbl").read_text(), re.M)}
@functools.cache
def rom(): return np.load(config.CART / "rom.npy").tobytes()


class Game(CPU):
    """`g["name"]` is the byte at a label. `delay` = frames until a picture that was asked for is on screen."""
    def __init__(self, delay=2):
        ram = bytearray(65536); prog = (config.CART / "main.bin").read_bytes(); ram[0x800:0x800 + len(prog)] = prog
        super().__init__(ram); self.bank = 0; self.sid = []; self.asked = []; self.delay = delay; self.worst = 0; self.rom = rom(); ram[0xDC00] = 0x7F; self.keys = (); self.port_1 = 0; self.lines = 0xFF
        self["v_i"] = self["loading"] = self["last_i"] = 255; a = labels()["slot_shape"]; ram[a:a + 12] = b"\xff" * 12; a = labels()["slot_rows"]; ram[a:a + 36] = b"\x3e" * 36; at = mkcrt.TITLES * 8192 + labels()["low_tables"] - 0x8000; size = 256 - 49; ram[0x700:0x700 + size] = self.rom[at:at + size]; ram[0x500:0x600] = bytes(k >> 4 for k in range(256))
        self.call("physics_init"); self.call("game_init"); self.titles("sound_init")
        self["v_i"], self["v_j"] = self["w_i"], self["w_j"]; a = labels()["best_score"]; ram[a:a + 9] = bytes((0, 0, 3, 0, 0, 2, 0, 0, 1))      # without the title screen

    def rd(self, a):
        a &= 0xFFFF
        if a == 0xDC01: return 0xFF & ~self.port_1 & ~sum(1 << bit for line, bit in self.keys if not self.lines >> line & 1)
        return self.rom[self.bank * 16384 + a - 0x8000] if 0x8000 <= a < 0xC000 else self.m[a]
    def wr(self, a, v):
        if a == 0xDE00: self.bank = v & 63
        if 0xD400 <= a <= 0xD418: self.sid.append((a - 0xD400, v))
        if a == 0xDC00: self.lines = v
        else: super().wr(a, v)

    def call(self, name, x=0, a=0, y=0):
        """Runs a routine until it returns. -> cycles"""
        self.x, self.a, self.y = x, a, y; self.push(0xFF); self.push(0xFE); self.pc = labels()[name]; cycles = 0
        while self.pc != 0xFFFF:
            pc = self.pc; op = self.rd(pc); self.step(); cycles += CYCLES[op] + (op in BRANCH and self.pc != pc + 2)
            assert cycles < 200000, f"{name} did not return"
        return cycles

    def __getitem__(self, name): return self.m[labels()[name]]
    def __setitem__(self, name, v): self.m[labels()[name]] = v & 255
    def word(self, name, v=None):
        a = labels()[name]
        if v is not None: self.m[a], self.m[a + 1] = v & 255, v >> 8 & 255
        return self.m[a] | self.m[a + 1] << 8
    def signed(self, name): v = self.word(name); return v - 65536 if v & 32768 else v

    def frame(self, joy=0):
        """One interrupt at the bottom of the screen, with the joystick held like this. -> cycles"""
        self.asked.append((self["w_i"], self["w_j"]))
        if len(self.asked) > self.delay: self["v_i"], self["v_j"] = self.asked.pop(0); self["v_part"] = config.part(self["v_i"])
        if self.asked: self["n_i"], self["n_j"] = self.asked[0]; self.call("preload_flippers")               # as the main program does
        self.word("frames", self.word("frames") + 1); self.m[0xDC00] = 0x7F ^ joy; c = self.call("game_frame"); self.worst = max(self.worst, c); return c
    def titles(self, name):
        """Runs a routine in the title's bank"""
        self.wr(0xDE00, mkcrt.TITLES // 2); return self.call(name)
    def frames(self, n, joy=0):
        for _ in range(n): self.frame(joy)
    @property
    def ball(self): return self.word("bx"), self.word("by"), self.signed("vx"), self.signed("vy")
    def shown(self):
        """Middle of the ball on screen, in pixels of the picture; None if it is hidden"""
        m = self.m
        if not m[0xD015] & 4: return None
        return m[0xD004] + 256 * (m[0xD010] >> 2 & 1) - 24 + 11.5, m[0xD005] - 50 - 16 + 10
