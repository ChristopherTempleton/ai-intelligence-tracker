import json
import sqlite3
import unittest

import agent_watch as watch
import critical_incidents
import recall_review
import second_review


def sample(url):
    if 'misalignmentwatch' in url:
        return json.dumps(dict(count=1,incidents=[dict(id='inc_a',kind='Testing incident',
            page='https://misalignmentwatch.com/incident/example.html',
            first_reported='2026-01-01',title='AI agent wiped files without permission')])).encode()
    return json.dumps(dict(result=dict(data=dict(incidents=dict(nodes=[
        dict(incident_id=1152,date='2025-07-18',title='Replit agent executed unauthorized commands')
    ]))))).encode()


class AgentWatch(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.row_factory=sqlite3.Row
        self.addCleanup(self.db.close)

    def test_replay_and_offline(self):
        for _ in range(2):
            check=watch.refresh(self.db,True,sample)
            self.assertEqual([r['result'] for r in check.values()],[1,1])
        self.assertEqual(self.db.execute('SELECT count(*) FROM agent_leads').fetchone()[0],2)
        checks=watch.refresh(self.db,False,lambda url:self.fail('Offline fetch'))
        self.assertTrue(all(r['result']=='Skipped' and r['last_success'] for r in checks.values()))
        records=list(watch.review(self.db))
        self.assertEqual([r['report'] for r in records],['1152'])
        self.assertIn('manual_reference',records[0])

    def test_failures_keep_last_success(self):
        before=watch.refresh(self.db,True,sample)
        for bad in [b'{}',b'<!DOCTYPE html>',b'bad']:
            checks=watch.refresh(self.db,True,lambda url:bad)
            for source,row in checks.items():
                self.assertTrue(row['result'].startswith('Failed'))
                self.assertEqual(row['last_success'],before[source]['last_success'])
            self.assertEqual(len(list(watch.review(self.db))),1)

    def test_reject_links_and_duplicate_ids(self):
        source,url=next(iter(watch.ENDPOINTS.items()))
        with self.assertRaises(ValueError):
            list(watch.catalog(source,sample(url).replace(b'.com/',b'.com.evil/')))
        doc=json.loads(sample(url))
        doc['incidents']*=2
        doc['count']=2
        result=watch.refresh(self.db,True,lambda link:json.dumps(doc).encode() if link==url else sample(link))
        self.assertTrue(result[source]['result'].startswith('Failed'))
        self.assertEqual(len(list(watch.review(self.db))),1)

    def test_known_and_calibration_cases(self):
        for title in ['Replit AI agent snafu during code freeze',
                      'An OpenClaw agent ran amok on her inbox',
                      'Meta is having trouble with rogue AI agents',
                      'Gemini CLI reportedly destroyed user files',
                      'Google Antigravity erased a drive partition',
                      'Coding agent allegedly published an accusatory blog post',
                      'Cursor agent deleted a production database and backups',
                      'AI agent did not obey stop command and wiped production data',
                      'Microsoft confirms AI agent deleted customer files, denies data theft']:
            with self.subTest(title=title):
                self.assertEqual(watch.triage(title,'Incident date')[0],'verify')
                row=dict(title=title,feed_key='bleeping',score=0,status='review',topic='other',tags='')
                self.assertEqual(recall_review.decide(row,0,0)[:2],('priority','security'))
                self.assertEqual(second_review.classify(row,0,dict(incident=0,release=0,context=0))[0],'Read first')
                self.assertEqual(critical_incidents.classify(title).sector,'agent')

    def test_boundaries(self):
        for title in ['AI agent deleted files with user approval','AI agent did not delete files',
                      'AI agent deleted files in a simulation','Authorized AI agent wiped records',
                      'Anthropic tested agent blackmail in simulated corporate settings',
                      'Claude managed an office shop in a study','Human agent deleted files']:
            self.assertFalse(watch.candidate(title),title)
            self.assertIsNone(critical_incidents.classify(title),title)
        self.assertEqual(watch.triage('AI agents reached live websites during tests','Public incident')[0],'inspect')
        self.assertEqual(watch.triage('Hackers used AI agents to steal data','Incident date')[0],'inspect')
        self.assertEqual(critical_incidents.classify('Hackers breach bank using rogue AI agents').level,'critical')
        self.assertIn('who acted',critical_incidents.classify(
            'Meta AI agent posted advice without approval and exposed data').reason)
