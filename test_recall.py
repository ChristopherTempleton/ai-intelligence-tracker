import unittest
from recall_review import decide
from evaluate_recall import metrics


def lane(title, score=12, status='review', sec=.1, model=.1, feed='openai-news', fallback=True):
    return decide(dict(title=title,score=score,status=status,feed_key=feed,
                       topic='other'),sec,model,fallback=fallback)[0]


class RecallTests(unittest.TestCase):
    def test_seven_regressions(self):
        for title in ['Introducing Images 2.6','Access OpenAI models and Codex through your Oracle cloud commitment',
                      'Operation “False Witness”: Fake recovery service impersonating authorities',
                      'Deceptive Employment Scheme: AI-assisted hiring deception',
                      'OpenAI o1 and new tools for developers','DALL·E: Creating images from text',
                      'CLIP: Connecting text and images']:
            with self.subTest(title=title):
                self.assertEqual(lane(title),'priority')

    def test_no_suppression(self):
        for status in ['low_signal','archive_link','repeat','possible_overlap']:
            self.assertEqual(lane('New data breach',status=status),'priority')

    def test_thresholds(self):
        self.assertEqual(lane('Report',score=75),'priority')
        self.assertEqual(lane('Report',sec=.48),'priority')
        self.assertEqual(lane('Report',model=.34),'secondary')
        self.assertEqual(lane('Report'),'background')

    def test_exceptions(self):
        self.assertEqual(lane('Security breach',status='invalid'),'check')
        self.assertEqual(lane('Artificial Intelligence Act',feed='us-bills'),'policy')

    def test_fallback(self):
        self.assertEqual(lane('ChatGPT plugins',fallback=False),'background')
        self.assertEqual(lane('ChatGPT plugins'),'secondary')
        self.assertEqual(lane('Partners bring Claude to all students in the district'),'secondary')
        self.assertEqual(lane('Foreign influence activity'),'priority')

    def test_metrics(self):
        rows=[dict(expected=a,combined=b) for a,b in [(1,1),(0,1),(1,0),(0,0)]]
        self.assertEqual(metrics(rows,'combined'),(1,1,1,1,.5,.5,.5))
