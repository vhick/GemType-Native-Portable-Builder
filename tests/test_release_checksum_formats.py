"""Regression tests for the b1r6 post-publication checksum-format failure."""
import hashlib
import unittest
from unittest.mock import patch
from test_production import fixture
from release_state import MARKER, parse_release_checksum, verify_release
from cleanup_artifact import verify_and_delete


class ReleaseChecksumTests(unittest.TestCase):
    def setUp(self):
        self.plan = fixture()
        self.filename = self.plan['filename'].encode('utf-8')
        self.digest = '18a1e30c6fc91bb77a103a4c7639d026863f097bb7b5a235e1e4b3d38dd0a9b7'

    def record(self, sums):
        return {'tag_name': self.plan['tag'], 'body': MARKER,
                'draft': False, 'prerelease': False, 'assets': [
                    {'name': self.plan['filename'], 'digest': 'sha256:' + self.digest,
                     'size': 160002185, 'state': 'uploaded'},
                    {'name': 'SHA256SUMS.txt', 'digest': 'sha256:' + hashlib.sha256(sums).hexdigest(),
                     'size': len(sums), 'state': 'uploaded'}]}

    def test_standard_formats(self):
        for prefix in (b'', b'\xef\xbb\xbf'):
            for digest in (self.digest.encode(), self.digest.upper().encode()):
                for separator in (b' ', b'  ', b'\t', b' *', b'  *'):
                    for ending in (b'\n', b'\r\n', b''):
                        sums = prefix + digest + separator + self.filename + ending
                        with self.subTest(sums=sums):
                            self.assertEqual(verify_release(self.record(sums), self.plan, sums), self.digest)

    def test_strict_exact_entry(self):
        base = self.digest.encode() + b' ' + self.filename
        invalid = [base + b'\n' + base + b'\n', base + b'\n\n', base + b'.other\n',
                   self.digest.encode() + b' ../' + self.filename + b'\n',
                   self.digest.encode() + b'\n' + self.filename, b'g'*64 + b' ' + self.filename,
                   base + b'\x00', base + b' ' * 4096, base.replace(b' ', b'', 1)]
        for sums in invalid:
            with self.subTest(sums=sums[:100]), self.assertRaisesRegex(ValueError, 'RELEASE_CHECKSUM_FORMAT'):
                parse_release_checksum(sums, self.plan['filename'])

    def test_original_bytes_and_package_digest_required(self):
        lf = self.digest.encode() + b' ' + self.filename + b'\n'
        crlf = lf.replace(b'\n', b'\r\n')
        with self.assertRaisesRegex(ValueError, 'SIZE_MISMATCH'):
            verify_release(self.record(lf), self.plan, crlf)
        r = self.record(crlf)
        r['assets'][1]['digest'] = 'sha256:' + hashlib.sha256(lf).hexdigest()
        with self.assertRaisesRegex(ValueError, 'DIGEST_MISMATCH'):
            verify_release(r, self.plan, crlf)
        r = self.record(crlf)
        r['assets'][0]['digest'] = 'sha256:' + '0'*64
        with self.assertRaisesRegex(ValueError, 'DIGEST_MISMATCH'):
            verify_release(r, self.plan, crlf)

    def test_cleanup_only_after_full_verification(self):
        sums = self.digest.encode() + b'  ' + self.filename + b'\r\n'
        endpoint = 'repos/owner/repo/actions/artifacts/123'
        with patch('cleanup_artifact.find_release', side_effect=lambda repo, plan: verify_release(self.record(sums), plan, sums)), patch('cleanup_artifact.run') as run:
            verify_and_delete('owner/repo', endpoint, self.plan, self.digest)
            run.assert_called_once_with(['gh', 'api', '--method', 'DELETE', endpoint], timeout=60)
        with patch('cleanup_artifact.find_release', side_effect=lambda repo, plan: verify_release(self.record(sums), plan, sums)), patch('cleanup_artifact.run') as run, patch('cleanup_artifact.time.sleep'):
            with self.assertRaisesRegex(ValueError, 'PUBLISHED_RELEASE_DIGEST_MISMATCH'):
                verify_and_delete('owner/repo', endpoint, self.plan, '0'*64)
            run.assert_not_called()
