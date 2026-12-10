"""Bounded, real Kawari VICE runs for all video standards/media."""
from pathlib import Path
import os
import argparse
import json
import subprocess
from effects import scenes


def reader_commands(symbols, output):
    """A native 6510 reader snapshots actual VRAM, with I/O side effects.

    Monitor memory peeks do not emulate the Kawari port latch. The helper
    saves the interrupted host's registers, reads to unused RAM $6000-$6fff,
    then jumps back to the existing presentation breakpoint. Scratch is
    $6000-$6fff; helper code is in free RAM $cf00, above the original music.
    """
    result = []
    # Snapshot both frames; the last 768 bytes of each bank are also useful
    # for checking the renderer/tables/mailbox layout.
    for part in range(16):
        program = bytearray.fromhex('48 8a 48 98 48 08')
        def lda_sta(value, address):
            program.extend([0xa9, value, 0x8d, address & 255, address >> 8])
        lda_sta(0, 0xd035)
        lda_sta(0, 0xd036)
        lda_sta(1, 0xd03f)
        lda_sta(0, 0xd039)
        lda_sta(part*16, 0xd03a)
        for page in range(16):
            program.extend([0xa2, 0, 0xad, 0x3b, 0xd0, 0x9d, 0, 0x60+page,
                            0xe8, 0xd0, 0xf7])
        program.extend(bytes.fromhex('28 68 a8 68 aa 68 4c'))
        program.extend(symbols['frame_presented'].to_bytes(2, 'little'))
        result += [f'> ${0xcf00+i:04x} '+ ' '.join(f'${v:02x}' for v in program[i:i+64])
                   for i in range(0, len(program), 64)]
        result += ['g $cf00', f'bsave "{(output/f"vram-{part}.bin").as_posix()}" 0 $6000 $6fff']
    # All 256 overlay registers, including independent RGB/YUV readback.
    program = bytearray.fromhex('48 8a 48 98 48 08 a9 20 8d 3f d0 a9 00 8d 3a d0 a2 00')
    program.extend(bytes.fromhex('8e 39 d0 ad 3b d0 9d 00 60 e8 d0 f4'))
    program.extend(bytes.fromhex('28 68 a8 68 aa 68 4c'))
    program.extend(symbols['frame_presented'].to_bytes(2, 'little'))
    result += ['> $cf00 '+' '.join(f'${v:02x}' for v in program), 'g $cf00',
               f'bsave "{(output/"overlay.bin").as_posix()}" 0 $6000 $60ff']
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--vice', default=os.environ.get('KAWARI_VICE', 'x64sc'))
    p.add_argument('--data', default=os.environ.get('KAWARI_VICE_DATA', '/usr/share/vice'))
    p.add_argument('--standard', choices=['pal', 'ntsc'], default='pal')
    p.add_argument('--media', choices=['prg', 'd64', 'crt'], default='prg')
    p.add_argument('--frames', type=int, default=60)
    p.add_argument('--audit', action='store_true', help='Native VRAM and palette readback')
    args = p.parse_args()
    root = Path(__file__).resolve().parents[1]
    build = root/'build'
    symbols = json.loads((build/'symbols.json').read_text())
    if args.audit: assert symbols['data_end']<0x6000, 'Audit scratch overlaps program'
    out = build/f'vice-{args.standard}-{args.media}'
    out.mkdir(exist_ok=True)
    commands = [f'break ${symbols["frame_presented"]:04x}']
    if args.media == 'prg':
        commands += [f'load "{(build/"swinth-kawari.prg").as_posix()}" 0', 'g $0810']
    else:
        commands += ['x']
    commands += ['x']*(args.frames-1)
    commands += [f'screenshot "{(out/"screen.png").as_posix()}" 2',
                 f'bsave "{(out/"ram.bin").as_posix()}" 0 $0800 $cd40',
                 f'bsave "{(out/"ui.bin").as_posix()}" 0 $e000 $e83f']
    if args.audit:
        commands += reader_commands(symbols, out)
        for name, flags in [('aa-off',1),('aa-on',5)]:
            commands += [f'> ${symbols["symmetry"]:04x} ${flags:02x}']+['x']*3
            commands += [f'screenshot "{out}/{name}-screen.png" 2',
                         f'bsave "{out}/{name}-ram.bin" 0 $0800 $cd40',
                         f'bsave "{out}/{name}-ui.bin" 0 $e000 $e83f']
    # Exercise every manual track selection and every effect family.
    for i in range(9):
        commands += [f'> ${symbols["request_track"]:04x} ${i+1:02x}', 'x', 'x',
                     f'bsave "{(out/f"track-{i+1}.bin").as_posix()}" 0 $0800 $cd40']
    for i in range(6):
        commands += [f'> ${symbols["auto_fx"]:04x} 00', f'> ${symbols["effect"]:04x} ${i:02x}']
        commands += [f'> ${symbols["symmetry"]:04x} ${scenes()[i]["reflections"]|4:02x}']
        commands += ['x']*10
        commands += [f'screenshot "{(out/f"effect-{i+1}.png").as_posix()}" 2']
        commands += [f'bsave "{(out/f"effect-{i+1}.bin").as_posix()}" 0 $0800 $cd40']
    # Exercise the original all-voices-ended signal, including track 9 wrap.
    for i in range(9):
        commands += ['> $02db 00', 'x', 'x',
                     f'bsave "{(out/f"advance-{i+1}.bin").as_posix()}" 0 $0800 $cd40']
    commands += [f'bsave "{(out/"final.bin").as_posix()}" 0 $0800 $cd40', 'quit']
    monitor = out/'run.mon'
    monitor.write_text('\n'.join(commands)+'\n')
    cmd = [args.vice, '-default', '-'+args.standard, '-warp', '+sound', '-directory', args.data,
           '-VICIIfilter', '0', '-VICIIsaturation', '1000', '-VICIIcontrast', '1000',
           '-VICIIbrightness', '1000', '-VICIIgamma', '2800', '-VICIItint', '1000',
           '-moncommands', str(monitor), '-initbreak', 'ready' if args.media == 'prg' else 'reset',
           '-limitcycles', '250000000']
    if args.media != 'prg':
        cmd += ['-autostart', str(build/f'swinth-kawari.{args.media}')]
    for stale in out.glob('*.bin'):
        stale.unlink()
    log = out/'vice.log'
    with log.open('w') as f:
        result = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, timeout=240)
    def state(name):
        data = (out/name).read_bytes()
        assert len(data) == 0xcd40-0x0800+1, len(data)
        def byte(label): return data[symbols[label]-0x0800]
        def word(label):
            a = symbols[label]-0x0800
            return int.from_bytes(data[a:a+2], 'little')
        return {'rate': byte('video_rate'), 'track': byte('track')+1,
                'ticks': word('ticks'), 'music_ticks': word('music_ticks'),
                'raster_irqs': word('raster_irqs'),
                'all_irqs': word('all_irqs'), 'late_irqs': byte('late_irqs'),
                'aa_enabled': bool(byte('symmetry')&4),
                'frames': word('frames'), 'effect': byte('effect')+1,
                'sid_volume': data[0x9b7c-0x0800], 'quit': byte('quit')}
    try:
        first = state('ram.bin')
        final = state('final.bin')
        tracks = [state(f'track-{i+1}.bin') for i in range(9)]
        advances = [state(f'advance-{i+1}.bin') for i in range(9)]
        assert first['rate'] == (50 if args.standard == 'pal' else 60), first
        assert first['frames'] == args.frames-1, first
        assert first['aa_enabled'], 'Antialiasing must be enabled at startup'
        assert all(t['track'] == i+1 for i, t in enumerate(tracks)), tracks
        assert all(t['track'] == i+1 for i, t in enumerate(advances)), advances
        assert final['music_ticks'] == final['ticks'] and final['ticks'] > first['ticks'], final
        assert all(t['ticks'] == t['raster_irqs']*50//t['rate'] for t in [first, final, *tracks, *advances])
        assert all(t['late_irqs']==0 and abs(t['all_irqs']-7*t['raster_irqs'])<=7
                   for t in [first,final,*tracks,*advances]), 'Late/missing UI IRQ stage'
        assert all((out/f'effect-{i+1}.png').is_file() for i in range(6))
        accepted = result.returncode == 0
        report = {'accepted': accepted, 'standard': args.standard, 'media': args.media,
                  'initial': first, 'final': final, 'manual_tracks': tracks, 'automatic_advances': advances}
    except (AssertionError, FileNotFoundError) as exc:
        report = {'accepted': False, 'error': str(exc), 'standard': args.standard, 'media': args.media}
    (out/'results.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))
    if not report['accepted']:
        print(log.read_text(errors='replace')[-5000:])
        raise SystemExit(1)


if __name__ == '__main__':
    main()
