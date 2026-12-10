"""Record the unmodified release in Kawari VICE, with its real SID audio."""
import os
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import wave


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--standard',choices=['pal','ntsc'],default='pal')
    p.add_argument('--stop-tick',type=int,default=4608)
    args=p.parse_args()
    root=Path(__file__).resolve().parents[1]
    b=root/'build'
    symbols=json.loads((b/'symbols.json').read_text())
    version=json.loads((b/'manifest.json').read_text())['version']
    out=b/f'recording-v{version}-{args.standard}-full'
    frames=out/'frames'
    frames.mkdir(parents=True,exist_ok=True)
    assert not list(frames.glob('frame-*.png')), 'Use a fresh recording directory'
    prg=b/'swinth-kawari.prg'
    condition=(f'(@ram:${symbols["ticks"]+1:04x} == ${args.stop_tick>>8:02x}) '
               f'&& (@ram:${symbols["ticks"]:04x} >= ${args.stop_tick&255:02x})')
    commands=[f'break ${symbols["frame_presented"]:04x}',f'load "{prg}" 0','g $0810','r',
              f'bsave "{out}/start.bin" 0 $0800 $cd40', 'delete',
              f'resourceset "SoundRecordDeviceArg" "{out}/sid.wav"',
              'resourceset "SoundRecordDeviceName" "wav"',
              f'resourceset "RecordFramesName" "{frames}/frame"',
              f'break ${symbols["irq_music"]:04x} if {condition}', 'x','r',
              f'bsave "{out}/end.bin" 0 $0800 $cd40','quit']
    mon=out/'record.mon'
    mon.write_text('\n'.join(commands)+'\n')
    cmd=[os.environ.get('KAWARI_VICE', 'x64sc'),'-default','-'+args.standard,
         '+warp','-speed','100','-sounddev','fs','-soundarg','/dev/null','-soundoutput','1',
         '-soundrate','48000','-directory',os.environ.get('KAWARI_VICE_DATA', '/usr/share/vice'),
         '-VICIIfilter','0','-VICIIsaturation','1000','-VICIIcontrast','1000',
         '-VICIIbrightness','1000','-VICIIgamma','2800','-VICIItint','1000',
         '-moncommands',str(mon),'-initbreak','ready','-limitcycles','130000000']
    metadata={'standard':args.standard,'prg_sha256':hashlib.sha256(prg.read_bytes()).hexdigest(),
              'unmodified_release':True,'command':cmd}
    (out/'recording.json').write_text(json.dumps(metadata,indent=2))
    with (out/'vice.log').open('w') as log:
        run=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=240)
    shots=sorted(frames.glob('frame-*.png'))
    assert (out/'end.bin').is_file(), (out/'vice.log').read_text()[-5000:]
    with wave.open(str(out/'sid.wav'),'rb') as w:
        audio_seconds=w.getnframes()/w.getframerate()
        metadata.update(audio_seconds=audio_seconds,sample_rate=w.getframerate(),channels=w.getnchannels())
    hz=985248 if args.standard=='pal' else 1022730
    cycles_per_frame=19656 if args.standard=='pal' else 17095
    fps=f'{hz}/{cycles_per_frame}'
    seconds=len(shots)*cycles_per_frame/hz
    metadata.update(frames=len(shots),fps=fps,video_seconds=seconds,exit_code=run.returncode,
                    audio_video_duration_difference=audio_seconds-seconds)
    assert len(shots)>4000 and abs(audio_seconds-seconds)<.15, metadata
    assert run.returncode==0
    # Nearest-neighbor vertical doubling restores native pixel proportions.
    # The entire VICE capture is retained, including every border pixel.
    output=out/f'swinth-v{version}-{args.standard}-all-effects.mp4'
    encode=['ffmpeg','-y','-framerate',fps,'-i',str(frames/'frame-%06d.png'),
            '-i',str(out/'sid.wav'),'-vf','scale=iw:ih*2:flags=neighbor,setsar=1',
            '-c:v','libx264','-preset','fast','-crf','16','-pix_fmt','yuv420p',
            '-c:a','aac','-b:a','192k','-af','apad','-t',str(seconds),'-movflags','+faststart',str(output)]
    with (out/'encode.log').open('w') as log:
        subprocess.run(encode,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
    metadata['video']=str(output)
    (out/'recording.json').write_text(json.dumps(metadata,indent=2)+'\n')
    print(json.dumps(metadata,indent=2))


if __name__=='__main__': main()
