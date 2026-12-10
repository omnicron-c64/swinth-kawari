"""Package only outputs that match the completed validation manifest."""
from pathlib import Path
import hashlib
import json
import zipfile
from build import ROOT, BUILD


def main():
    report = json.loads((BUILD/'evidence-validation.json').read_text())
    for key in ('pal-prg','ntsc-prg','pal-d64','ntsc-d64','pal-crt','ntsc-crt',
                'pal-workspace-mask','ntsc-workspace-mask'):
        assert report[key]['accepted'], key
    for name, metadata in report['output_hashes'].items():
        assert hashlib.sha256((BUILD/name).read_bytes()).hexdigest() == metadata['sha256']
    common = [ROOT/'README.md', ROOT/'LICENSE', ROOT/'docs/TECHNICAL.md', BUILD/'manifest.json']
    binaries = [BUILD/name for name in report['output_hashes']]
    version = json.loads((BUILD/'manifest.json').read_text())['version']
    runtime_zip = BUILD/f'swinth-kawari-v{version}.zip'
    with zipfile.ZipFile(runtime_zip, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in common+binaries:
            name = f.name if f.parent == BUILD else f.relative_to(ROOT).as_posix()
            z.write(f, name)
        z.write(BUILD/'evidence-validation.json', 'validation.json')
        z.write(BUILD/'effect-variety-validation.json','effect-variety-validation.json')
        for f in sorted((BUILD/'vice-pal-prg').glob('effect-*.png')):
            z.write(f,'previews/'+f.name)
    source_zip = BUILD/f'swinth-kawari-v{version}-source.zip'
    with zipfile.ZipFile(source_zip, 'w', zipfile.ZIP_DEFLATED) as z:
        files = common + [ROOT/'LIGHT FANTASTIC.PRG', ROOT/'requirements.txt']
        files += list((ROOT/'src').glob('*.asm')) + list((ROOT/'tools').glob('*.py'))
        for f in files:
            name = f.name if f.parent == BUILD else f.relative_to(ROOT).as_posix()
            z.write(f, name)
    print(runtime_zip)
    print(source_zip)


if __name__ == '__main__':
    main()
