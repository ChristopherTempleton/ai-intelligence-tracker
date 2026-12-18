"""Integration checks for extraction into the existing temporary store."""
import json
import sqlite3
import unittest
from contextlib import closing, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import article_extract as reader
import fulltext_store as store

GOOD, BLOCKED, LOG, OFF = (str(i)*16 for i in range(1,5))
HTML = b"""<html><head><title>Discovery decision</title></head>
<body><nav>Header links</nav><article><h1>Discovery decision</h1>
<p>The court did <strong>not</strong> order immediate production of every document
during this first stage of the hearing on Wednesday.</p>
<p>After hearing the arguments, the court stated that a limited review of the
disputed records may be appropriate if the parties cannot agree.</p>
<aside>Related stories</aside></article></body></html>"""


class ExtractTests(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.path = Path(root)/'example.sqlite3'
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript("""PRAGMA user_version=1;
                CREATE TABLE feed_items(feed_key,guid,published_at,title,url,
                    PRIMARY KEY(feed_key,guid,published_at));
                CREATE TABLE recall_decisions(item,feed_key,guid,published_at);
                CREATE TABLE source_registry(key,active);
                CREATE TABLE feed_assessments(feed_key,guid,published_at,status);""")
            for item,channel in [(GOOD,'lawnext'), (BLOCKED,'wired'), (LOG,'claude'), (OFF,'nist-news')]:
                key=(channel,item,'2026-12-01')
                db.execute('INSERT INTO feed_items VALUES (?,?,?,?,?)',
                           (*key,'Discovery decision','https://www.lawnext.com/decision'))
                db.execute('INSERT INTO recall_decisions VALUES (?,?,?,?)',(item,*key))
                db.execute('INSERT INTO source_registry VALUES (?,?)',(channel,item!=OFF))
                db.execute('INSERT INTO feed_assessments VALUES (?,?,?,?)',(*key,'review'))
            db.commit()
        self.db = self.enterContext(store.sandbox(self.path))
        self.fetch = self.enterContext(patch.object(reader,'fetch_article',return_value=HTML))

    def test_skip_before_network(self):
        self.assertEqual(reader.extract(self.db,GOOD).outcome,'permission')
        self.assertEqual(reader.extract(self.db,OFF,permitted=True).outcome,'permission')
        self.assertEqual(reader.extract(self.db,LOG,permitted=True).outcome,'unsupported')
        for batch in ([GOOD,'0'*16],[GOOD,GOOD],[],[GOOD]*6):
            self.assertRaises(ValueError,reader.pilot,self.db,batch,permitted=True)
        self.fetch.assert_not_called()

    def test_partial_success_and_replay(self):
        self.fetch.side_effect=[b'<p>Sign in to continue reading</p>', HTML, HTML]
        blocked,ok=reader.pilot(self.db,[BLOCKED,GOOD],permitted=True)
        self.assertEqual(blocked.outcome,'paywall')
        self.assertEqual(ok.outcome,'ok')
        self.assertEqual(reader.extract(self.db,GOOD,permitted=True),ok)
        bodies=self.db.execute('SELECT body FROM fulltext_content').fetchall()
        self.assertEqual(len(bodies),1)
        self.assertIn('did not order',bodies[0][0])
        self.assertNotIn('Header links',bodies[0][0])
        self.assertEqual(self.db.execute('SELECT count(*) FROM fulltext_attempts').fetchone()[0],3)

    def test_wrong_page(self):
        self.fetch.return_value=HTML.replace(b'Discovery decision',b'Other news')
        self.assertEqual(reader.extract(self.db,GOOD,permitted=True).outcome,'unsupported')
        self.assertFalse(self.db.execute('SELECT * FROM fulltext_content').fetchall())

    def test_cli_metadata_only(self):
        output=StringIO()
        with patch('sys.argv',['article_extract.py',str(self.path),GOOD,'--fetch-permitted']),redirect_stdout(output):
            self.assertEqual(reader.main(),0)
        self.assertGreater(json.loads(output.getvalue())['words'],40)
        self.assertNotIn('court',output.getvalue())
        with closing(sqlite3.connect(self.path)) as db:
            self.assertFalse(db.execute("SELECT 1 FROM sqlite_schema WHERE name LIKE 'fulltext_%'").fetchall())

    def test_fetch_failure_does_not_stop_next_channel(self):
        self.fetch.side_effect=[reader.FetchError('permission',403),HTML]
        denied,ok=reader.pilot(self.db,[BLOCKED,GOOD],permitted=True)
        self.assertEqual((denied.outcome,denied.http_status,ok.outcome),('permission',403,'ok'))
        rows=self.db.execute('SELECT status,http_status,error FROM fulltext_attempts ORDER BY attempt_id')
        self.assertEqual([tuple(row) for row in rows],[('blocked',403,'permission'),('ok',None,None)])
        self.assertEqual(self.db.execute('SELECT count(*) FROM feed_items').fetchone()[0],4)

    def test_cli_default_never_fetches(self):
        output=StringIO()
        with patch('sys.argv',['article_extract.py',str(self.path),GOOD]),redirect_stdout(output):
            self.assertEqual(reader.main(),0)
        self.fetch.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['outcome'],'permission')
