import sqlite3
import unittest
from datetime import datetime, timezone

import edition

NOW = datetime(2026, 12, 18, tzinfo=timezone.utc)


class EditionTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.db.row_factory = sqlite3.Row
        self.addCleanup(self.db.close)
        self.db.executescript('''
            CREATE TABLE event_evidence(item, cluster_id, title, feed_key, url,
                                        organization, authority, published_at);
            CREATE TABLE recall_queue(item, prior_status);
        ''')
        self.n = 0

    def add(self, title, group=None, org='News A', authority='reporting', key='wire',
            status='review', day=17):
        self.n += 1
        item = str(self.n)
        self.db.execute('INSERT INTO event_evidence VALUES(?,?,?,?,?,?,?,?)',
                        (item, group or item, title, key, 'https://example.org/'+item,
                         org, authority, f'2026-12-{day:02}T00:00:00+00:00'))
        self.db.execute('INSERT INTO recall_queue VALUES(?,?)', (item, status))
        return item

    def picked(self):
        return edition.select(self.db, NOW)

    def test_quiet_day(self):
        for title in ('ChatGPT now available in Canada', 'Introducing GPT-6.1',
                      'AI attack prevention webinar', 'Redis suffers security breach',
                      'AI Act introduced in Senate', 'Vendor launches GPT-6 support',
                      'A prompt injection could expose user data'):
            self.add(title)
        self.add('Introducing GPT-7', key='openai-api')
        self.assertEqual(self.picked(), [])

    def test_balance(self):
        for i in range(10):
            self.add(f'Attackers use AI for phishing campaign {i}')
            self.add(f'Introducing GPT-{i+1}')
        self.add('Judge sanctions law firm over AI privilege review')
        self.add('EU AI Act enters into force')
        self.assertEqual(edition.Counter(r['topic'] for r in self.picked()),
                         dict(security=3, ediscovery=1, legislation=1, models=1))

    def test_agent_and_dedup(self):
        self.add('AI agent deleted production data without permission', 'one')
        self.add('Rogue AI agent wipes database', 'one', org='News B')
        self.add('Rogue AI agent wipes database', 'two')
        results = self.picked()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['topic'], 'security')

    def test_eligibility(self):
        self.add('AI malware breaks out', status='invalid')
        self.add('AI phishing campaign', day=1)
        self.add('AI agent went rogue', day=19)
        self.assertFalse(self.picked())

    def test_ceo_requires_independent_reporting(self):
        title = 'Sam Altman says AI will change legal work'
        self.add(title, 'a')
        self.add(title+'!', 'a', org='News B')
        self.add('Sam Altman predicts AI will transform legal work', 'a',
                 org='Vendor', authority='vendor')
        self.add('Sam Altman warns AI will replace legal work', 'a')
        self.add('Sam Altman warns of AI costs', 'a', org='News B')
        self.assertFalse(self.picked())
        peer = self.add('Sam Altman predicts AI will reshape legal work', 'a', org='News C')
        pick, = self.picked()
        self.assertEqual(pick['topic'], 'leadership')
        self.assertTrue(peer in pick['evidence_items'] or pick['item']==peer)

    def test_actual_harm_above_discussion(self):
        self.add('AI surveillance goes viral')
        breach = self.add('Hackers breach company using AI tools')
        self.add('Rogue agent wipes customer files')
        self.assertEqual(self.picked()[0]['item'],breach)
        self.assertEqual(len(self.picked()),3)

    def test_publisher_misuse_series(self):
        valid='https://openai.com/index/disrupting-malicious-uses-of-ai-example'
        for key,url in [('openai-news',valid),('wire',valid),
                        ('openai-news',valid.replace('openai.com','openai.com.example.org')),
                        ('openai-news','https://openai.com/index/other?ref='+valid)]:
            item=self.add('Operation example '+str(self.n),key=key,authority='vendor')
            self.db.execute("UPDATE event_evidence SET url=? WHERE item=?",(url,item))
        pick,=self.picked()
        self.assertEqual((pick['item'],pick['topic']),('1','security'))
