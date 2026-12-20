#!/usr/bin/env python3
"""Verify a release, then install JC8012P4A1 factory firmware using esptool 4.12."""
import argparse
import hashlib
from pathlib import Path
import re
import shlex
import subprocess
import sys


def verify_package(root):
    root = Path(root).resolve()
    listed = set()
    for line in (root / 'SHA256SUMS').read_text(encoding='utf-8').splitlines():
        match = re.fullmatch(r'([0-9a-f]{64})  (.+)', line)
        if not match:
            raise ValueError('Malformed SHA256SUMS')
        digest, name = match.groups()
        path = (root / name).resolve()
        if root not in path.parents or name in listed:
            raise ValueError('Unsafe or duplicate checksum path: ' + name)
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Missing or damaged release file: ' + name)
        listed.add(name)
    if 'p4browser-factory.bin' not in listed:
        raise ValueError('Factory image is missing from SHA256SUMS')


def flash_command(root, port):
    return [sys.executable, '-m', 'esptool', '--chip', 'esp32p4', '--port', port,
            '--baud', '460800', '--before', 'default_reset', '--after', 'hard_reset',
            'write_flash', '--erase-all', '--flash_mode', 'dio', '--flash_size', '16MB',
            '--flash_freq', '80m', '0x0', str(Path(root) / 'p4browser-factory.bin')]


def usb_ports():
    try:
        from serial.tools.list_ports import comports
    except ImportError as exc:
        raise ValueError('Run install.sh / install.cmd, or install requirements.txt first') from exc
    return sorted(p.device for p in comports() if p.vid is not None)


def main():
    parser = argparse.ArgumentParser(description='JC8012P4A1 first install / factory reset (ERASES P4 settings)')
    parser.add_argument('--port', help='Serial port, e.g. /dev/cu.usbserial-110 or COM3')
    parser.add_argument('--check', action='store_true', help='Verify every bundled checksum without accessing serial')
    parser.add_argument('--dry-run', action='store_true', help='Verify package and show command without accessing serial (requires --port)')
    parser.add_argument('--list-ports', action='store_true', help='List USB serial ports without flashing')
    parser.add_argument('--yes', action='store_true', help='Explicitly approve erasing ALL P4 flash without prompting')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    try:
        verify_package(root)
        print('Release checksums verified.')
        if args.check:
            return 0
        if args.list_ports:
            print('\n'.join(usb_ports()) or 'No USB serial ports detected.')
            return 0
        if args.dry_run and not args.port:
            raise ValueError('--dry-run requires --port; no serial discovery is performed')
        port = args.port
        if not port:
            ports = usb_ports()
            if len(ports) != 1:
                raise ValueError('Specify --port; detected USB ports: ' + ', '.join(ports))
            port = ports[0]
        cmd = flash_command(root, port)
        if args.dry_run:
            print(subprocess.list2cmdline(cmd) if sys.platform == 'win32' else shlex.join(cmd))
            return 0
        print('WARNING: JC8012P4A1 only. ALL ESP32-P4 flash, including saved settings, will be erased.')
        print('Selected port:', port)
        if not args.yes:
            try:
                consent = input('Type FLASH to continue: ')
            except EOFError:
                consent = ''
            if consent != 'FLASH':
                raise ValueError('Installation cancelled; nothing was flashed')
        import esptool
        if esptool.__version__ != '4.12.0':
            raise ValueError('Use the supplied installer: esptool==4.12.0 is required')
        subprocess.run(cmd, check=True)
        print('Flash completed and verified by esptool. Wait for the boot console, then tap Configuration.')
        return 0
    except (ValueError, OSError, ImportError, subprocess.CalledProcessError) as exc:
        print('ERROR:', exc, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
