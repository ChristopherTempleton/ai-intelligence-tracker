"""Offline source attribution and conservative victim matching."""
from collections import Counter
import unittest
from unittest.mock import patch

import cluster_events as groups


def report(title, source='bleeping', stamp='2026-12-17T01:00:00+00:00', **kwargs):
    return groups.prepare(dict(title=title, feed_key=source, published_at=stamp,
                               authority='reporting', **kwargs))


def compare(a, b, sim=.05):
    return groups.compare(a, b, sim, Counter())


class IncidentTests(unittest.TestCase):
    def test_review_is_symmetric_exact_and_reversible(self):
        a,b = [report(title, source, stamp, url=url)
               for source,stamp,title,url in sorted(next(iter(groups.REVIEWED_PAIRS)))]
        self.assertEqual(compare(a,b), compare(b,a))
        self.assertEqual(compare(a,b)[0], 'group')
        self.assertIn('Shared', compare(a,b)[1])
        for change in (dict(url=a['url']+'/'), dict(title=a['title']+'.'),
                       dict(published_at='2026-12-17T01:34:35+00:00')):
            self.assertEqual(compare(groups.prepare(dict(a, **change)),b,.99)[0], 'check')
        with patch.dict(groups.REVIEWED_PAIRS, clear=True):
            self.assertEqual(compare(a,b)[0], 'check')

    def test_weak_match_compares_without_merging(self):
        first = report('DOJ confirms cyberattack')
        second = report('Hackers breach U.S. Department of Justice', 'hackernews',
                        '2026-12-18T02:00:00+01:00')
        self.assertEqual(compare(first,second)[0], 'check')
        for date in ['2026-12-18T01:00:01+00:00', '2026-12-17', '2026-12-17T09:20:00']:
            self.assertIsNone(compare(first,dict(second,published_at=date),.99))
        self.assertIsNone(compare(first,dict(second, owner=first['owner']),.99))
        self.assertIsNone(compare(first,dict(second, authority='vendor'),.99))

    def test_high_specificity(self):
        for left,right,asset in [('OpenAI','Open AI','CVE-2026-12345'),
                                 ('DOJ','US Justice Department','Emergency Alert System')]:
            a=report(f'{left} confirms cyberattack involving {asset}')
            b=report(f'Hackers breach {right} via {asset}', 'hackernews')
            self.assertEqual(compare(a,b)[0], 'group')

    def test_conflicts_override_high_similarity(self):
        a=report('DOJ confirms emergency alert system breach CVE-2026-12345')
        for title in ['DOJ confirms payroll portal breach CVE-2026-12345',
                      'DOJ confirms emergency alert system breach CVE-2026-12346',
                      'FBI confirms emergency alert system breach CVE-2026-12345',
                      'DOJ charges hackers in emergency alert system breach',
                      'DOJ confirms breach at regional hospital',
                      'DOJ denies emergency alert system breach',
                      'Hackers breach DOJ and FBI emergency alert system',
                      'DOJ confirms previous emergency alert system breach']:
            with self.subTest(title=title):
                self.assertIsNone(compare(a,report(title, 'hackernews'),.99))

    def test_review_precedes_weak_edges_without_chaining(self):
        edges={(0,1):('group',.99,'close wording and date'),
               (1,2):('group',.05,'Reviewed incident: same system')}
        self.assertEqual(groups.partition(3,edges), [{0},{1,2}])

    def test_reporter_is_not_the_victim(self):
        for verb in ('reports','confirms','discloses'):
            left = report(f'Microsoft {verb} Acme breach via CVE-2026-12345')
            right = report(f'Microsoft {verb} Contoso breach via CVE-2026-12345','hackernews')
            self.assertIsNone(compare(left,right,.99))
