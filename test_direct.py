import sqlite3
import unittest
from unittest.mock import Mock

from collect_feeds import collect, setup
from direct_pages import PAGES, parse_page
from import_archive import ROOT, load, read_archive
from register_sources import register
from process_feeds import process
from recall_review import decide, retain


class DirectTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        load(self.db,read_archive(ROOT/'archive.js'))
        register(self.db)
        setup(self.db)

    def test_pages(self):
        for key,url in PAGES.items():
            self.assertEqual(self.db.execute('SELECT url FROM source_registry WHERE key=?',(key,)).fetchone()[0],url)
            with self.assertRaises(ValueError):
                parse_page(b'<html>Unavailable</html>',key)

    def test_multiple_changes_and_replay(self):
        data=b'## January 1, 2025 {#01-01-25}\n**API updates:**\n* Model upgrade\n* Retiring version A'
        for payload in (data,data,data+b'\n* Additional change'):
            self.assertTrue(collect(self.db,'gemini',lambda _:payload))
        self.assertEqual([r[0] for r in self.db.execute('SELECT added FROM feed_runs ORDER BY run_id')],[2,0,1])
        self.assertFalse(collect(self.db,'gemini',lambda _:b'Layout changed'))
        self.assertEqual(self.db.execute('SELECT count(*) FROM feed_items').fetchone()[0],3)
        process(self.db)
        self.assertEqual(self.db.execute("SELECT count(*) FROM feed_assessments WHERE status IN ('invalid','repeat')").fetchone()[0],0)

    def test_corrected_news_title(self):
        data=b'<a href="/news/model/">Product <b>First name</b> <i>January 2, 2025</i></a>'
        for payload in (data,data.replace(b'First',b'Corrected')):
            self.assertTrue(collect(self.db,'mistral',lambda _:payload))
        self.assertEqual(self.db.execute('SELECT sum(updated) FROM feed_runs').fetchone()[0],1)
        self.assertEqual(self.db.execute('SELECT title FROM feed_items').fetchone()[0],'Corrected name')

    def test_unapproved_endpoint(self):
        self.db.execute("UPDATE source_registry SET url='https://example.org/' WHERE key='claude'")
        self.db.commit()
        fetch=Mock()
        self.assertFalse(collect(self.db,'claude',fetch))
        fetch.assert_not_called()

    def test_vendor_scope(self):
        row=dict(feed_key='grok',title='Grok API — end of life',status='review',score=0,topic='news')
        self.assertEqual(decide(row,0,0)[:2],('priority','models'))
        self.assertEqual(decide(dict(row,title='Breach update'),0,0)[:2],('priority','security'))

    def test_policy_transition(self):
        self.assertEqual(retain(('policy','legislation','policy'),'news')[:2],('secondary','legislation'))

    def test_changelog_anchors(self):
        fixtures={
            'claude':'<article><h3 id="day">January 1, 2025</h3><ul><li id="a">Change</li></ul></article>',
            'deepseek':'<h2 id="date-2025-01-01">Date</h2><h3 id="a">Change</h3>',
            'grok':'<h2>January 2025</h2><div>Jan 1<div><span><h3 id="a">Change</h3></span></div></div>',
        }
        for key,html in fixtures.items():
            records,_,_=parse_page(html.encode(),key)
            self.assertTrue(next(iter(records.values()))[1].endswith('#a'))

    def test_external_link(self):
        with self.assertRaises(ValueError):
            parse_page(b'<article><header><time>Jan 2, 2025</time></header><a href="https://example.org/news">Test</a></article>','anthropic')
