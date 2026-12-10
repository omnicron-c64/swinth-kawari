"""Package only the integrated binaries that passed the current model checks."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'build'


def package():
    report=json.loads((BUILD/'intro-build.json').read_text())
    tests=json.loads((BUILD/'intro-validation.json').read_text())
    assert len(tests['results'])==4 and tests['d64']['prg_exact']
    assert all(r['beam_hits']==0 and r['v1_payload_exact']=='passed' for r in tests['results'])
    for name,info in report['files'].items():
        assert hashlib.sha256((BUILD/name).read_bytes()).hexdigest()==info['sha256']
    runtime=BUILD/'swinth-kawari-v1.0-intro.1.zip'
    with zipfile.ZipFile(runtime,'w',zipfile.ZIP_DEFLATED) as z:
        for name in report['files']:z.write(BUILD/name,name)
        for name in ['INTRO.md','LICENSE']:z.write(ROOT/name,name)
        for name in ['intro-build.json','intro-validation.json']:z.write(BUILD/name,name)
        if (BUILD/'source-rebuild-validation.json').exists():z.write(BUILD/'source-rebuild-validation.json','source-rebuild-validation.json')
        for p in BUILD.glob('intro-*.png'):z.write(p,'previews/'+p.name)
    # Source archives come from the git repository (GitHub release source zip);
    # the original 1985 PRG is not redistributed.
    for p in [runtime]:
        with zipfile.ZipFile(p) as z:assert z.testzip() is None
        print(str(p.resolve()),p.stat().st_size,flush=True)


if __name__=='__main__':package()
