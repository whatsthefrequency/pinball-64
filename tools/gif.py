"""Records the README's animations: the robot of live.py plays the cartridge in VICE. Needs ffmpeg.

    gif.py               -> docs/title.gif, launch.gif, bridge.gif, ragnarok.gif
"""
import os, pathlib, subprocess, sys
import config

CLIPS = {"title": (0, 60, 460), "launch": (2, 4, 360), "bridge": (7, 800, 990), "ragnarok": (8, 14, 330)}      # the robot's seed, first and last frame


def record(name, seed, first, last):
    """A picture of every second frame, 25 a second, as the game draws them"""
    os.environ.update(LIVE=f"gif_{name}", SEED=str(seed)); import live
    live.random.seed(seed); g = live.Live(); held = [0, 0]; robot = name != "title"; robot and g.start(); name == "ragnarok" and [g.poke(*p) for p in (("goals", 15), ("level", 4), ("fury", 0, 4), ("omen", 125))]; [f.unlink() for f in live.OUT.glob("0*.png")]
    try:
        for n in range(1, last + 1):
            g.frame(live.robot(g, held) if robot else 0)
            if n < first or n % 2: continue
            g.picture(f"{n:05d}")
    finally: g.close()
    out = config.ROOT / f"docs/{name}.gif"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", "25", "-pattern_type", "glob", "-i", live.OUT / "0*.png",
                    "-vf", "crop=320:200:32:35,scale=640:400:flags=neighbor,split[a][b];[a]palettegen=max_colors=16[p];[b][p]paletteuse=dither=none", out], check=True)
    print(out, out.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    if len(sys.argv) > 1: record(sys.argv[1], *CLIPS[sys.argv[1]])
    else:
        parts = [subprocess.Popen([sys.executable, __file__, name]) for name in CLIPS]
        sys.exit(any([p.wait() for p in parts]))
