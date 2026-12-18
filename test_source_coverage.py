import json
import sqlite3
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import collect_feeds as c
import source_coverage as s
import process_feeds as p


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.execute('CREATE TABLE feed_items (url TEXT, feed_key TEXT)')

    def fixture(self, url):
        if url == s.KEV:
            return json.dumps(dict(vulnerabilities=[dict(cveID='CVE-2025-1111',
                dateAdded='2025-01-01', vulnerabilityName='Example')]))
        base = url.rsplit('/',1)[0]
        code = base.split('/')[-2]+'-01'
        return json.dumps(dict(feed=dict(entry=[dict(id=code, title='Example',
            published='2025-01-01T12:00:00Z',content=dict(src=base+'/2025/'+code.lower()+'.json'))])))

    def test_403(self):
        with patch.object(c.subprocess,'run',return_value=SimpleNamespace(
                returncode=22,stderr=b'curl: (22) The requested URL returned error: 403')):
            self.assertRaises(c.AccessDenied,c.download,c.FEEDS['cisa'])

    def test_overlap(self):
        self.db.execute("INSERT INTO feed_items VALUES ('https://www.cisa.gov/advisories/ot-01','cisa')")
        rows, total, bad = s.fallback(self.db,self.fixture)
        self.assertEqual((total,bad),(3,0))
        self.assertEqual({k[0] for k in rows},{'csaf:IT-01','csaf:VA-01','kev:CVE-2025-1111'})

    def test_reject_untrusted_link(self):
        with self.assertRaises(ValueError):
            s.fallback(self.db,lambda url:self.fixture(url).replace('cisagov','other'))
        with self.assertRaisesRegex(ValueError,'unexpected source host'):
            p.validate(dict(feed_key='cisa',url='https://raw.githubusercontent.com/other/CSAF/x.json'))

    def test_empty(self):
        self.assertRaises(ValueError,s.fallback,self.db,lambda url:'{"feed":{"entry":[]}}')

    def test_overlap_news(self):
        rows={('id','2025-01-01'):('Title','https://blogs.nvidia.com/story','','')}
        self.assertEqual(s.supplement('nvidia',(rows.copy(),1,0),lambda u:b'',
                         lambda data,key:(rows,1,0))[1],1)
