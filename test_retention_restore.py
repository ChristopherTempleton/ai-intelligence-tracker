"""Recovery tests with synthetic headlines and private article canaries."""
from contextlib import closing, redirect_stderr, redirect_stdout
from io import StringIO
import sqlite3
import unittest
from unittest.mock import patch
import zipfile

from article_cache import ArticleCache
import test_storage
import tracker_storage as store


class RetentionRestoreTests(unittest.TestCase):
    def setUp(self):
        test_storage.BackupTests.setUp(self)
        self.private = self.root / 'private'
        self.keys = [
            ('0123456789abcdef', 'Synthetic advisory', 'https://example.org/advisory', 'test-v1'),
            ('fedcba9876543210', 'Synthetic report', 'https://example.org/report', 'test-v1'),
        ]
        self.marker = 'SYNTHETIC_ARTICLE_CANARY_83019'
        with closing(sqlite3.connect(self.source)) as db:
            db.execute('ALTER TABLE feed_items ADD COLUMN title TEXT')
            db.execute('ALTER TABLE feed_items ADD COLUMN url TEXT')
            for table in store.TABLES:
                db.execute('DELETE FROM ' + table)
                db.executemany('INSERT INTO ' + table + '(item) VALUES (?)',
                               [(key[0],) for key in self.keys])
                self.summary['counts'][table] = len(self.keys)
            db.executemany('UPDATE feed_items SET title=?, url=? WHERE item=?',
                           [(title, url, item) for item, title, url, _ in self.keys])
            db.commit()
        self.clock = self.enterContext(patch('article_cache.time.time', return_value=1800000000))

    def test_pre_expiry_backup_restored_after_expiry(self):
        original = store.digest(self.source)
        stream = StringIO()
        with redirect_stdout(stream), redirect_stderr(stream):
            cache = ArticleCache(self.private)
            for key in self.keys:
                text = self.marker + key[0]
                cache.put(*key, text)
                record = cache.get(*key)
                self.assertEqual(record.body, text)
                self.assertEqual(record.expires, self.clock.return_value + 3600)
            archive = store.backup(self.source, self.summary, self.dest)
            self.clock.return_value += 3601
            restored = store.restore(archive, self.recovered)
            reopened = ArticleCache(self.private)
            for key in self.keys:
                self.assertIsNone(reopened.get(*key))
            self.assertEqual(reopened.stats()['active'], 0)

        self.assertEqual(store.digest(self.source), original)
        self.assertNotIn(self.marker, stream.getvalue())
        with zipfile.ZipFile(archive) as backup:
            for member in backup.namelist():
                self.assertNotIn(self.marker.encode(), backup.read(member))
        for folder in (self.recovered, self.private):
            for path in folder.rglob('*'):
                if path.is_file():
                    self.assertNotIn(self.marker.encode(), path.read_bytes(), path.name)
        with closing(sqlite3.connect(restored.as_uri() + '?mode=ro', uri=True)) as db:
            self.assertCountEqual(db.execute('SELECT item, title, url FROM feed_items'),
                                  [key[:3] for key in self.keys])
            self.assertCountEqual(db.execute('SELECT item FROM event_evidence'),
                                  [(key[0],) for key in self.keys])

    def test_failed_cleanup_blocks_read_of_still_valid_record(self):
        cache = ArticleCache(self.private)
        expired, valid = self.keys
        cache.put(*expired, self.marker)
        self.clock.return_value += 60
        cache.put(*valid, 'Still valid')
        self.clock.return_value += 3540
        with patch('article_cache.os.replace', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                cache.get(*valid)
        self.assertIsNone(cache.get(*expired))
        self.assertEqual(cache.get(*valid).body, 'Still valid')
