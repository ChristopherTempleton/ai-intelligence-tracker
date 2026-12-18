"""Deterministic offline selection tests."""
import sqlite3
import unittest
from unittest.mock import patch

import article_sample as audit


class SampleTests(unittest.TestCase):
    def setUp(self):
        db=self.db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory=sqlite3.Row
        db.executescript("""
            CREATE TABLE source_registry(key TEXT PRIMARY KEY,name TEXT);
            CREATE TABLE recall_queue(item TEXT PRIMARY KEY,feed_key TEXT,title TEXT,url TEXT,published_at TEXT);
            INSERT INTO source_registry VALUES ('verge','The Verge'),('claude','Claude API');
        """)
        self.enterContext(patch.object(audit,'FEEDS',{'verge':''}))
        self.enterContext(patch.object(audit,'PAGES',{'claude':''}))
        for key in ('verge','claude'):
            for i in reversed(range(12)):
                url='https://example.org/'+(str(i) if key=='verge' else 'log')
                db.execute("INSERT INTO recall_queue VALUES (?,?,?,?,?)",
                           (key+str(i),key,'Report '+str(i),url,f'2026-12-{i+1:02}'))

    def test_repeatability(self):
        self.db.execute('PRAGMA query_only=1')
        rows=audit.sample(self.db)
        self.assertEqual(rows,audit.sample(self.db))
        self.assertEqual([(r['item'],r['rank'],r['population']) for r in rows],
                         [(k+str(i),n,12) for k in ('claude','verge')
                          for n,i in enumerate((11,6,2),1)])

    def test_same_page_and_date_ties(self):
        self.db.execute("""INSERT INTO recall_queue VALUES
            ('aaa','verge','Earlier tie','https://example.org/11#section','2026-12-12')""")
        rows=[r for r in audit.sample(self.db) if r['channel']=='verge']
        self.assertEqual([r['item'] for r in rows],['aaa','verge6','verge2'])
        self.assertEqual(rows[0]['population'],13)
        self.assertEqual(rows[0]['name'],'The Verge')

    def test_incomplete_sample_is_explicit(self):
        self.db.execute("DELETE FROM recall_queue WHERE feed_key='claude'")
        with self.assertRaisesRegex(ValueError,'claude'):
            audit.sample(self.db)
