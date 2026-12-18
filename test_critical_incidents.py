"""Permanent December 2026 regression. No downloads, model files or private DB."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

import cluster_events
import critical_incidents as alerts
import edition
import edition_preview

# Independent copy of the two published headlines, intentionally not populated
# from REVIEWED_PAIRS. A lost ledger entry must fail this regression.
DOJ = [
    ('3cb87cf584558591','bleeping','2026-12-17T01:34:34+00:00',
     'US Justice Department confirms cyberattack amid AI hacking wave',
     'https://www.bleepingcomputer.com/news/security/us-justice-department-confirms-cyberattack-amid-ai-hacking-wave/'),
    ('d6e7651b4a6e2858','hackernews','2026-12-17T08:01:26+00:00',
     'Hackers Breach U.S. Justice Department Emergency Alert System Using AI-Assisted Attack Tools',
     'https://thehackernews.com/2026/12/hackers-breach-us-justice-department.html')
]
NOW = datetime(2026,12,18,tzinfo=timezone.utc)


class IncidentRegression(unittest.TestCase):
    def setUp(self):
        db = self.db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript("""CREATE TABLE recall_decisions(item TEXT PRIMARY KEY);
            CREATE TABLE recall_queue(item,feed_key,published_at,title,url,prior_status,lane,suggested_topic);
            CREATE TABLE source_registry(key TEXT PRIMARY KEY, authority);
            CREATE TABLE related_reports(a,b,sim,reason);
            CREATE VIEW feed_items AS SELECT * FROM recall_queue;""")
        cases = DOJ + [
            ('3','techcrunch','2026-12-17T10:00:00+00:00','AI surveillance goes viral','https://example.org/3'),
            ('4','wired','2026-12-17T10:00:00+00:00','DOJ charges hackers over unrelated bank breach','https://example.org/4'),
            ('5','lawnext','2026-12-17T10:00:00+00:00','Court orders AI document review','https://example.org/5')]
        for row in cases:
            db.execute('INSERT INTO recall_decisions VALUES (?)',(row[0],))
            db.execute("INSERT INTO source_registry VALUES (?,'reporting')",(row[1],))
            db.execute("INSERT INTO recall_queue VALUES(?,?,?,?,?,'review','priority','security')",row)
        db.commit()
        self.enterContext(patch.object(cluster_events,'vectors',side_effect=lambda texts,model:np.eye(len(texts))))

    def test_doj_one_lead_both_sources_across_rebuilds(self):
        for _ in range(2):
            cluster_events.build(self.db,None)
            picks = edition_preview.save(self.db,NOW)
            self.assertEqual(len({r['item'] for r in self.db.execute('SELECT item FROM event_evidence')}),5)
            self.assertEqual(picks[0]['item'],DOJ[1][0])
            self.assertEqual(picks[0]['priority'],'critical')
            self.assertIn('shared reporting',picks[0]['reason'])
            self.assertEqual(picks[0]['sector'],'government')
            self.assertEqual(picks[0]['evidence_items'],[DOJ[0][0]])
            self.assertFalse(any(p['item']==DOJ[0][0] for p in picks))
            self.assertTrue(any(p['topic']=='ediscovery' for p in picks))
            self.assertEqual(dict(self.db.execute('SELECT item,level FROM incident_review')),
                             {DOJ[0][0]:'verify',DOJ[1][0]:'critical'})
            self.assertEqual(self.db.execute('SELECT count(*) FROM candidate_groups').fetchone()[0],4)
            pair=self.db.execute("SELECT * FROM candidate_pairs WHERE disposition='grouped'").fetchall()
            self.assertEqual(len(pair),1)
            self.assertIn('Shared',pair[0]['reason'])
            self.assertEqual(edition.select(self.db,datetime(2027,1,3,tzinfo=timezone.utc)),[])
            self.assertFalse(self.db.execute('PRAGMA foreign_key_check').fetchall())
        with TemporaryDirectory() as d:
            page=Path(d)/'edition.html'
            edition_preview.preview(self.db,NOW,page)
            records=json.JSONDecoder().raw_decode(page.read_text().split('const archive=',1)[1])[0]
            lead=next(r for r in records if r['id']==DOJ[1][0])
            self.assertIn('Critical',lead['topic'])
            self.assertEqual(lead['also'][0]['url'],DOJ[0][4])

    def test_single_direct_report_still_surfaces(self):
        self.db.execute("UPDATE recall_queue SET prior_status='invalid' WHERE item=?",(DOJ[0][0],))
        self.db.commit()
        cluster_events.build(self.db,None)
        pick=edition.select(self.db,NOW)[0]
        self.assertEqual((pick['item'],pick['priority'],pick['evidence_items']),(DOJ[1][0],'critical',[]))


class ClassifierTests(unittest.TestCase):
    def test_sectors(self):
        for title, sector in [
            ('Ministry confirms AI-enabled intrusion, no data stolen','government'),
            ('Hackers breach power grid using AI','infrastructure'),
            ('Bank confirms AI-assisted fraud diverted funds','finance'),
            ('AI-powered ransomware attack shuts down hospital systems','healthcare'),
            ('Hackers breach major retailer using AI','enterprise'),
            ('AI agent deleted hospital records despite stop order','agent'),
            ('Utility agent shut down grid control without approval','agent')]:
            with self.subTest(title=title):
                r=alerts.classify(title)
                self.assertEqual((r.level,r.sector),('critical',sector))

    def test_controls(self):
        for title in ['Simulated AI agent deletes hospital records','Bank AI prevented fraud',
                      'Ministry denies reported AI intrusion','Grid operator warns AI could cause outages',
                      'DOJ charges hackers with AI-assisted breach of retailer',
                      'AI agent sends emails with approval','Hospital suffers ransomware attack',
                      'AI breach prevention webinar for banks','AI agent did not delete records',
                      'ThreatsDay: AI-Powered Bank Hacks, 100+ Critical Flaws']:
            with self.subTest(title=title):
                self.assertIsNone(alerts.classify(title))
        for title in [DOJ[0][3], 'Hospital reports suspected AI-assisted breach',
                      'OpenAI security incident reported','AI agent reportedly deleted records']:
            self.assertEqual(alerts.classify(title).level,'verify')

    def test_defensive_and_ambiguous_uses(self):
        for title in ['Bank uses AI to detect data breach',
                      'AI agent deleted malware files with approval',
                      'Hospital AI agent transferred patient records',
                      'Human bank agent deleted records without approval',
                      'Bank agent sent funds without authorization']:
            alert=alerts.classify(title)
            self.assertFalse(alert and alert.level=='critical',title)
        for title in ['AI-assisted wire fraud drains $4 million',
                      'Bank confirms AI-enabled breach but no money stolen']:
            self.assertEqual(alerts.classify(title).level,'critical')


class CapacityTests(unittest.TestCase):
    def test_overflow_remains_available_and_topic_caps_hold(self):
        import test_edition
        fixture = test_edition.EditionTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.db.execute('CREATE TABLE candidate_members(item TEXT PRIMARY KEY)')
        for i in range(5):
            item=fixture.add(f'AI agent deleted production records without permission at site {i}')
            fixture.db.execute('INSERT INTO candidate_members VALUES (?)',(item,))
        for title in ('AI surveillance goes viral','EU AI Act enters into force','Judge sanctions AI privilege review'):
            item=fixture.add(title)
            fixture.db.execute('INSERT INTO candidate_members VALUES (?)',(item,))
        fixture.db.commit()
        fixture.db.execute('PRAGMA foreign_keys=ON')
        picks=edition_preview.save(fixture.db,NOW)
        self.assertEqual([p['priority'] for p in picks],['critical']*3+['standard']*2)
        self.assertEqual({p['topic'] for p in picks},{'security','legislation','ediscovery'})
        self.assertEqual(fixture.db.execute("SELECT count(*) FROM incident_review WHERE level='critical'").fetchone()[0],5)


class HeadlineFallbackTests(unittest.TestCase):
    def test_both_reports_reach_first_read_without_article_bodies(self):
        import recall_review
        import second_review
        # Frozen model outputs from the Dec 18 snapshot isolate the routing logic.
        inputs = [('Security',.270074,.516911,.071899,.178969),
                  ('',-.073036,.528516,.188621,.262309)]
        for (_,channel,_,title,_),(tags,learned,incident,release,context) in zip(DOJ,inputs):
            row = dict(title=title,feed_key=channel,score=0,topic='other',status='review',tags=tags)
            row['lane'],topic,_ = recall_review.decide(row,0,0)
            self.assertEqual((row['lane'],topic),('priority','security'))
            band,score,focus,*_ = second_review.classify(
                row, learned, dict(incident=incident,release=release,context=context))
            self.assertEqual((band,focus),('Read first','incident'))
            self.assertGreaterEqual(score,70)
