#!/usr/bin/env python3
"""Host tests: package integrity and flash commands; never accesses serial hardware."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import hashlib

ROOT = Path(__file__).resolve().parents[2]
INSTALLER = ROOT / 'firmware' / 'installer' / 'flash.py'


class ReleaseInstallerTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(INSTALLER.is_file(), 'Missing standalone first-install tool')
        spec = importlib.util.spec_from_file_location('release_flash', INSTALLER)
        self.flash = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.flash)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'p4browser-factory.bin').write_bytes(b'test fixture, not firmware')
        self.sums = self.root / 'SHA256SUMS'
        self.sums.write_text(hashlib.sha256((self.root / 'p4browser-factory.bin').read_bytes()).hexdigest()
                             + '  p4browser-factory.bin\n')

    def test_valid_package(self):
        self.flash.verify_package(self.root)

    def test_corruption_rejected(self):
        (self.root / 'p4browser-factory.bin').write_bytes(b'corrupt')
        with self.assertRaises(ValueError):
            self.flash.verify_package(self.root)

    def test_missing_factory_checksum_rejected(self):
        self.sums.write_text('')
        with self.assertRaises(ValueError):
            self.flash.verify_package(self.root)

    def test_path_escape_rejected(self):
        self.sums.write_text('0' * 64 + '  ../outside.bin\n')
        with self.assertRaises(ValueError):
            self.flash.verify_package(self.root)

    def test_factory_command_uses_correct_chip_and_base(self):
        cmd = self.flash.flash_command(self.root, '/dev/test device')
        self.assertEqual(cmd[0:3], [sys.executable, '-m', 'esptool'])
        self.assertEqual(cmd[cmd.index('--chip') + 1], 'esp32p4')
        self.assertEqual(cmd[cmd.index('--port') + 1], '/dev/test device')
        self.assertIn('--erase-all', cmd)
        self.assertNotIn('--force', cmd)
        self.assertEqual(cmd[-2:], ['0x0', str(self.root / 'p4browser-factory.bin')])
        self.assertEqual(cmd[cmd.index('--baud') + 1], '460800')

    def test_dry_run_does_not_access_serial(self):
        import shutil
        shutil.copy(INSTALLER, self.root / 'flash.py')
        result = subprocess.run([sys.executable, str(self.root / 'flash.py'), '--dry-run',
                                 '--port', 'UNCONNECTED_TEST_PORT'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--erase-all', result.stdout)
        self.assertIn('UNCONNECTED_TEST_PORT', result.stdout)

    def test_build_layout_is_derived_and_rejects_wrong_offsets(self):
        builder = ROOT / 'firmware' / 'tools' / 'make_release.py'
        self.assertTrue(builder.is_file(), 'Missing reproducible release builder')
        spec = importlib.util.spec_from_file_location('release_builder', builder)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        build = self.root / 'build'
        build.mkdir()
        entries = {'0x2000': 'bootloader.bin', '0x8000': 'partition-table.bin',
                   '0xd000': 'ota_data_initial.bin', '0x10000': 'p4browser.bin'}
        for name in entries.values():
            (build / name).write_bytes(b'fixture')
        data = {'flash_files': entries,
                'flash_settings': {'flash_mode': 'dio', 'flash_size': '16MB', 'flash_freq': '80m'},
                'extra_esptool_args': {'chip': 'esp32p4'}}
        (build / 'flasher_args.json').write_text(json.dumps(data))
        self.assertEqual([offset for offset, path in mod.load_layout(build)], [0x2000, 0x8000, 0xd000, 0x10000])
        data['flash_files']['0x0'] = data['flash_files'].pop('0x2000')
        (build / 'flasher_args.json').write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            mod.load_layout(build)

    def test_build_layout_rejects_paths_outside_build(self):
        builder = ROOT / 'firmware' / 'tools' / 'make_release.py'
        self.assertTrue(builder.is_file(), 'Missing reproducible release builder')
        spec = importlib.util.spec_from_file_location('release_builder_escape', builder)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        data = {'flash_files': {'0x2000': '../outside.bin', '0x8000': 'a',
                                '0xd000': 'b', '0x10000': 'c'},
                'flash_settings': {'flash_mode': 'dio', 'flash_size': '16MB', 'flash_freq': '80m'},
                'extra_esptool_args': {'chip': 'esp32p4'}}
        (self.root / 'flasher_args.json').write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            mod.load_layout(self.root)

    def test_noninteractive_flash_requires_yes(self):
        import shutil
        shutil.copy(INSTALLER, self.root / 'flash.py')
        result = subprocess.run([sys.executable, str(self.root / 'flash.py'), '--port', 'NO_DEVICE'],
                                input='', capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('cancel', (result.stdout + result.stderr).lower())


if __name__ == '__main__':
    unittest.main()
