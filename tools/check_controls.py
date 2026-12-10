"""Exercise actual host keyboard code against a CIA matrix model."""
import json
from py65.devices.mpu6502 import MPU
from build import BUILD
from validate import call


class CIA(list):
    pressed = None
    def __getitem__(self, address):
        if address == 0xdc01 and self.pressed is not None:
            row, bit = self.pressed
            return 255 ^ ((1 << bit) if super().__getitem__(0xdc00) == (255 ^ (1 << row)) else 0)
        if address == 0xdc01:
            return 255
        return super().__getitem__(address)


def main():
    s = json.loads((BUILD/'symbols.json').read_text())
    data = (BUILD/'swinth-kawari.prg').read_bytes()
    m = CIA([0]*65536)
    start = int.from_bytes(data[:2], 'little')
    m[start:start+len(data)-2] = data[2:]
    cpu = MPU(memory=m)
    def press(row, bit):
        m.pressed = (row, bit)
        m[s['ticks']] = (m[s['ticks']]+1)&255
        call(cpu, s['controls'])
        m.pressed = None
        m[s['ticks']] = (m[s['ticks']]+1)&255
        call(cpu, s['controls'])
    track_keys = [(7,0),(7,3),(1,0),(1,3),(2,0),(2,3),(3,0),(3,3),(4,0)]
    for i, key in enumerate(track_keys):
        press(*key)
        assert m[s['request_track']] == i+1, i+1
    m[s['track']] = 8
    press(7,4)
    assert m[s['request_track']] == 1, 'SPACE wrap'
    press(0,4)
    assert m[s['effect']] == 1 and m[s['auto_fx']] == 0, 'F1'
    for effect in (2,3,4,5,0,1):
        press(0,4)
        assert m[s['effect']] == effect, 'F1 effect cycle'
        assert m[s['symmetry']] == (5 if effect==0 else 4), 'F1 reflection defaults and AA preservation'
    press(0,5)
    assert m[s['palette_offset']] == 16, 'F3'
    press(0,6)
    assert m[s['auto_fx']] == 1, 'F5'
    press(0,3)
    assert m[s['paused']] == 1, 'F7'
    for _ in range(6): press(5,0)
    assert m[s['speed']] == 4, '+'
    for _ in range(6): press(5,3)
    assert m[s['speed']] == 1, '-'
    for length in (12,16,4,8):
        press(2,6)
        assert m[s['tail_length']] == length, 'T'
    press(1,2)
    assert m[s['symmetry']] == 0, 'A disables default AA'
    press(3,5)
    assert m[s['symmetry']] == 1, 'H'
    press(3,7)
    assert m[s['symmetry']] == 3, 'V'
    press(7,7)
    assert m[s['quit']] == 1, 'STOP'
    result = {'accepted': True, 'tracks': 9, 'controls': ['SPACE','F1','F3','F5','F7','+','-','T','A','H','V','STOP']}
    (BUILD/'controls-validation.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
