import unittest
from semantic_review import pair, score, normalized


def report(title):
    return dict(title=title,published_at="2026-01-01T12:00:00+00:00",feed_key="openai-news",
                category="news",priority="normal",reason="test")


class SemanticTests(unittest.TestCase):
    def test_version_guard(self):
        self.assertIsNone(pair(report("Introducing GPT-4"),report("Introducing GPT-5"),.98))
        self.assertIsNone(pair(report("Introducing GPT-5 mini"),report("Introducing GPT-5"),.98))

    def test_same_launch(self):
        self.assertTrue(pair(report("Introducing GPT-5"),report("GPT-5 System Card"),.56))
        self.assertIsNone(pair(report("Introducing GPT-5"),report("How teams use GPT-5"),.69))

    def test_hyphen(self):
        self.assertEqual(normalized("GPT‑5"),"gpt-5")

    def test_rules(self):
        import numpy as np
        security=score(report("Public data breach reported"),np.zeros(6))
        training=score(report("Training webinar"),np.zeros(6))
        self.assertGreaterEqual(security[0],75)
        self.assertLess(training[0],75)
