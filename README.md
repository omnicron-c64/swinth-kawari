# Swinth: Light Fantastic for Kawari

A native C64 visualizer for the [Turbo Chameleon 64](http://wiki.icomp.de/wiki/Chameleon)
running the [Kawari 1.20 cart core](https://github.com/omnicron-c64/kawari-chameleon64)
with its 6502 coprocessor. It brings back the 1985 C64 classic *Swinth /
Light Fantastic*: the original **Synth Sample** player and all nine of its
music selections drive six line-art effects drawn at 320×200 in 16 colours.

The release starts with an animated title screen and its own music (see
[INTRO.md](INTRO.md)). Press SPACE to start the visualizer.

![Intro screen](assets/loader/preview-3x.png)

## Run

Use a Kawari 1.20 core **with the 6502 coprocessor enabled**, in PAL or NTSC,
at normal C64 CPU speed. Download the release zip and use any of:

| File | Use |
| --- | --- |
| `light-fantastic-intro.crt` | 64 KB Magic Desk cartridge (hardware ID 19). Mount as Magic Desk and reset. Fastest startup. |
| `light-fantastic-intro.d64` | `LOAD"LIGHT FANTASTIC",8,1` then `RUN`. |
| `light-fantastic-intro.prg` | Load with a PRG loader, or `LOAD"LIGHT FANTASTIC",8,1` and `RUN`. |

The intro's music is also in the release as `luminous-ascent.sid` (PSID,
PAL) for any SID player.

The intro repeats until SPACE is pressed and released, then unpacks and starts
the visualizer. Both RGB and Y/C palettes are programmed; nothing is saved to
EEPROM or flash, and `RUN/STOP` restores the palette that was set before the
intro.

## Controls

| Key | Action |
| --- | --- |
| `1`–`9` | Select an original music track; automatic sequencing continues afterwards |
| `SPACE` | Next track |
| `F1` | Next effect; switches to manual effect selection |
| `F3` | Shift the colour family |
| `F5` | Toggle automatic effect changes, approximately every 15 seconds |
| `F7` | Freeze/unfreeze pattern motion; music and colour cycling continue |
| `+` / `-` | Increase/decrease movement speed, four settings |
| `T` | Classic mode: cycle trail length through 4, 8, 12 or 16 samples |
| `A` | Toggle antialiasing off/on; starts on (`AA+`), off is shown as `AA-` |
| `H` / `V` | Toggle horizontal / vertical reflection |
| `RUN/STOP` | Stop the renderer, restore the saved RGB/YUV palette and reset to BASIC |

The defaults are eight trail samples, antialiasing on, slow movement and
automatic effect changes. Classic starts with horizontal reflection; meshes
start without reflection so their structure remains clear. F1 restores those
per-mode reflection defaults and keeps your antialiasing choice. The upper
border shows the effect number/name, track and AA state; the lower border
cycles through the version, track, speed and control hints (`P` marks held
motion). Both use 5×7 glyphs in hires sprites. The music advances in the
original order and wraps to the first selection.

## Effects

1. **Swinth Classic** — full-width bouncing endpoints, crossing line trails and optional reflection.
2. **Radial Weave** — two counter-rotating rings connected into a dense, crossing star web.
3. **Spinning Cubes** — outer and inner perspective-projected wireframe cubes rotating in opposite directions.
4. **Double Helix** — two twisting rails joined by depth-varying rungs.
5. **Vortex Tunnel** — six breathing, twisting perspective rings and connecting depth rays.
6. **Lissajous Knot** — a closed, changing curve with multiple self-intersections.

The display is native 320×200×16 with drawing rows 4–199. The coprocessor
draws every line into a hidden frame while the C64 prepares the next one; DMA
clears, the blitter, and hardware multiply/divide do the rest. Hardware signed
multiplication interpolates the nodes between 32 keyframes, giving 256 smooth
animation positions. A full 64-step palette orbit takes about 15 seconds.

## Performance

Version 1.0 draws the same pictures as 0.4, pixel for pixel, much faster:

- a rewritten coprocessor line renderer with separate crisp and antialiased
  loops for X- and Y-major lines, and the four mirror passes in one loop;
- the next frame's geometry built while the coprocessor draws the current one;
- hardware multiply for keyframe tweening;
- a leaner frame turnaround: palette writes after the coprocessor starts,
  frame flips anywhere in the lower or upper border, DMA clears limited to the
  rows a frame actually drew, and the mailbox polled once per raster line.

Frames per second measured in Kawari VICE (60 frames per effect, antialiasing
on, default reflections):

| Effect | 0.4 PAL | 1.0 PAL | 0.4 NTSC | 1.0 NTSC |
| --- | ---: | ---: | ---: | ---: |
| Swinth Classic | 18.9 | 31.9 | 18.4 | 30.9 |
| Radial Weave | 6.3 | 19.0 | 6.6 | 20.0 |
| Spinning Cubes | 15.5 | 45.5 | 15.5 | 32.6 |
| Double Helix | 7.2 | 25.0 | 7.5 | 19.9 |
| Vortex Tunnel | 9.9 | 25.0 | 10.1 | 30.0 |
| Lissajous Knot | 9.2 | 24.6 | 10.0 | 27.5 |

Frames are presented on a field boundary, so rates settle on 50/n steps.

## Original program

The build needs the original 1985 program, which is **not included** in this
repository: [Swinth / Light Fantastic on CSDb](https://csdb.dk/release/?id=34529).
Save it as `LIGHT FANTASTIC.PRG` in the repository root. The build checks it:
18,617 bytes, SHA-256
`76d622e6070fa0d01c32e125d183f3411d9e165621aeff3a3aaed11853e496fb`.

## Build

Python 3.10 or later:

```text
python -m pip install -r requirements.txt
python intro/build_intro.py      # builds v1.0, then the intro release in build/
python intro/verify_intro.py     # runs intro, unpacking and handoff in a 6502/Kawari model
python intro/package_intro.py    # release zip
```

`intro/build_intro.py` first runs `tools/build.py`, which builds the
visualizer on its own (`build/swinth-kawari.prg`, `.d64`, `.crt`) and must
reproduce the v1.0 release byte for byte (`manifest.json`). More checks for
the visualizer:

```text
python tools/validate.py          # player comparison and pixel reference
python tools/check_controls.py
python tools/check_variety.py
python tools/check_byteboozer.py  # packer round trips through the original 6502 decruncher
```

`tools/run_vice.py`, `tools/check_scanout.py` and `tools/check_evidence.py`
run the visualizer in a Kawari-enabled VICE build (`x64sc`, for example from
[vicii-kawari-vice releases](https://github.com/omnicron-c64/vicii-kawari-vice/releases))
on Linux. Set `KAWARI_VICE` to the `x64sc` binary and `KAWARI_VICE_DATA` to
its data directory (ROMs); defaults are `x64sc` on the PATH and
`/usr/share/vice`.

## Validation

- **Visualizer v1.0:** PRG, D64 and CRT run in Kawari VICE in PAL and NTSC:
  boot, rendered frames, all nine tracks, automatic song advance and wrap, the
  music clock, coprocessor program and mailbox, all 62,720 drawing pixels,
  all 16 RGB/YUV colours, border text and the raster scheduler. Visually
  checked on a Turbo Chameleon 64 with an NTSC C64 on RGB output.
- **Intro:** executed in a py65/Kawari model in PAL and NTSC, including
  the VRAM unpacker, animation, SPACE handling, palette restore and handoff;
  the unpacked v1.0 matched its release byte for byte, and the cartridge boot
  was run too. The intro PRG was also checked on a Turbo Chameleon 64 with an
  NTSC C64 on RGB output: the title animates, the music plays and SPACE
  starts v1.0. See [INTRO.md](INTRO.md) for details and limits.
- **Not yet done:** full Kawari VICE runs of the intro build; PAL and Y/C
  hardware checks.

## Repository layout

| Path | Contents |
| --- | --- |
| `src/` | Visualizer: host program, coprocessor renderer, geometry, border UI, cartridge boot |
| `tools/` | Assembler front end (py65), media writers, build, checks, VICE runners, ByteBoozer packer |
| `intro/` | Intro program, handoff stub, ByteBoozer depacker generator, build/verify/package scripts |
| `assets/loader/` | Title picture, overlay animation atlas, palettes and their manifest |
| `assets/music/` | Intro music ("Luminous Ascent"): player, PAL/NTSC tables, SID file |
| `docs/TECHNICAL.md` | Visualizer memory layout, timing and rendering notes |

## Credits and licence

*Swinth / Light Fantastic* (1985) is by Carl A. Meahl Jr., Glen E. Bredon
and Georg Feil. Its player and music bytes are taken from your copy of the
original at build time, with the old IRQ installation bypassed and its
bank-return trampoline adapted; the music is not rearranged. The original's
rights remain with its authors; it is not included here and is not
relicensed.

ByteBoozer is by HCL of Booze Design
([CSDb release 33093](https://csdb.dk/release/?id=33093)). `tools/byteboozer.py`
is a Python port of its cruncher (output byte-identical to the original C
packer for this build), and `intro/bb_depacker.py` adapts its 2003 decruncher,
including a version that unpacks straight into Kawari VRAM. The original
source carries no licence statement; credit for the format and decruncher
belongs to HCL.

The Kawari host program, coprocessor renderer, intro, title art, intro music
and tools are new and provided under GPL-3.0 (see [LICENSE](LICENSE)). The
assembler front end, media writers, blitter routines and YUV conversion come
from the [Kawari Christmas demo](https://github.com/omnicron-c64/kawari-christmas-demo).
