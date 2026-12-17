import unittest
from collections import Counter
from cluster_events import compare, prepare, partition, evidence


def report(source,title,role='vendor',day='2026-12-10'):
    return prepare(dict(feed_key=source,title=title,authority=role,published_at=day))


class ClusterTests(unittest.TestCase):
    def test_avoid_chain(self):
        edges={(0,1):('group',.91,''),(1,2):('group',.89,'')}
        self.assertEqual(partition(3,edges),[{0,1},{2}])
        edges[0,2]=('group',.8,'')
        self.assertEqual(partition(3,edges),[{0,1,2}])

    def test_organization(self):
        rows=[report(k,'Introducing Gemini 4') for k in ('google-ai','deepmind','gemini')]
        self.assertEqual(evidence(rows),'One organization')
        self.assertEqual(evidence(rows+[report('techcrunch','Google launches Gemini 4','reporting')]),'Official and press')

    def test_shared_statement(self):
        self.assertEqual(evidence([report(k,'Joint statement on safety') for k in ('anthropic','openai-news')]),
                         'Shared statement or wording')

    def test_conflicts(self):
        a=report('openai-news','Introducing GPT-5.4 mini')
        for title in ('Introducing GPT-5.3 mini','Retiring GPT-5.4 mini','Introducing GPT-5.4 nano'):
            self.assertIsNone(compare(a,report('openai-api',title),.99,Counter()))
        self.assertIsNone(compare(a,report('openai-api',a['title'],day='2026-11-10'),1,Counter()))

    def test_bill_stages_separate(self):
        a=report('us-bills','Artificial Intelligence Act')
        self.assertIsNone(compare(a,a,1,Counter()))

    def test_borderline(self):
        a=report('google-ai','New Gemini 4 model')
        b=report('gemini','Updates on Gemini 4')
        self.assertEqual(compare(a,b,.47,Counter())[0],'check')

    def test_competitors(self):
        a=report('openai-api','New developer tools for agent workflows')
        b=report('claude','New developer tools for agent workflows in Claude')
        self.assertEqual(compare(a,b,.90,Counter())[0],'check')

    def test_external_report(self):
        a=report('deepmind','Introducing Gemini Titanium cyber defense')
        b=report('techcrunch','Google launches Titanium cyber model','reporting')
        self.assertEqual(compare(a,b,.59,Counter())[0],'group')

    def test_shared_wording(self):
        rows=[report(k,'Identical update on a model launch','reporting') for k in ('hackernews','bleeping')]
        self.assertEqual(evidence(rows),'Shared statement or wording')
