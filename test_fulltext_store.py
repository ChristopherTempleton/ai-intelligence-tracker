import hashlib
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import sqlite3
import tempfile
import unittest

import fulltext_store as store
from test_analysis_contract import ARTICLE, RESULT, FakeEngine


class StoreTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/'seed.sqlite3'
        self.key = ('blog','example','2026-12-01T00:00:00+00:00')
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript("""PRAGMA user_version=1;
              CREATE TABLE feed_items(feed_key TEXT, guid TEXT, published_at TEXT,
                title TEXT, url TEXT, PRIMARY KEY(feed_key,guid,published_at)) STRICT;""")
            db.execute('INSERT INTO feed_items VALUES (?,?,?,?,?)',
                       (*self.key,ARTICLE.title,'https://example.org/story'))
            db.commit()
        self.before = hashlib.sha256(self.path.read_bytes()).digest()

    def tearDown(self):
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).digest(),self.before)

    def test_compare_and_replay(self):
        with store.sandbox(self.path) as db:
            ident=store.capture(db,self.key,ARTICLE.text,'fixture')
            self.assertEqual(ident,store.capture(db,self.key,ARTICLE.text,'fixture'))
            self.assertNotEqual(ident,store.capture(db,self.key,ARTICLE.text+' More.','fixture'))
            for version in ('1','2'):
                store.analyze(db,ident,FakeEngine(result=replace(RESULT,version=version)))
            self.assertEqual(db.execute('SELECT count(*) FROM fulltext_analysis').fetchone()[0],2)
            self.assertEqual(db.execute('SELECT count(*) FROM fulltext_attempts').fetchone()[0],3)
            row=db.execute("""SELECT substr(body,start_offset+1,end_offset-start_offset),entity
                FROM fulltext_analysis JOIN fulltext_content USING(content_id)
                JOIN fulltext_entities USING(analysis_id) JOIN fulltext_evidence USING(analysis_id)""").fetchone()
            self.assertEqual(tuple(row),('Café','Café'))
            self.assertFalse(db.execute('PRAGMA foreign_key_check').fetchall())
        with self.assertRaises(sqlite3.ProgrammingError):
            db.execute('SELECT 1')

    def test_refuse_network_cost_and_partial_rows(self):
        with store.sandbox(self.path) as db:
            ident=store.capture(db,self.key,ARTICLE.text,'fixture')
            engine=FakeEngine(network=True)
            self.assertRaises(PermissionError,store.analyze,db,ident,engine)
            self.assertFalse(engine.calls)
            repeated=FakeEngine(result=replace(RESULT,evidence=RESULT.evidence*2))
            self.assertRaises(ValueError,store.analyze,db,ident,repeated)
            paid=FakeEngine(result=replace(RESULT,cost_microusd=1))
            self.assertRaises(ValueError,store.analyze,db,ident,paid)
            db.execute("""CREATE TRIGGER simulate_failure BEFORE INSERT ON fulltext_entities
                BEGIN SELECT RAISE(ABORT,'failure'); END""")
            self.assertRaises(sqlite3.IntegrityError,store.analyze,db,ident,FakeEngine())
            for name in ('analysis','entities','evidence'):
                self.assertFalse(db.execute('SELECT * FROM fulltext_'+name).fetchall())

    def test_absent_or_restricted(self):
        with store.sandbox(self.path) as db:
            store.skipped(db,self.key,'paywall',403)
            store.skipped(db,self.key,'timeout')
            self.assertRaises(ValueError,store.skipped,db,self.key,'raw diagnostic')
            self.assertRaises(ValueError,store.capture,db,self.key,'x'*(store.MAX_BYTES+1),'fixture')
            self.assertFalse(db.execute('SELECT * FROM fulltext_content').fetchall())
            self.assertEqual(db.execute('SELECT COUNT(*) FROM feed_items').fetchone()[0],1)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('PRAGMA foreign_keys=ON')
            self.assertRaises(ValueError,store.capture,db,self.key,ARTICLE.text,'fixture')

    def test_deadline_clears_analysis_and_preserves_attempt(self):
        from unittest.mock import patch
        from datetime import datetime, timezone
        with store.sandbox(self.path) as db:
            limit = int(datetime.now(timezone.utc).timestamp()) + 60
            deadline = datetime.fromtimestamp(limit,timezone.utc).isoformat()
            ident = store.capture(db,self.key,ARTICLE.text,'fixture',deadline=limit)
            store.analyze(db,ident,FakeEngine())
            with patch.object(store,'now',return_value=deadline):
                with self.assertRaises(ValueError):
                    store.analyze(db,ident,FakeEngine())
                fresh = store.capture(db,self.key,ARTICLE.text,'fixture')
                self.assertNotEqual(ident,fresh)
            for name in ('analysis','entities','evidence'):
                self.assertFalse(db.execute('SELECT * FROM fulltext_'+name).fetchall())
            self.assertIsNone(db.execute('SELECT body FROM fulltext_content WHERE content_id=?',
                                         (ident,)).fetchone()[0])
            self.assertEqual(db.execute('SELECT count(*) FROM fulltext_attempts').fetchone()[0],2)
