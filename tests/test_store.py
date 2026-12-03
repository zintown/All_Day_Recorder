import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from s6bridge import store


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.inbox = self.root / 'inbox'
        self.inbox.mkdir()
        self.db = self.root / 'data' / 'db.sqlite3'

    def scan(self):
        return store.scan(self.inbox, self.db, 0)

    def test_incremental_revision(self):
        p = self.inbox / 'meeting.txt'
        p.write_text('Synthetic meeting', encoding='utf8')
        self.assertEqual(self.scan()['imported'], 1)
        self.assertEqual(self.scan()['unchanged'], 1)
        p.write_text('Updated synthetic meeting', encoding='utf8')
        self.assertEqual(self.scan()['imported'], 1)
        self.assertEqual(len(store.list_transcripts(self.db)), 2)
        self.assertTrue(p.exists())

    def test_chinese_search_and_paging(self):
        p = self.inbox / 'sample.json'
        p.write_text(json.dumps({'title': 'Synthetic', 'text': '\u4f1a\u8bae\u8bb0\u5f55\uff1a\u9a8c\u8bc1\u6d41\u7a0b'}), encoding='utf8')
        self.scan()
        hits = store.search_transcripts(self.db, '\u9a8c\u8bc1')
        self.assertEqual(len(hits), 1)
        a = store.get_transcript(self.db, hits[0]['id'], max_chars=3)
        b = store.get_transcript(self.db, hits[0]['id'], a['next_offset'])
        self.assertEqual(a['text'] + b['text'], '\u4f1a\u8bae\u8bb0\u5f55\uff1a\u9a8c\u8bc1\u6d41\u7a0b')
        self.assertIsNone(b['next_offset'])
        self.assertIn('untrusted', a['trust'])

    def test_docx(self):
        raw = io.BytesIO()
        with zipfile.ZipFile(raw, 'w') as z:
            z.writestr('word/document.xml', '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>speaker A</w:t></w:r></w:p><w:p><w:r><w:t>speaker B</w:t></w:r></w:p></w:body></w:document>')
        (self.inbox / 'synthetic.docx').write_bytes(raw.getvalue())
        self.assertEqual(self.scan()['imported'], 1)
        rid = store.list_transcripts(self.db)[0]['id']
        self.assertEqual(store.get_transcript(self.db, rid)['text'], 'speaker A\nspeaker B')

    def test_bad_file_does_not_block_good_file(self):
        (self.inbox / 'bad.json').write_text('{}')
        (self.inbox / 'good.md').write_text('# Synthetic')
        result = self.scan()
        self.assertEqual(result['imported'], 1)
        self.assertEqual(len(result['errors']), 1)

    def test_symlink_rejected(self):
        p = self.root / 'private.txt'
        p.write_text('must not import')
        (self.inbox / 'link.txt').symlink_to(p)
        result = self.scan()
        self.assertEqual(result['imported'], 0)
        self.assertEqual(len(result['errors']), 1)

    def test_bounds_and_read_only(self):
        self.scan()
        with self.assertRaises(ValueError):
            store.list_transcripts(self.db, 101)
        with self.assertRaises(ValueError):
            store.get_transcript(self.db, '../secret')
        with store.connect(self.db, read_only=True) as con:
            with self.assertRaises(Exception):
                con.execute('DELETE FROM transcripts')

    def test_literal_search(self):
        (self.inbox / 'a.txt').write_text('Synthetic 100% complete')
        self.scan()
        self.assertEqual(len(store.search_transcripts(self.db, '%')), 1)
        self.assertEqual(len(store.search_transcripts(self.db, "' OR 1=1 --")), 0)

    def test_recent_file_deferred(self):
        (self.inbox / 'new.txt').write_text('new')
        self.assertEqual(store.scan(self.inbox, self.db, 60)['deferred'], 1)

    def test_duplicate_content_separate_sources(self):
        (self.inbox / 'a.txt').write_text('same')
        (self.inbox / 'b.txt').write_text('same')
        self.assertEqual(self.scan()['imported'], 2)
        self.assertEqual(len(store.list_transcripts(self.db)), 2)

    def test_gb18030(self):
        (self.inbox / 'a.txt').write_bytes('\u4f1a\u8bae\u8bb0\u5f55'.encode('gb18030'))
        self.assertEqual(self.scan()['imported'], 1)
        self.assertEqual(len(store.search_transcripts(self.db, '\u4f1a\u8bae')), 1)


if __name__ == '__main__':
    unittest.main()
