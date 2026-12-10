"""Independent pixel checks and register-for-register original music checks."""
from pathlib import Path
import json
import random
import sys
from py65.devices.mpu6502 import MPU
from PIL import Image
from assemble import assemble
from build import ROOT, BUILD, palette
from effects import scenes, lines_for


class Memory(list):
    def __init__(self):
        super().__init__([0]*65536)
        self.sid = []

    def __setitem__(self, key, value):
        if isinstance(key, int) and 0xd400 <= key <= 0xd418:
            self.sid.append((key, value))
        super().__setitem__(key, value)


def call(cpu, address, limit=100000):
    cpu.sp = 0xfd
    cpu.memory[0x1fe:0x200] = [0xfe, 0x7f]
    cpu.pc = address
    n = 0
    while cpu.pc != 0x7fff:
        cpu.step()
        n += 1
        if n > limit:
            raise AssertionError(f'6502 subroutine did not return: ${cpu.pc:04x}')


def music_check():
    original = (ROOT/'LIGHT FANTASTIC.PRG').read_bytes()[2:]
    score = original[0x1378-0x801:]
    port = (BUILD/'music.bin').read_bytes()
    # Exact provenance check: the sole score/player modification is the IRQ bypass.
    assert len(score) == len(port)
    assert all(a == b or i in range(0xaf, 0xb2) for i, (a, b) in enumerate(zip(score, port)))
    results = []
    for selection in (0x91, 2, 3, 4, 5, 6, 7, 8, 9):
        cpus = []
        init_cycles=0
        peak_cycles=0
        for data in (score, port):
            memory = Memory()
            memory[0x9000:0x9000+len(data)] = data
            memory[0x2da:0x2fa] = (BUILD/'music-stub.bin').read_bytes()
            memory[1] = 0x35
            memory[0x2db] = selection
            cpu = MPU(memory=memory)
            before=cpu.processorCycles
            call(cpu, 0x2da)
            init_cycles=max(init_cycles,cpu.processorCycles-before)
            cpus.append(cpu)
        assert cpus[0].memory.sid == cpus[1].memory.sid
        frames = 0
        # A full tune, including the original all-voices-ended signal.
        while cpus[1].memory[0x2db]:
            for cpu in cpus:
                cpu.memory.sid.clear()
                before=cpu.processorCycles
                call(cpu, 0x2ea)
                peak_cycles=max(peak_cycles,cpu.processorCycles-before)
            assert cpus[0].memory.sid == cpus[1].memory.sid, (selection, frames)
            frames += 1
            assert frames < 90000, f'Tune {selection} did not finish'
        assert peak_cycles+init_cycles<9000, 'Music exceeds sprite IRQ scheduling budget'
        results.append({'selection': selection, 'ticks': frames, 'seconds_at_50hz': frames/50,
                        'peak_play_cycles':peak_cycles,'init_cycles':init_cycles})
        print('Original music match:', results[-1], flush=True)
    return results


def ref_line(frame, line, mirror):
    x, y, xe, ye, colour = line
    dx, dy = abs(xe-x), abs(ye-y)
    sx, sy = (1 if xe >= x else -1), (1 if ye >= y else -1)
    n = max(dx, dy)
    # Geometric sample reference independent of the assembly's loop.
    for i in range(n+1):
        aa = bool(mirror & 4)
        if dx >= dy:
            xx = x + i*sx
            yy = y + ((i*dy+(0 if aa else dx//2))//dx if dx else 0)*sy
            rem = i*dy % dx if dx else 0
            neighbor = (xx, yy+sy)
        else:
            xx = x + ((i*dx+(0 if aa else dy//2))//dy)*sx
            yy = y + i*sy
            rem = i*dx % dy
            neighbor = (xx+sx, yy)
        samples = [(xx, yy, colour)]
        if aa and rem:
            thresholds = (n//4, n//2, n-n//4)
            bin_index = sum(rem >= t for t in thresholds)
            samples = [(xx, yy, max(0, colour-2*bin_index)),
                       (*neighbor, max(0, colour-(6-2*bin_index)))]
        for qx, qy, ink in samples:
            for px in ([qx, 319-qx] if mirror & 1 else [qx]):
                for py in ([qy, 199-qy] if mirror & 2 else [qy]):
                    assert 0 <= px < 320 and 4 <= py < 200
                    frame[py*320+px] = max(frame[py*320+px], ink)


def run_cp(lines, bank=0x80, mirror=3):
    memory = [0]*65536
    cp = (BUILD/'coproc.bin').read_bytes()
    memory[0x7d00:0x7d00+len(cp)] = cp
    memory[0xfd00:0xfdc8] = [(y*160)&255 for y in range(200)]
    memory[0xfdc8:0xfe90] = [(y*160)>>8 for y in range(200)]
    packet=[]
    for x,y,xx,yy,ink in lines:
        packet += [x&255,x>>8,y,xx&255,xx>>8,yy,ink]
    memory[0xfea0:0xfea0+len(packet)] = packet
    memory[0xfff0:0xfff4] = [1, bank, len(packet), mirror]
    cpu = MPU(memory=memory, pc=0x7d00)
    instructions = 0
    while memory[0xfff0]:
        cpu.step()
        instructions += 1
        assert instructions < 3000000, f'Coprocessor hung: ${cpu.pc:04x}'
    pixels = []
    for v in memory[(bank<<8)+4*160:(bank<<8)+200*160]:
        pixels += [v >> 4, v & 15]
    assert memory[0x7d00:0x7d00+len(cp)] == list(cp), 'CP damaged its program'
    return pixels, cpu.processorCycles


def graphics_check():
    random.seed(34529)
    cases = [(0, 6, 319, 193, 13), (319, 193, 0, 6, 8), (0, 100, 319, 100, 9),
             (160, 6, 160, 193, 11), (159, 99, 159, 99, 5), (255,10,256,190,12)]
    cases += [(random.randrange(320), random.randrange(6, 194),
               random.randrange(320), random.randrange(6, 194), random.randrange(1, 14)) for _ in range(100)]
    for bank in (0, 0x80):
        for mirror in range(8):
            for start in range(0, len(cases), 15):
                lines = cases[start:start+15]
                actual, _ = run_cp(lines, bank, mirror)
                expected = [0]*64000
                for line in lines:
                    ref_line(expected, line, mirror)
                assert actual == expected[4*320:200*320], (bank, mirror, start)
    geometry = scenes()
    timings = []
    for e, scene in enumerate(geometry):
        frames = []
        for phase in (16, 64, 112, 160):
            lines = lines_for(e,phase)
            actual, cycles = run_cp(lines, mirror=scene['reflections']|4)
            timings.append(cycles)
            image = Image.new('P', (320, 196))
            image.putdata(actual)
            image.putpalette([c*255//63 for rgb in palette(0) for c in rgb]+[0]*(768-48))
            frames.append(image.convert('RGB').resize((640, 392), Image.Resampling.NEAREST))
        sheet = Image.new('RGB', (1280, 784))
        for i, image in enumerate(frames):
            sheet.paste(image, ((i%2)*640, (i//2)*392))
        sheet.save(BUILD/f'effect-{e+1}-model.png')
    return {'random_lines': len(cases), 'banks': 2, 'mirror_modes': 4, 'antialias_modes': 2,
            'max_sample_cp_cycles': max(timings), 'mean_sample_cp_cycles': round(sum(timings)/len(timings))}


def main():
    result = {'graphics': graphics_check(), 'music': music_check()}
    (BUILD/'model-validation.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
