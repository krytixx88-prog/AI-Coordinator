import hashlib
import unittest
from unittest.mock import patch
from project_audit import Source
from audit_segments import segment_source

class SegmentTests(unittest.TestCase):
    def source(self, data, exclusion=''):
        return Source('doc.md', 'a'*40, len(data), 'documentation', exclusion)

    def patch_git(self, raw):
        def fake(root, *args):
            if args[:2] == ('cat-file', '-s'):
                return str(len(raw)).encode()
            return raw
        return patch('audit_segments._git', side_effect=fake)

    def test_lossless(self):
        for data in ('é漢🙂\n'*100, '🙂'*100, 'a'*101, ''):
            raw = data.encode('utf-8')
            for budget in (4, 7, 24, 100):
                with self.patch_git(raw) as git:
                    segments = segment_source('.', self.source(raw), max_bytes=budget)
                    git.assert_any_call('.', 'cat-file', '-s', 'a'*40)
                    git.assert_any_call('.', 'cat-file', 'blob', 'a'*40)
                self.assertEqual(''.join(s.text for s in segments), data)
                offset = 0
                for s in segments:
                    chunk = s.text.encode('utf-8')
                    self.assertEqual(s.start, offset)
                    self.assertEqual(s.end, offset + len(chunk))
                    self.assertLessEqual(len(chunk), budget)
                    self.assertEqual(s.digest, hashlib.sha256(chunk).hexdigest())
                    self.assertEqual(s.oid, 'a'*40)
                    offset = s.end
                self.assertEqual(offset, len(raw))

    def test_invalid_sources(self):
        for raw in (b'\xff', b'a\x00b'):
            with self.patch_git(raw):
                with self.assertRaises(ValueError):
                    segment_source('.', self.source(raw))
        with self.patch_git(b'wrong'):
            with self.assertRaises(ValueError):
                segment_source('.', self.source(b'a'))

    def test_real_size_is_checked_before_reading_the_blob(self):
        appels = []

        def fake(root, *args):
            appels.append(args)
            return b'9000000'

        with patch('audit_segments._git', side_effect=fake):
            with self.assertRaisesRegex(ValueError, 'read budget'):
                segment_source('.', self.source(b'a'))
        self.assertEqual(appels, [('cat-file', '-s', 'a'*40)])

    def test_size_mismatch_is_checked_before_reading_the_blob(self):
        appels = []

        def fake(root, *args):
            appels.append(args)
            return b'12'

        with patch('audit_segments._git', side_effect=fake):
            with self.assertRaisesRegex(ValueError, 'mismatch'):
                segment_source('.', self.source(b'a'))
        self.assertEqual(appels, [('cat-file', '-s', 'a'*40)])

    def test_reject_before_read(self):
        with patch('audit_segments._git') as git:
            for budget in (True, 3, 30001, 4.5):
                with self.assertRaises(ValueError):
                    segment_source('.', self.source(b'a'), max_bytes=budget)
            for source in (self.source(b'a', 'excluded'),
                           Source('a', 'HEAD', 1, 'code'),
                           Source('a', 'a'*40, 8000001, 'code')):
                with self.assertRaises(ValueError):
                    segment_source('.', source)
            git.assert_not_called()
