# Jotun Pinball

3D pinball on a stock PAL Commodore 64, with a camera that glides and zooms after the ball. It runs from a 1 MB EasyFlash cartridge.

The giant Jotun has stolen Thor's hammer. Light the runes, cross the rainbow bridge, strike the hammer and feed the giant,
and Ragnarok begins.

![The title screen: the camera sails over the table, with the name of the game in front](docs/title.gif)

![Multiball: three balls on the table at once in Ragnarok](docs/multiball.gif)

![Pulling the plunger with the power bar, and a launch all the way round. The upper left flipper knocks the ball at Thor's hammer](docs/launch.gif)

![The upper right flipper shoots the ball up the rainbow bridge, and it rolls down the rails](docs/bridge.gif)

![Ragnarok: its name is hammered on to the table, which flashes through new colours](docs/ragnarok.gif)

<sub>Recorded from the cartridge in VICE, played by the test robot.</sub>

**Seen on YouTube:** Martin Piper plays it and [takes it apart in a debugger](https://www.youtube.com/watch?v=8XVwqIP_jKk): banks, character sets, sprites and copy loops. "Nice game."

## What's new in 1.4.1

**Fixed**
- The picture no longer breaks up for a moment when both flippers are pressed again and again while the camera moves fast. On NTSC a flipper can still flicker now and then. Thanks to Martin Piper, who found it in his [video](https://youtu.be/8XVwqIP_jKk?t=597)!

## What was new in 1.4

**New**
- By request: you can turn the music off! Press M at any time, or push the joystick up on the title screen
- New music: Edvard Grieg's In the Hall of the Mountain King

**Better**
- Each letter of RAGNAROK lands with a blow of Thor's hammer, and then Jotun roars
- New charset: Torment from [ZX Origins](https://damieng.com/zx-origins) by DamienG

## What was new in 1.3

**New**
- Multiball! When Ragnarok begins, Jotun spits out two more balls. They bounce off each other, and the turn is only over when the last one is lost

**Better**
- A sharper and calmer picture
- The title screen says who made it

## What was new in 1.2

**New**
- A power bar when you pull the plunger. Green is a soft launch, yellow goes all the way round
- Ragnarok now announces itself in big letters, and the whole table flashes through new colours

**Better**
- The ball rolls behind the bumpers and the rails too, not only the bridge and the hammer
- New light, with real shadows, also under the ball
- More detail, and a clearer rainbow road
- The camera moves in smaller steps: 64 places along the table instead of 40
- The upper flippers have moved and are smaller. The right one catches a soft launch and can shoot at the rainbow bridge. The left one hangs along the wall: let the ball roll past, or knock it at Thor's hammer or up to the giant
- The rune stones, bumpers and lanes have moved, so every flipper has something to aim at
- The texts mention the joystick too, not only the space bar

**Fixed**
- A ball that gets stuck is shaken loose

**Download:** the cartridge is in the [latest release](https://github.com/whatsthefrequency/pinball-64/releases/latest).

**Play:** open `jotun-pinball.crt` in VICE, or `make run`. On real hardware it needs an EasyFlash-compatible
cartridge. So far it has only been tried in VICE.

**NTSC:** `jotun-pinball-ntsc.crt` is for NTSC machines (`make ntsc`, `make run-ntsc`). It stands still in every sixth frame, so game and music go at the same speed as on PAL. Only tried in VICE.

## Controls

| | Joystick (port 2) | C64 keyboard |
|---|---|---|
| Left and right flippers | left, right (up = both) | left and right shift |
| Plunger: hold, then let go | down or fire | space |
| Nudge | fire while the ball is in play | space |
| Music off and on | up, on the title screen | M, at any time |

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

With all four done it is Ragnarok: for 40 seconds everything scores five times as much, and Jotun spits out two more balls.
The camera follows the lowest one, and the turn is over when the last one is lost. With all three on the table the game runs a little slower.

You have three turns, and a ball that is lost in the first seconds of one is given back.

The three best scores are shown on the title screen with their players' initials: left and right choose a letter, fire or space takes it.
They are kept until the machine is switched off.

## How it works

The idea comes from Benj Edwards' BX3D for the NES, see [Credits](#credits).
Blender renders the table from 448 places, 64 along it and 7 to the side. `tools/encode.py` turns the pictures into characters
that they share, and the C64 draws a new one up to 25 times a second.

| | |
|---|---|
| Screen | multicolour characters in 4 bands, each with its own 256; one set each for the near, the middle and the far part of the table |
| Picture | 920 character codes and 920 colours, straight from cartridge ROM |
| Tearing | the hidden screen is flipped in the border; colour RAM is rewritten just behind the beam |
| Flippers, ball | sprites, rendered as the camera sees them. The four flippers share four sprites |
| Controls | read 50 times a second in the interrupt. A flipper moves in the same frame, also while a picture is being drawn. Only when the beam is about to overtake the colours is it drawn one frame later |
| Physics | four steps a frame against a map of the table's surfaces, made from the same shapes that Blender renders |
| Lamps | 18, switched on by changing the colour of their characters |
| Music | worked out in advance, 16 bytes for each 1/50 second, so playing it takes about 2% of the time. Flippers and effects borrow two of its three voices |
| Sound effects | each is a short list of steps for one to three voices. With the music off they have all three, and the ball that rolls is noise through the filter |

Comments in `src/main.s`, `src/irq.s` and `tools/mkcrt.py` cover the memory map, raster timing and cartridge layout.

## Changing things

`build/` is not in the repository. Before the first `make`, run `make frames tiles`: a couple of minutes on a fast computer.
The finished cartridge in `dist/` runs without that.

- **Table and camera:** `tools/config.py` has the shapes, for the picture and the physics both. `world/build_table.py` has the looks. Then `make frames tiles all`.
- **Rules and scores:** `src/goals.s`, then `make`. **Feel:** `tools/physics.py`.
- **Tunes:** `tools/music.py`, then `make`. **Sound effects:** `tools/sounds.py`, then `make`. **Title screen:** `src/title.s` and `tools/logo.py`.
- The cartridge is full: something has to go before anything big can be added.

`make test` runs the tests in a small 6502 emulator, whole games included. `python3 tools/live.py robot 700 4` plays the cartridge in VICE
and compares what is on the screen with the pictures it should be, pixel by pixel.

Needs Blender, cc65, VICE, and Python 3.11+ with NumPy, Pillow, PyTorch and pytest.
`tools/gif.py` records the animations above and also needs FFmpeg.

## Credits

**Idea, direction and supervision:** Kenneth Aastrøm ([@aastroem](https://github.com/aastroem)),
[What's The Frequency](https://whatsthefrequency.no).

**The technique:** BX3D by Benj Edwards (BX Foundry,
[@benj-edwards](https://github.com/benj-edwards)), an experimental 3D scene codec for the NES. Moving through a 3D world
by way of pre-rendered views that share a library of tiles is his idea. This is a separate implementation for the C64; no code is shared.

**The music:** In the Hall of the Mountain King, from Peer Gynt by Edvard Grieg (1875), arranged here for the C64's three voices.

**The letters:** Torment font by DamienG, https://damieng.com/zx-origins. The font belongs to DamienG and is not covered by the MIT licence.

**Inspiration:** [Theatre of Magic](https://pinside.com/pinball/machine/theatre-of-magic) (Bally, 1995), for what makes a good table.
The table, theme and graphics here are new.

**Also:** colours are matched with the Colodore palette by Philip "Pepto" Timmermann and Björn Ottosson's OkLab. The palette code and
the small 6502 emulator used by the tests come from [c64-photo-slideshow](https://github.com/aastroem/c64-photo-slideshow) (MIT).
Made with Blender, [cc65](https://cc65.github.io), [VICE](https://vice-emu.sourceforge.io) and PyTorch.

Commodore 64 and Theatre of Magic are trademarks of their owners. This is a fan project, not affiliated with or endorsed by them.

## Licence

[MIT](LICENSE), © 2026 Kenneth Aastrøm.

See also: [Seasons Greetings 3D](https://github.com/whatsthefrequency/xmas-64), a Christmas demo made in the same way.
