import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pipeline


class PipelineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.runs = self.root / 'runs'
        self.seed = self.root / 'seed.sqlite3'
        with sqlite3.connect(self.seed) as db:
            db.execute('CREATE TABLE sample(x)')
        db.close()

    def run_snapshot(self):
        return pipeline.run(self.runs,self.seed,self.root,[])

    @patch('pipeline.tracker_storage.backup',return_value='test.zip')
    def test_resume_and_failure(self,backup):
        sources = []
        def simulate(db,source,model,work,keys,summary):
            sources.append(source)
            db.execute('CREATE TABLE test(x)')
            db.commit()
            summary['counts'] = {'test':0}
        with patch.object(pipeline,'execute',side_effect=simulate):
            first = self.run_snapshot()
            second = self.run_snapshot()
        self.assertEqual(sources,[self.seed,first/'tracker.sqlite3'])
        before = (self.runs/'latest.json').read_bytes()
        with patch.object(pipeline,'execute',side_effect=RuntimeError('test failure')):
            with self.assertRaisesRegex(RuntimeError,'test failure'):
                self.run_snapshot()
        self.assertEqual((self.runs/'latest.json').read_bytes(),before)
        self.assertEqual(pipeline.starting_database(self.runs,self.seed),second/'tracker.sqlite3')
        self.assertFalse(list(self.runs.glob('.building-*')))
        failure = next(self.runs.glob('failed-*.json'))
        self.assertEqual(json.loads(failure.read_text())['error'],'test failure')

    def test_lock(self):
        with pipeline.locked(self.runs):
            with self.assertRaisesRegex(RuntimeError,'Another run'):
                self.run_snapshot()

    def test_broken_pointer_never_restarts(self):
        self.runs.mkdir()
        (self.runs/'latest.json').write_text('{"run":"../elsewhere"}')
        with self.assertRaises(ValueError):
            self.run_snapshot()

    def test_missing_seed(self):
        self.seed.unlink()
        with self.assertRaises(FileNotFoundError):
            self.run_snapshot()
        self.assertFalse((self.runs/'latest.json').exists())

    def test_partial_collection(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory=sqlite3.Row
        db.execute('CREATE TABLE source_registry(key TEXT PRIMARY KEY, url TEXT, active INTEGER, access TEXT)')
        for key in ('openai-news','techcrunch'):
            db.execute("INSERT INTO source_registry VALUES (?,?,1,'rss')",(key,pipeline.SOURCES[key]))
        pipeline.collect_feeds.setup(db)
        original=pipeline.collect_feeds.collect
        from test_feeds import rss
        def collect(conn,key,**kwargs):
            return original(conn,key,lambda url: b'invalid' if key=='openai-news' else rss(),**kwargs)
        summary={}
        with patch.object(pipeline.collect_feeds,'collect',side_effect=collect):
            pipeline.collect(db,['openai-news','techcrunch'],summary)
            self.assertEqual(summary['failed_sources'],['openai-news'])
            self.assertEqual(summary['sources']['openai-news']['attempts'],2)
            self.assertEqual(summary['sources']['techcrunch']['attempts'],1)
            self.assertEqual(summary['added'],1)
            with self.assertRaisesRegex(RuntimeError,'All sources failed'):
                pipeline.collect(db,['openai-news'],{})
        self.assertEqual(summary['sources']['techcrunch']['added'],1)
        self.assertEqual(summary['sources']['openai-news']['status'],'failed')

    def test_retry_recovers(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory=sqlite3.Row
        db.execute('CREATE TABLE source_registry(key TEXT PRIMARY KEY, url TEXT, active INTEGER, access TEXT)')
        db.execute("INSERT INTO source_registry VALUES ('techcrunch',?,1,'rss')",(pipeline.SOURCES['techcrunch'],))
        pipeline.collect_feeds.setup(db)
        original=pipeline.collect_feeds.collect
        from test_feeds import rss
        inputs=iter([b'invalid',rss()])
        def collect(conn,key,**kwargs):
            return original(conn,key,lambda url: next(inputs),**kwargs)
        summary={}
        with patch.object(pipeline.collect_feeds,'collect',side_effect=collect):
            pipeline.collect(db,['techcrunch'],summary)
        self.assertEqual(summary['failed_sources'],[])
        self.assertEqual(summary['added'],1)
        self.assertEqual(summary['sources']['techcrunch']['attempts'],2)

    def test_offline_no_requests(self):
        with patch.object(pipeline.collect_feeds,'collect') as fetch:
            summary={}
            pipeline.collect(None,[],summary)
            fetch.assert_not_called()
            self.assertEqual(summary['added'],0)

    def test_changes_include_background_and_revisions(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory=sqlite3.Row
        db.executescript("""
            CREATE TABLE feed_items(feed_key,guid,published_at,title,url,tags,ai_hint);
            CREATE TABLE recall_decisions(feed_key,guid,published_at,item,lane);
            CREATE TABLE second_review(item,band);
            INSERT INTO feed_items VALUES ('a','1','2025','original','url','',1);
            CREATE TEMP TABLE prior_items AS SELECT * FROM feed_items;
            UPDATE feed_items SET title='corrected';
            INSERT INTO feed_items VALUES ('b','2','2026','=untrusted','url','',0);
            INSERT INTO recall_decisions VALUES ('a','1','2025','id1','priority'),('b','2','2026','id2','background');
            INSERT INTO second_review VALUES ('id1','Read first');
        """)
        pipeline.changes(db,self.root,dict(added=1,updated=1))
        with (self.root/'changes.csv').open(encoding='utf-8-sig') as f:
            rows=list(pipeline.csv.DictReader(f))
        self.assertEqual(rows[0]['title'],"'=untrusted")
        self.assertEqual(rows[0]['lane'],'background')
        self.assertEqual(rows[1]['previous_title'],'original')
        with self.assertRaises(ValueError):
            pipeline.changes(db,self.root,dict(added=0,updated=1))
        db.execute('DROP TABLE prior_items')
        db.execute('CREATE TEMP TABLE prior_items AS SELECT * FROM feed_items')
        pipeline.changes(db,self.root,dict(added=0,updated=0))
        self.assertEqual(len((self.root/'changes.csv').read_text().splitlines()),1)
