"""In-memory constraints against the real v1 tracker schema."""
import sqlite3
import unittest

from collect_feeds import collect, setup
from import_archive import ROOT, load, read_archive
from register_sources import register
from test_feeds import rss

DDL = (ROOT / 'fulltext_schema.sql').read_text()
CONTENT = """INSERT INTO fulltext_content SELECT NULL,feed_key,guid,published_at,
 title,url,?,'2026-12-17','sample','a🌐c','2026-12-20',NULL FROM feed_items WHERE feed_key='us-bills'"""
ANALYSIS = """INSERT INTO fulltext_analysis VALUES(NULL,1,'local','test',?,'v1',
 'A','security',95,0.8,'Test',3,7,'2026-12-18')"""


class FulltextSchemaTests(unittest.TestCase):
    def setUp(self):
        db = self.db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('PRAGMA trusted_schema=OFF')
        load(db, read_archive(ROOT / 'archive.js'))
        register(db)
        setup(db)
        for key in ('us-bills','techcrunch'):
            self.assertTrue(collect(db,key,lambda _:rss()))
        db.executescript(DDL)
        db.execute(CONTENT,('a'*64,))

    def reject(self,sql,args=()):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(sql,args)

    def test_repeat(self):
        self.db.executescript(DDL)
        for sql,value in [('PRAGMA user_version',1),('PRAGMA foreign_keys',1),
                          ('PRAGMA integrity_check','ok'),('SELECT count(*) FROM feed_items',2),
                          ('SELECT count(*) FROM fulltext_content',1)]:
            self.assertEqual(self.db.execute(sql).fetchone()[0],value)
        self.assertFalse(self.db.execute('PRAGMA foreign_key_check').fetchall())
        self.assertFalse(self.db.in_transaction)

    def test_attempts(self):
        sql="""INSERT INTO fulltext_attempts SELECT NULL,feed_key,guid,published_at,
          '2026-12-17',?,?,?,? FROM feed_items WHERE feed_key=?"""
        for params in [('ok',200,None,1),('blocked',403,'denied',None),('error',None,'timeout',None)]:
            self.db.execute(sql,(*params,'us-bills'))
        for params in [('blocked',403,None,None),('error',500,'error',1),('ok',200,None,None),
                       ('ok',403,None,1),('ok',200,'denied',1)]:
            self.reject(sql,(*params,'us-bills'))
        self.reject(sql,('ok',200,None,1,'techcrunch'))
        self.reject('UPDATE fulltext_attempts SET status=status')

    def test_versions_and_retention(self):
        db=self.db
        self.reject(CONTENT,('x'*64,))
        self.reject(CONTENT,('a'*64,))
        self.reject("UPDATE fulltext_content SET body='other'")
        self.reject("UPDATE fulltext_content SET body=NULL")
        db.execute(ANALYSIS,('v1',))
        self.reject(ANALYSIS,('v1',))
        db.execute(ANALYSIS,('v2',))
        self.reject("UPDATE fulltext_analysis SET cost_microusd=0")
        self.assertEqual(db.execute('SELECT sum(cost_microusd) FROM fulltext_analysis').fetchone()[0],14)
        db.execute("UPDATE fulltext_content SET body=NULL,purged_at='2026-12-20'")
        self.reject("UPDATE fulltext_content SET body='restored',purged_at=NULL")
        self.reject(ANALYSIS,('v3',))
        db.execute(CONTENT,('a'*64,))

    def test_offsets_and_deletion(self):
        db=self.db
        db.execute(ANALYSIS,('v1',))
        db.execute("INSERT INTO fulltext_entities VALUES (1,'Name')")
        db.execute('INSERT INTO fulltext_evidence VALUES (1,1,3)')
        for start,end in [(-1,1),(2,2),(1,4)]:
            self.reject('INSERT INTO fulltext_evidence VALUES (1,?,?)',(start,end))
        self.reject('UPDATE fulltext_evidence SET end_offset=4')
        db.execute('DELETE FROM fulltext_analysis')
        for table in ('fulltext_entities','fulltext_evidence'):
            self.assertFalse(db.execute('SELECT * FROM '+table).fetchall())
