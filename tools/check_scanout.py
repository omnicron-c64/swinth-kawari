"""Capture frame zero while the CP has overwritten its visible workspace."""
from pathlib import Path
import os
import argparse
import json
import subprocess
from run_vice import reader_commands


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--standard', choices=['pal','ntsc'], default='pal')
    args = p.parse_args()
    root = Path(__file__).resolve().parents[1]
    b = root/'build'
    s = json.loads((b/'symbols.json').read_text())
    out = b/f'scanout-{args.standard}'
    out.mkdir(exist_ok=True)
    commands = [f'break ${s["frame_presented"]:04x}', f'load "{b}/swinth-kawari.prg" 0', 'g $0810']
    commands += ['x']*19  # even presentation: frame zero visible
    commands += ['delete', f'break ${s["main_loop"]:04x}', 'x', 'delete',
                 f'break ${s["irq_music"]:04x}', 'x',
                 f'screenshot "{out}/screen.png" 2',
                 f'bsave "{out}/ram.bin" 0 $0000 $ffff']
    reader = reader_commands(dict(s, frame_presented=s['irq_music']), out)
    # Only the first 4096-byte chunk is needed for the live workspace check.
    end = next(i for i, c in enumerate(reader) if c.startswith('bsave'))
    commands += reader[:end+1] + ['quit']
    mon = out/'run.mon'
    mon.write_text('\n'.join(commands)+'\n')
    cmd = [os.environ.get('KAWARI_VICE', 'x64sc'),'-default','-'+args.standard,'-warp','+sound',
           '-directory',os.environ.get('KAWARI_VICE_DATA', '/usr/share/vice'),'-VICIIfilter','0',
           '-VICIIsaturation','1000','-VICIIcontrast','1000','-VICIIbrightness','1000',
           '-VICIIgamma','2800','-VICIItint','1000','-moncommands',str(mon),
           '-initbreak','ready','-limitcycles','12000000']
    with (out/'vice.log').open('w') as f:
        run = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, timeout=60)
    assert run.returncode == 0
    assert (out/'screen.png').is_file() and (out/'vram-0.bin').is_file()
    print(out)


if __name__ == '__main__':
    main()
