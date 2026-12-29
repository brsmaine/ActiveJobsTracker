import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import zlib


MODULE_PATH = Path(__file__).resolve().parents[1] / 'scripts' / 'check_release.py'
spec = importlib.util.spec_from_file_location('check_release', MODULE_PATH)
checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)


def png_chunk(kind, data):
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))


def sample_png():
    header = struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0)
    return (b'\x89PNG\r\n\x1a\n' + png_chunk(b'IHDR', header)
            + png_chunk(b'IDAT', zlib.compress(b'\x00\x00\x00\x00')) + png_chunk(b'IEND', b''))


class ReleaseChecksTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'docs' / 'images').mkdir(parents=True)
        (self.root / 'VERSION').write_text('2.5\n', encoding='utf-8')
        (self.root / 'README.md').write_text(
            'Version **2.5**\n[Guide](docs/GUIDE.md)\n![Image](docs/images/example.png)\n', encoding='utf-8')
        (self.root / 'docs' / 'CHANGELOG.md').write_text('## Version 2.5 - Test\n', encoding='utf-8')
        (self.root / 'docs' / 'GUIDE.md').write_text('[Readme](../README.md)\n', encoding='utf-8')
        (self.root / 'docs' / 'images' / 'example.png').write_bytes(sample_png())
        self.payload_patch = patch.object(checks, 'PAYLOAD', {'README.md': 'README.md', 'VERSION': 'VERSION'})
        self.payload_patch.start()
        self.addCleanup(self.payload_patch.stop)
        self.git_patch = patch.object(checks.subprocess, 'check_output', return_value='abc123\n')
        self.git_patch.start()
        self.addCleanup(self.git_patch.stop)

    def write_archive(self, *, bad_hash=False, omit=None, extra=None, dirty=False):
        payload = checks.expected_payload(self.root)
        hashes = {name: hashlib.sha256((self.root / source).read_bytes()).hexdigest().upper()
                  for name, source in payload.items()}
        if bad_hash:
            hashes['README.md'] = '0' * 64
        manifest = {'version': '2.5', 'commit': 'abc123', 'workingTreeDirty': dirty, 'files': hashes}
        suffix = '-dirty' if dirty else ''
        path = self.root / f'ActiveJobsTracker-2.5{suffix}.zip'
        with zipfile.ZipFile(path, 'w') as archive:
            for name, source in payload.items():
                if name != omit:
                    archive.writestr(name, (self.root / source).read_bytes())
            if extra:
                archive.writestr(extra, 'unexpected')
            archive.writestr(checks.MANIFEST, json.dumps(manifest))
        return path

    def test_valid_documentation_and_clean_archive(self):
        self.assertEqual(checks.check_documentation(self.root), '2.5')
        checks.check_archive(self.root, self.write_archive(), require_clean=True)

    def test_missing_link_and_version_mismatch_fail(self):
        (self.root / 'docs' / 'GUIDE.md').unlink()
        with self.assertRaisesRegex(ValueError, 'Broken local link'):
            checks.check_documentation(self.root)
        (self.root / 'docs' / 'GUIDE.md').write_text('', encoding='utf-8')
        (self.root / 'VERSION').write_text('2.6', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'README version'):
            checks.check_documentation(self.root)

    def test_corrupt_png_fails(self):
        image = self.root / 'docs' / 'images' / 'example.png'
        data = bytearray(image.read_bytes())
        data[20] ^= 1
        image.write_bytes(data)
        with self.assertRaisesRegex(ValueError, 'PNG checksum'):
            checks.check_documentation(self.root)

    def test_missing_extra_and_bad_hash_fail(self):
        for options, message in [({'omit': 'docs/GUIDE.md'}, 'contents'),
                                 ({'extra': 'secret.key'}, 'contents'),
                                 ({'bad_hash': True}, 'hash mismatch')]:
            with self.subTest(options=options), self.assertRaisesRegex(ValueError, message):
                checks.check_archive(self.root, self.write_archive(**options))

    def test_dirty_archive_allowed_locally_but_not_for_clean_release(self):
        path = self.write_archive(dirty=True)
        checks.check_archive(self.root, path)
        with self.assertRaisesRegex(ValueError, 'marked dirty'):
            checks.check_archive(self.root, path, require_clean=True)


if __name__ == '__main__':
    unittest.main()
