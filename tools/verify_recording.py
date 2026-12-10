import argparse
import json
from pathlib import Path
import subprocess
import wave
import numpy as np


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--standard',choices=['pal','ntsc'],required=True)
    args=p.parse_args()
    b=Path(__file__).resolve().parents[1]/'build'
    version=json.loads((b/'manifest.json').read_text())['version']
    out=b/f'recording-v{version}-{args.standard}-full'
    video=out/f'swinth-v{version}-{args.standard}-all-effects.mp4'
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format',
                                            '-of','json',str(video)]))
    v=next(s for s in info['streams'] if s['codec_type']=='video')
    a=next(s for s in info['streams'] if s['codec_type']=='audio')
    assert (v['width'],v['height'])==(704,544 if args.standard=='pal' else 494)
    with wave.open(str(out/'sid.wav'),'rb') as w:
        samples=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').astype(np.int32)
    rms=float(np.sqrt(np.mean(samples.astype(np.float64)**2)))
    assert rms>100 and np.count_nonzero(samples)>len(samples)*.8, 'Silent or invalid SID recording'
    decode=subprocess.run(['ffmpeg','-v','error','-i',str(video),'-f','null','-'],capture_output=True,text=True)
    assert decode.returncode==0 and not decode.stderr, decode.stderr
    subprocess.run(['ffmpeg','-v','error','-y','-ss','32','-i',str(video),'-frames:v','1',
                    str(out/'poster.png')],check=True)
    result={'decode':'PASS','video_codec':v['codec_name'],'audio_codec':a['codec_name'],
            'duration':float(info['format']['duration']),'size_bytes':int(info['format']['size']),
            'width':v['width'],'height':v['height'],'audio_rms':rms,
            'audio_peak':int(np.abs(samples).max()),'clipped_samples':int(np.count_nonzero(np.abs(samples)>=32767))}
    (out/'media-validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
