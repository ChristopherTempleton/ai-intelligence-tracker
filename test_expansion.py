import csv
import unittest
from collect_feeds import FEEDS, parse
from process_feeds import HOSTS
from register_sources import REGISTRY
from recall_review import decide, retain

ATOM=b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>a</id>
<title>AI consultation</title><updated>2026-12-17T12:00:00Z</updated>
<link rel="self" href="https://www.gov.uk/feed"/>
<link rel="alternate" href="https://www.gov.uk/test"/></entry></feed>"""


class ExpansionTests(unittest.TestCase):
    def test_registry(self):
        with REGISTRY.open() as f:
            rows={r['key']:r for r in csv.DictReader(f)}
        for k,url in FEEDS.items():
            self.assertEqual(rows[k]['url'],url)
            self.assertEqual(rows[k]['access'],'atom' if k in {"uk-dsit","verge"} else 'rss')
            self.assertIn(k,HOSTS)

    def test_atom(self):
        records,total,bad=parse(ATOM,'uk-dsit')
        self.assertEqual((total,bad),(1,0))
        self.assertEqual(records['a','2026-12-17T12:00:00+00:00'][1],'https://www.gov.uk/test')

    def test_verge_preserves_published_date_on_edit(self):
        data=ATOM.replace(b'<updated>',b'<published>2026-12-15T02:00:00Z</published><updated>')
        rows,_,_=parse(data,'verge')
        self.assertIn(('a','2026-12-15T02:00:00+00:00'),rows)

    def test_reporting_registry(self):
        from cluster_events import OWNER
        keys={'ediscoverytoday','lawnext','verge','wired'}
        with REGISTRY.open() as f:
            entries={r['key']:r for r in csv.DictReader(f)}
        self.assertEqual(len({OWNER[k] for k in keys}),len(keys))
        for key in keys:
            self.assertEqual(entries[key]['authority'],'reporting')
            self.assertIn(entries[key]['host'],HOSTS[key])

    def test_bad_atom(self):
        for bad in (b'http://www.gov.uk/test',b'javascript:alert(1)'):
            with self.assertRaises(ValueError):
                parse(ATOM.replace(b'https://www.gov.uk/test',bad),'uk-dsit')

    def lane(self,key,title):
        return decide(dict(feed_key=key,title=title,status='review',topic='news',tags='',score=90),.7,.7)[0]

    def test_scope(self):
        self.assertEqual(self.lane('cisa','Router vulnerability'),'background')
        self.assertEqual(self.lane('cisa','Claude Code vulnerability'),'priority')
        self.assertEqual(self.lane('nist-news','AI standards update'),'policy')
        self.assertEqual(self.lane('uk-dsit','Staff spending'),'background')

    def test_retention(self):
        self.assertEqual(retain(('background','news','low'),'models')[0],'secondary')
        self.assertEqual(retain(('check','news','invalid'),'models')[0],'check')
