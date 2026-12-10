# Engine notes

## Memory and ownership

| Space | Range | Contents |
| --- | --- | --- |
| C64 RAM | `$0801` through `data_end` | BASIC entry, host, geometry, palettes, sprite font |
| C64 RAM | `$7000–$7511` | CP image, uploaded to VRAM once at startup |
| C64 RAM | `$9000–$CD3F` | Original player and score, at their original relocated addresses |
| C64 RAM | `$02DA–$02F9` | Original bank trampoline, adapted to return from IRQ subroutines |
| C64 zero page | `$09/$0A`, `$9E/$9F`, `$B0/$B1` | Original player's workspace |
| C64 zero page | `$F0–$FA` | Host workspace; the music does not touch it |
| C64 RAM | `$E000–$E7FF` | Two 1024-byte UI pages; each has eight top and eight footer sprites |
| C64 RAM | `$E800–$E83F` | Shared opaque four-row workspace mask sprite |
| C64 RAM | `$FBF8–$FBFF` | Sprite pointers in the legacy `$F800` screen, VIC bank 3 |
| VRAM | `$0000–$7CFF` | Frame zero, 32000 bytes |
| VRAM | `$7D00–$8211` | Coprocessor program (1298 bytes, limit `$827F`); it continues into frame one's four masked top rows |
| VRAM | `$8000–$FCFF` | Frame one, 32000 bytes |
| VRAM | `$FD00–$FE8F` | 200 row-address low bytes followed by 200 high bytes |
| VRAM | `$FEA0–$FF7F` | Up to 32 seven-byte line commands: x low/high, y, x low/high, y, ink |
| VRAM | `$FFF0–$FFF3` | Request, destination bank high byte, command byte count, flags |

The coprocessor's zero page and hardware stack occupy the first 512 bytes of
frame zero. No graphics is drawn there. At the end of a job the CP sets the
request byte to zero and waits using only absolute loads and jumps. It touches
neither zero page nor stack during that wait. Before frame zero is displayed,
the host clears its first four blank scanlines (640 bytes). Each subsequent
job resets SP and initializes all of the CP workspace it uses.

While frame zero is visible and the CP draws frame one, those workspace
writes still occur in the visible bank. Seven expanded foreground sprites
therefore cover the top four rows with black. Their shared four-row shape
lives in **C64 DRAM `$E800`**, which is separate from VRAM. Sprite pointers use
the legacy screen at `$F800` in VIC bank 3. This mask is one of three sprite
bands multiplexed by raster IRQ. Clearing rows at a bank flip alone
would not prevent scratch writes from appearing during the following frame.

The host DMA-clears the hidden frame and uploads the next packet. The clear
covers only the rows that frame last drew: each packet's Y range, widened by
one row for the antialiasing neighbour and joined with its V-mirror image, is
recorded per bank and clamped to rows 4–199. Both banks start with the full
range recorded. The blitter initializes the other empty framebuffer at startup.
Every host VRAM upload clears both port index registers first: the blitter
uses those same registers for base pointers. Omitting this reset displaces
the uploaded CP program on real interfaces and in VICE.

Packet bytes and parameters are committed before the request byte. The host
does not modify the hidden frame while the CP is drawing it. It re-addresses
the mailbox before each read, rather than relying on a cached port read.
There is no full-frame copy at presentation: `$D038` selects the completed
32 KB bank directly.

## Drawing

Coordinates cover the full 320-pixel width with 9-bit X and 8-bit Y. The DDA
uses 16-bit differences, error and step counts, including segments longer than
255 pixels. Lines can cross both centre axes without reflection. H/V optionally
add copies reflected around x=159.5 and y=99.5. The taller geometry uses rows
6–193, leaving room for the edge filter's neighbor pixel. Maximum-index
blending keeps bright foreground lines intact where trails cross. The CP
renderer has four inner loops: crisp and antialiased, each for X- and Y-major
lines. Reflection runs the same loop up to four times with mirrored endpoints
(`x' = 319 - x`, `y' = 199 - y`); passes disabled by the flags are skipped.

The crisp renderer uses nearest-sample integer DDA. The antialiased mode uses
four fractional-coverage bins, shading the primary and adjacent minor-axis
pixel with palette brightness levels. It is an approximation using the
available 16-colour palette, not arbitrary RGB alpha blending. `A` toggles the
mode without changing the music or the framebuffer protocol.

Each effect has a different node/edge graph, with 32 keyframes. The host uses
signed hardware multiplication for three-bit fractional node interpolation,
then expands normalized X to 0–319 through lookup tables and packages edges.
Classic samples its two endpoints at several times spaced five phase steps
apart; the other modes connect up to 32 interpolated nodes with up to 32 edges.
The CP performs all rasterization. F1 restores each effect's reflection default;
border sprite text identifies the selected mode. Geometry and CP code fit in RAM,
so the cartridge is a loader rather than a streaming asset store. The Magic
Desk bank switch is performed from the RAM copier, including
the first bank switch, so execution cannot disappear under a ROM bank change.

## Timing and arithmetic

The host measures whether the raster extends past line 287 to distinguish
PAL from NTSC, rather than depending on the KERNAL's PAL flag (which need not
have been initialized on cartridge cold start).

The music stage is at raster line 80. A rate accumulator calls the original player
on every PAL frame and on five out of six NTSC frames. This preserves nearly
the same musical tempo on the two video standards. Actual PAL/NTSC field
rates and SID clock pitches remain those of the selected hardware standard.
The music uses the original player's RAM/SID interface. Sprite stages only
write legacy VIC registers and sprite pointers. Neither touches Kawari's
shared port or arithmetic registers.

The seven raster stages are:

| Line | Work |
| --- | --- |
| 16 | Publish a completed UI page; place eight unexpanded hires sprites at Y=27 |
| 45 | Reuse seven sprites as the black workspace mask at Y=50 |
| 53 | Enable the mode-2 hires display after the mask setup, within the four masked rows |
| 80 | Play the music tick, leaving ample time before the next sprite stage |
| 236 | Reuse eight sprites for the footer at Y=250 |
| 248 | Disable hires display, retaining mode 2; select 24 rows after its closing comparison has passed |
| 252 | Restore 25 rows after its closing comparison has passed |

The last two stages hold the vertical border open, exposing sprites above and
below the picture. Top text occupies only sprite rows 11–17, finishing by
raster 44; the mask transition is unrolled to meet Y=50 sprite DMA. Footer
text occupies only the first seven sprite rows, fitting NTSC as well as PAL.
Each text band is 192 pixels wide, with no X/Y expansion or multicolour.

On the TC64 core, opening the legacy vertical border also permits hires
fetch/shift activity outside the 200-line picture. V0.3 consequently showed
bottom-border stripes on NTSC RGB hardware despite clean VICE captures.
V0.4 writes $D037=$40 outside the picture and $50 at line 53. Legacy screen
and colour RAM are cleared to black so the opened border stays clean.
The former upper status row is blank, since the hardware RGB viewport cropped
it; all essential status fits in the surviving row at lines 38–44.

The host renders a UI page only on status/control-hint changes. It fills the
inactive page completely and publishes one ready pointer byte; line 16 adopts
that page for both text bands. The music IRQ preserves all host registers and
does not use the font renderer's zero-page pointers. Model validation records
peak player/init cycle counts and checks their combined conservative budget
below 9000 cycles; native runs record late IRQ stages separately.

Animation phase is the low eight bits of `(ticks * speed) >> 1`, using the
hardware unsigned multiply. Palette phase is `(ticks / 12 + offset) & 63`,
using hardware unsigned divide. Luma conversion uses the hardware multiplier
again to scale the gamma table to the board's black-to-white range.

While the CP draws one frame, the host builds the next frame's geometry into a
separate packet buffer. At the next launch it only clears, uploads and starts
the job; the palette is written after the CP has started. The packet is rebuilt
first if a key changed the effect or trail length in the meantime.

The host polls the mailbox once per raster line and waits for a finished job
and a border opportunity (raster 253 onwards, or lines 0–11) before
presenting. It briefly masks IRQs, **rechecks both raster high and low bits**,
clears the first four rows when needed and switches `$D038`, then releases
IRQs. The commit window opens after the last lower-border IRQ stage and ends
before the line-16 sprite setup. The recheck
prevents an IRQ or raster wrap between the high/low reads. No long graphics work is
performed with IRQs masked. Geometry progresses from logical time, so a more
expensive frame changes drawing cadence rather than slowing the music clock.

## RGB and YUV

Each palette orbit entry contains 16 records of six bytes: R, G, B (0–63),
linear Y (0–63), phase (0–255) and chroma amplitude (0–15). UI entries 14 and
15 remain fixed during colour cycling. The palette is rewritten only when
its slow phase changes or the user shifts the colour family.

Y, U and V follow the Christmas demo's conversion:
`Y=.299R+.587G+.114B`, `U=.492(B-Y)`, `V=.877(R-Y)`.
Phase is `atan2(V,U)` in 256 angular steps; amplitude is approximately
`50*hypot(U,V)`, clamped to 15. The board's `$80` black level is read at startup
(fallback 25 for implausible values). Y is gamma-adjusted with exponent .45
and scaled to that black level through white=63.

Every RGB channel, luma `$A0+i`, phase `$B0+i` and amplitude `$C0+i` receives
an explicit address write. There is no dependence on YUV auto-increment,
the unreliable configurable-luma capability bit, or read-after-write latch
behavior. Unsupported analogue registers may ignore writes; digital RGB
still works. Palette persistence and SPI programming are never enabled.

## Music preservation

The source range `$1378–$50B7` is relocated unchanged to `$9000–$CD3F`, except
for `$90AF–$90B1`, changed to `JMP $02EE` to bypass the old vector installation.
The original `$02DA` trampoline retains its bank save/restore, with CLI/old
KERNAL IRQ chaining replaced by ordinary subroutine returns. Selections are
`$91,2,3,4,5,6,7,8,9`, matching the original graphics sequence. The title's
selection 10 is a silent stop entry, not an additional musical track.

The original all-voices-ended signal writes zero to `$02DB`; the host uses
that exact signal to advance. Manual selection is queued to the music IRQ,
so initialization and playback cannot race. The player is reinitialized
without resetting the SID model or synthesizing a replacement arrangement.

`validate.py` compares every SID write of the original and adapted player
through each complete selection. Durations are retained in
`build/model-validation.json`; together they are about 25 minutes at 50 Hz.

## Evidence and limits

The 6502 model tests both banks, all four symmetry combinations, crisp and
antialiased drawing, degenerate/horizontal/vertical/reversed lines and seeded
random lines. A separate CIA matrix model invokes the actual host control
routine for every implemented key, including boundary speed and tail settings.

The VICE runner boots all three media in PAL and NTSC. It checks the exact
music/raster rate relationship, track selection and the end-signal transition
through all nine tracks. Automatic-advance integration tests inject the
original end signal; full tune endings are independently covered by the
complete player comparison.

For native framebuffer audits a temporary 6510 helper is placed in unused
host RAM `$CF00`. It saves registers, reads VRAM through real Kawari I/O into
`$6000–$6FFF`, and returns to the presentation breakpoint. The runner checks
that this scratch area does not overlap the host. Monitor peeks alone
do not reproduce the port latch. The helper is test-only and is absent from
the distributable program. Its 17 returns are excluded from flip-timing checks.
Every effect's real host packet is compared with a separate Python geometry
reference, checking interpolation as well as topology. `check_variety.py` also
checks proper line intersections, movement across both axes, and distinct graphs.
The sprite UI is decoded back into text and every visible glyph pixel is
compared against the captured image. AA-off and AA-on profiles verify that the
indicator and renderer flag agree. The all-stage counter must agree with seven
IRQs per music raster event, with no late stages.

No FPGA image, emulator source, EEPROM, or persistent hardware settings were
changed. Hardware analogue colour, signal quality and actual TC64 arbitration
still need validation on the RGB and Y/C cores.
