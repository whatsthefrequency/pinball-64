# Jotun Pinball BX3D

3D pinball on a stock PAL Commodore 64, with a camera that glides and zooms after the ball. It runs from a 1 MB EasyFlash cartridge.

The giant Jotun has stolen Thor's hammer. Light the runes, cross the rainbow bridge, strike the hammer and feed the giant,
and Ragnarok begins.

![The title screen: the camera sails over the table, with the name of the game in front](docs/title.gif)

![The launch, the first rune and a shot at the rainbow bridge](docs/launch.gif)

![Over the rainbow bridge and down the rails, then the third blow on Thor's hammer](docs/hammer.gif)

<sub>Recorded from the cartridge in VICE, played by the test robot.</sub>

**Download:** the cartridge is in the [latest release](https://github.com/whatsthefrequency/pinball-64/releases/latest).

**Play:** open `jotun-pinball-bx3d.crt` in VICE, or `make run`. On real hardware it needs an EasyFlash-compatible
cartridge. So far it has only been tried in VICE.

**NTSC:** `jotun-pinball-bx3d-ntsc.crt` is for NTSC machines (`make ntsc`, `make run-ntsc`). It stands still in every sixth frame, so game and music go at the same speed as on PAL. Only tried in VICE.

## Controls

| | Joystick (port 2) | C64 keyboard |
|---|---|---|
| Left and right flippers | left, right (up = both) | left and right shift |
| Plunger: hold, then let go | down or fire | space |
| Nudge | fire while the ball is in play | space |

With `make run` the arrow keys and space on your computer are the joystick.

Hold left or right while you nudge to push that way. Jotun growls when you have nudged too much. Once more, and it wakes up: tilt.

## The table

Four flippers, three bumpers, slingshots, and four goals. The lamps in the shield show which ones are done, the text at the top says what is next.

| Goal | |
|---|---|
| Runes | hit all six rune stones, three on each side |
| Bridge | cross the rainbow bridge three times |
| Hammer | strike Thor's hammer three times |
| Giant | shoot the ball into Jotun's mouth |

With all four done it is Ragnarok: for 40 seconds everything scores five times as much. You have three balls, and one that is lost in the first seconds is given back.

The three best scores are shown on the title screen with their players' initials: left and right choose a letter, fire or space takes it.
They are kept until the machine is switched off.

## How it works

The idea comes from Benj Edwards' [BX3D](https://www.bxfoundry.com/bx3d/) for the NES, see [Credits](#credits).
Blender renders the table from 280 places, 40 along it and 7 to the side. `tools/encode.py` turns the pictures into characters
that they share, and the C64 draws a new one up to 25 times a second.

| | |
|---|---|
| Screen | multicolour characters in 4 bands, each with its own 256; one set for the near half of the table and one for the far |
| Picture | 920 character codes and 920 colours, straight from cartridge ROM |
| Tearing | the hidden screen is flipped in the border; colour RAM is rewritten just behind the beam |
| Flippers, ball | sprites, rendered for each place of the camera. The four flippers share four sprites |
| Controls | read 50 times a second in the interrupt. A flipper moves in the same frame, also while a picture is being drawn |
| Physics | four steps a frame against a map of the table's surfaces, made from the same shapes that Blender renders |
| Lamps | 18, switched on by changing the colour of their characters |
| Music | worked out in advance, 16 bytes for each 1/50 second, so playing it takes about 2% of the time. Flippers and effects borrow two of its three voices |

Comments in `src/main.s`, `src/irq.s` and `tools/mkcrt.py` cover the memory map, raster timing and cartridge layout.

## Changing things

`build/` is not in the repository. Before the first `make`, run `make frames tiles`: a couple of minutes on a fast computer.
The finished cartridge in `dist/` runs without that.

- **Table and camera:** `tools/config.py` has the shapes, for the picture and the physics both. `world/build_table.py` has the looks. Then `make frames tiles all`.
- **Rules and scores:** `src/goals.s`, then `make`. **Feel:** `tools/physics.py`.
- **Tunes:** `tools/music.py`, then `make`. **Title screen:** `src/title.s` and `tools/logo.py`.
- The cartridge has 7 of 128 chunks left.

`make test` runs the tests in a small 6502 emulator, whole games included. `python3 tools/live.py robot 700 4` plays the cartridge in VICE
and compares what is on the screen with the pictures it should be, pixel by pixel.

Needs Blender, cc65, VICE, and Python 3.11+ with NumPy, Pillow, PyTorch and pytest.
`tools/gif.py` records the animations above and also needs FFmpeg.

## Credits

**Idea, direction and supervision:** Kenneth Aastrøm ([@aastroem](https://github.com/aastroem)),
[What's The Frequency](https://whatsthefrequency.no).

**The technique:** [BX3D](https://www.bxfoundry.com/bx3d/) by Benj Edwards ([BX Foundry](https://www.bxfoundry.com),
[@benj-edwards](https://github.com/benj-edwards)), an experimental 3D scene codec for the NES. Moving through a 3D world
by way of pre-rendered views that share a library of tiles is his idea. This is a separate implementation for the C64; no code is shared.
The BX3D in this game's name is a nod to that. The game is not made or endorsed by BX Foundry.

**Inspiration:** [Theatre of Magic](https://pinside.com/pinball/machine/theatre-of-magic) (Bally, 1995), for what makes a good table.
The table, theme, graphics and music here are new.

**Also:** colours are matched with the Colodore palette by Philip "Pepto" Timmermann and Björn Ottosson's OkLab. The palette code and
the small 6502 emulator used by the tests come from [c64-photo-slideshow](https://github.com/aastroem/c64-photo-slideshow) (MIT).
Made with Blender, [cc65](https://cc65.github.io), [VICE](https://vice-emu.sourceforge.io) and PyTorch.

Commodore 64 and Theatre of Magic are trademarks of their owners. This is a fan project, not affiliated with or endorsed by them.

## Licence

[MIT](LICENSE), © 2026 Kenneth Aastrøm.

See also: [Seasons Greetings 3D](https://github.com/whatsthefrequency/xmas-64), a Christmas demo made in the same way.
