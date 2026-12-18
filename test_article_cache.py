import json
from contextlib import closing, redirect_stdout
from io import StringIO
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import article_cache as storage
import article_extract as reader
import fulltext_store as store
import test_article_extract as fixtures
import test_storage
import tracker_storage


class CacheTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.cache = storage.ArticleCache(root/'private')
        self.clock = self.enterContext(patch('article_cache.time.time',return_value=1800000000))
        self.key = ('a'*16,'Court report','https://example.org/case','v1')
        self.path = self.cache.root/storage.FILE

    def test_expiry_does_not_slide(self):
        c = self.cache
        c.put(*self.key,'initial marker')
        self.clock.return_value += 3599
        c.put(*self.key,'initial marker')
        self.assertEqual(c.get(*self.key).body,'initial marker')
        self.clock.return_value += 1
        self.assertIsNone(c.get(*self.key))
        self.assertNotIn(b'initial marker',self.path.read_bytes())
        c.put(*self.key,'corrected text')
        new, old = c.history(self.key[0])
        self.assertNotEqual(new['checksum'],old['checksum'])
        self.assertEqual(old['state'],'expired')
        self.assertNotIn('corrected text',str(new))
        self.clock.return_value += storage.HISTORY
        self.assertEqual(c.stats()['receipts'],0)

    def test_capacity_and_permissions(self):
        c = self.cache
        with patch.object(storage,'MAX_TEXT',8), patch.object(storage,'MAX_ROWS',2):
            c.put(*self.key,'ééé')
            c.put('b'*16,*self.key[1:],'1234')
            self.assertEqual(c.stats()['text_bytes'],4)
            self.assertEqual(c.history(self.key[0])[0]['state'],'capacity')
            c.put('c'*16,*self.key[1:],'56')
            self.assertFalse(c.history(self.key[0]))
        self.assertEqual(self.path.stat().st_mode & 0o777,0o600)
        self.assertEqual(c.root.stat().st_mode & 0o777,0o700)
        self.assertLessEqual(c.stats()['file_bytes'],storage.MAX_FILE)
        with self.assertRaises(ValueError):
            c.put(*self.key,'x'*(store.MAX_BYTES+1))
        c.root.chmod(0o755)
        with self.assertRaises(ValueError):
            c.stats()

    def test_revised_and_purged(self):
        c = self.cache
        c.put(*self.key,'old article')
        self.assertIsNone(c.get(*self.key[:-1],'other'))
        c.put(*self.key,'new article')
        self.assertNotIn(b'old article',self.path.read_bytes())
        self.assertEqual(c.history(self.key[0])[1]['state'],'superseded')
        c.purge()
        self.assertNotIn(b'new article',self.path.read_bytes())
        self.assertEqual(c.stats()['active'],0)

    def test_restored_timestamp_invalid(self):
        self.cache.put(*self.key,'unchanged body')
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('PRAGMA ignore_check_constraints=ON')
            db.execute('UPDATE revisions SET captured=captured-7200')
            db.commit()
        with self.assertRaises(ValueError):
            self.cache.get(*self.key)

    def test_interruption_and_corruption(self):
        c = self.cache
        c.put(*self.key,'first')
        temp = c.root/storage.STAGE
        temp.write_bytes(b'uncommitted')
        temp.chmod(0o600)
        self.assertEqual(c.get(*self.key).body,'first')
        self.assertFalse(temp.exists())
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE revisions SET body='other'")
            db.commit()
        with self.assertRaises(ValueError):
            c.get(*self.key)

    def test_no_repository_or_backup_path(self):
        for path in (Path(__file__).parent/'cache',self.cache.root/'backups'):
            with self.assertRaises(ValueError):
                storage.ArticleCache(path)


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        fixtures.ExtractTests.setUp(self)
        self.cache = storage.ArticleCache(self.path.parent/'private')

    def test_reuse_permission_and_failed_refresh(self):
        def run(**kwargs):
            return reader.pilot(self.db,[fixtures.GOOD],cache=self.cache,**kwargs)[0]
        with self.assertRaises(ValueError):
            run()
        self.assertFalse(self.cache.root.exists())
        first = run(permitted=True)
        hit = run(permitted=True)
        self.assertEqual(first.checksum, hit.checksum)
        self.assertTrue(hit.cached)
        self.fetch.assert_called_once()
        self.fetch.side_effect = reader.FetchError('permission',403)
        self.assertEqual(run(permitted=True,refresh=True).outcome,'permission')
        self.assertEqual(self.cache.stats()['active'],0)

    def test_cli_no_body(self):
        out = StringIO()
        args = ['pilot',str(self.path),fixtures.GOOD,'--fetch-permitted','--cache-dir',str(self.cache.root)]
        with redirect_stdout(out), patch('sys.argv',args):
            self.assertEqual(reader.main(),0)
            self.assertEqual(reader.main(),0)
        self.assertNotIn('immediate production',out.getvalue())
        self.assertTrue(json.loads(out.getvalue().splitlines()[1])['cached'])

    def test_contaminated_snapshot_refused(self):
        test_storage.BackupTests.setUp(self)
        with closing(sqlite3.connect(self.source)) as db:
            db.execute('CREATE TABLE fulltext_content(body TEXT)')
        with self.assertRaisesRegex(ValueError,'excluded'):
            tracker_storage.backup(self.source,self.summary,self.dest)
        self.assertFalse(list(self.dest.glob('*.zip')))

    def test_direct_call_needs_permission_even_on_hit(self):
        reader.cached_extract(self.db,fixtures.GOOD,self.cache,permitted=True)
        with self.assertRaises(ValueError):
            reader.cached_extract(self.db,fixtures.GOOD,self.cache)
        self.fetch.assert_called_once()

    def test_unverified_only_in_memory(self):
        with patch('article_quality.assess',return_value=['Possible excerpt']):
            result = reader.cached_extract(self.db,fixtures.GOOD,self.cache,permitted=True)
        self.assertEqual(result.outcome,'ok')
        self.assertIsNone(result.captured)
        self.assertEqual(self.cache.stats()['receipts'],0)
