# Light Fantastic — Kawari Edition: the intro

The release starts with a 320×200, 16-colour title picture with palette
animation, blitted light effects and a title shimmer, and its own music,
*Luminous Ascent*. The intro repeats until SPACE is pressed and released, then
starts the Swinth v1.0 visualizer. The visualizer inside the intro is
byte-for-byte the v1.0 program built by `tools/build.py`.

## Run

- `light-fantastic-intro.crt`: 64 KB Magic Desk cartridge. Mount as Magic Desk and reset; recommended for immediate startup.
- `light-fantastic-intro.prg`: LOAD with `,8,1`, then RUN; BASIC entry SYS 2064.
- `light-fantastic-intro.d64`: `LOAD"LIGHT FANTASTIC",8,1` then RUN.

Use Kawari 1.20 with the 6502 coprocessor enabled, at normal C64 speed. The
intro auto-detects PAL/NTSC, uses the matching SID frequency table and
normalizes music and animation to a 50 Hz logical clock. The v1.0 controls
and all nine original selections begin after the intro. The SPACE keystroke is
consumed before handoff, so a held key does not immediately skip the
program's first tune.

## Intro behaviour

The 48-phase blitter sequence runs at 10 updates per second, repeating every
4.8 seconds: the title shimmer plus the helix spark, cube glint, tunnel pulse,
keyboard glint and outer-trail sparkle. Positions are sampled from the asset
manifest at five-tick intervals. All actors are restored in reverse order and
saved/drawn forward, following the Christmas demo's save-under conventions.
Palette entries 0–9 stay fixed; 10–15 follow a 24-step, 2.4-second colour
orbit.

The music starts quietly, with lead and bass on triangle waveforms throughout.
Its 15.36-second opening plays once; its 61.44-second main section repeats
without restarting the graphics. The player and generated PAL/NTSC tables are
in `assets/music/`.

The intro uses a closed standard border, no border sprites and no coprocessor
work. Blits and palette updates begin at raster 251; music runs after the
screen updates. PAL performs one logical tick per field; NTSC accumulates
50/60 ticks.

## ByteBoozer and handoff

Both the title art and the v1.0 program are packed with ByteBoozer by HCL /
Booze Design ([CSDb release 33093](https://csdb.dk/release/?id=33093)), using
`tools/byteboozer.py`, a Python port of its cruncher. For this build its
output is byte-identical to the original C packer.

The 50,497-byte v1.0 PRG packs to 22,979 bytes including ByteBoozer's
two-byte placement header. The screen, a 768-byte gap and the overlay atlas
pack to 14,060 bytes. Both streams and the intro engine fit in a 45,778-byte
PRG that ends before `$CF00`. Exact sizes and hashes are written to
`build/intro-build.json`.

At startup, an adaptation of HCL's decruncher (`intro/bb_depacker.py`)
writes the art directly into Kawari VRAM: literal output uses one
auto-increment port, and match copies read VRAM through the other port. The
format is unchanged. This avoids a second 40 KB staging image in CPU RAM.

On SPACE, the intro blanks the picture, stops SID output, waits for key
release and restores the RGB/YUV palette saved before the intro. It copies a
282-byte handoff/depacker stub below `$0801`, banks RAM in, and moves the
packed v1.0 stream backward to its high-memory placement. The CPU depacker
rebuilds v1.0 at its original address, sets the normal banking and jumps to
`$0810`. No intro IRQ is left installed; v1.0 initializes its own palettes,
sprites, buffers, music and coprocessor, and its palette restore on exit
returns to the pre-intro palette.

## Memory

| Resource | Address/range |
| --- | --- |
| Loaded intro and packed streams | $0801–$BAD0 |
| Luma conversion scratch | $CF00–$CF3F |
| Handoff/depacker stub | $0200–$0319, copied in a 512-byte padded block |
| ByteBoozer zero-page workspace | $02–$09 |
| Intro pointer workspace | $F0–$F3 and $FB–$FC |
| Screen in VRAM | $0000–$7CFF |
| Blank gap in VRAM | $7D00–$7FFF |
| Overlay atlas in VRAM | $8000–$9B2F |
| Six save-under buffers in VRAM | $C400–$E7FF |

The intro's CPU image, including its packed data, is disposable once handoff
starts: the rebuilt program overwrites the intro code while the low-memory
stub keeps running. The packed payload ends at `$FFF9`, below the hardware
vectors.

## Build and check

```text
python intro/build_intro.py
python intro/verify_intro.py
python intro/package_intro.py
```

`build_intro.py` needs the original `LIGHT FANTASTIC.PRG` in the repository
root (see the README). The intro reuses the Christmas demo's blitter and
composite-conversion routines (`intro/christmas-film-reference.asm`) and a
focused Kawari memory model (`intro/kawari_model.py`).

## Validation and limits

`verify_intro.py` runs the intro in the py65 6502 emulator with a model of the
Kawari registers, VRAM ports and blitter: startup, the VRAM unpacker,
animation, the real main-loop scheduling, SPACE handling, palette restore, the
high-memory move and the CPU depacker. PRG tests cover 480 logical ticks in
PAL and NTSC; cartridge tests also run the real Magic Desk boot/page copier
and 60 ticks per standard. Every sampled screen matched an independent
compositor of the assets, the overlay atlas stayed intact, and the handoff
output matched every byte of the v1.0 PRG. The D64's first file rebuilds the
PRG exactly. The longest modelled update is 8,214 cycles, with no blitter
write inside the raster rows it affects.

These are CPU/register and scanout-model checks. The model treats raster 51
as the first picture line and does not reproduce every bus, contention or SID
detail.

On hardware, the intro PRG was checked on a Turbo Chameleon 64 (Kawari core)
with an NTSC C64 on RGB output: the title animates, the music plays, and SPACE
hands off to the v1.0 visualizer. **Full Kawari VICE runs of the intro, and
PAL and Y/C hardware checks, are still outstanding.**
