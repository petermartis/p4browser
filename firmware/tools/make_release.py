#!/usr/bin/env python3
"""Package the built P4 images and sanitized deployment files; never reads NVS."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile

REPO = Path(__file__).resolve().parents[2]
EXPECTED = [0x2000, 0x8000, 0xd000, 0x10000]


def load_layout(build):
    build = Path(build).resolve()
    data = json.loads((build / 'flasher_args.json').read_text())
    if data['extra_esptool_args']['chip'] != 'esp32p4' or data['flash_settings'] != {
            'flash_mode': 'dio', 'flash_size': '16MB', 'flash_freq': '80m'}:
        raise ValueError('Unexpected target/flash settings; installer needs deliberate updating')
    layout = sorted((int(k, 0), (build / v).resolve()) for k, v in data['flash_files'].items())
    if [offset for offset, path in layout] != EXPECTED:
        raise ValueError('Unexpected partition offsets; refusing to publish an incompatible image')
    end = 0
    for offset, path in layout:
        if build not in path.parents or not path.is_file():
            raise ValueError('Missing/out-of-build artifact: ' + str(path))
        if offset < end:
            raise ValueError('Overlapping flash artifacts')
        end = offset + path.stat().st_size
    if end > 0x400000:
        raise ValueError('Application exceeds the ota_0 slot ending at 0x400000')
    return layout


def checksums(root):
    return ''.join(hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + p.relative_to(root).as_posix() + '\n'
                   for p in sorted(root.rglob('*')) if p.is_file() and p.name != 'SHA256SUMS')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True, help='New output directory; must not exist')
    parser.add_argument('--version', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'v[0-9][A-Za-z0-9._-]*', args.version):
        parser.error('Version must be a safe v-prefixed release tag')
    layout = load_layout(args.build)
    app = layout[-1][1].read_bytes()
    if app != (REPO / 'firmware/prebuilt/p4browser.bin').read_bytes():
        raise ValueError('Build application differs from the reviewed prebuilt image')
    # Provenance: binary inputs come from this clean firmware tree, not an arbitrary build.
    project = json.loads((args.build / 'project_description.json').read_text())
    source = Path(project['project_path'])
    for path in (REPO / 'firmware/main').rglob('*'):
        if path.is_file() and path.suffix in {'.c', '.h', '.bin', '.yml', '.txt'}:
            if path.read_bytes() != (source / 'main' / path.relative_to(REPO / 'firmware/main')).read_bytes():
                raise ValueError('Build source mismatch: ' + str(path))
    if (source / 'partition.csv').read_bytes() != (REPO / 'firmware/partition.csv').read_bytes():
        raise ValueError('Partition source differs from build inputs')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    root = output / ('p4browser-jc8012p4a1-' + args.version)
    root.mkdir()
    flash_files = {}
    for offset, path in layout:
        name = path.name
        shutil.copyfile(path, root / name)
        flash_files[hex(offset)] = name
    merged = root / 'p4browser-factory.bin'
    command = [sys.executable, '-m', 'esptool', '--chip', 'esp32p4', 'merge_bin',
               '--output', str(merged), '--target-offset', '0x0', '--flash_mode', 'dio',
               '--flash_size', '16MB', '--flash_freq', '80m']
    for offset, path in layout:
        command.extend([hex(offset), str(path)])
    subprocess.run(command, check=True)
    raw = merged.read_bytes()
    cursor = 0
    for offset, path in layout:
        if raw[cursor:offset] != b'\xff' * (offset - cursor):
            raise ValueError('Unexpected nonblank gap (possible NVS data) in factory image')
        end = offset + path.stat().st_size
        if raw[offset:end] != path.read_bytes():
            raise ValueError('Merged image mismatch: ' + path.name)
        cursor = end
    if len(raw) != cursor:
        raise ValueError('Unexpected merged image trailer')
    for path in (REPO / 'firmware/installer').iterdir():
        if path.is_file() and path.suffix in {'.py', '.sh', '.cmd', '.txt'}:
            shutil.copyfile(path, root / path.name)
    # Use only explicitly named, sanitized repository sources, never the live renderer tree.
    renderer = root / 'renderer'
    renderer.mkdir()
    for name in ['renderer.js', 'package.json', 'package-lock.json', 'Dockerfile',
                 'compose.yaml', '.dockerignore', '.env.example', 'dashboard-server.js', 'dashboard.html']:
        shutil.copyfile(REPO / 'renderer' / name, renderer / name)
    shutil.copyfile(REPO / 'docs/deploy.md', root / 'START_HERE.md')
    shutil.copyfile(REPO / 'LICENSE', root / 'LICENSE')
    metadata = {'version': args.version, 'target': 'Guition JC8012P4A1 / ESP32-P4',
                'firmware_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip(),
                'factory_flash_offset': '0x0', 'flash_files': flash_files,
                'flash_settings': {'mode': 'dio', 'size': '16MB', 'frequency': '80m'},
                'factory_erases_settings': True, 'c6': 'Factory-compatible ESP-Hosted firmware required; not a blank-C6 programmer'}
    (root / 'flash-layout.json').write_text(json.dumps(metadata, indent=2) + '\n')
    (root / 'SHA256SUMS').write_text(checksums(root))
    subprocess.run([sys.executable, str(root / 'flash.py'), '--check'], check=True)
    archive = output / (root.name + '.zip')
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted(root.rglob('*')):
            if path.is_file():
                z.write(path, path.relative_to(output))
    for name in ['p4browser-factory.bin', 'p4browser.bin']:
        shutil.copyfile(root / name, output / name)
    (output / 'SHA256SUMS').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + p.name + '\n'
            for p in [archive, output / 'p4browser-factory.bin', output / 'p4browser.bin']))
    print('Release package:', archive)
    print((output / 'SHA256SUMS').read_text())


if __name__ == '__main__':
    main()
