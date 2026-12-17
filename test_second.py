import unittest
from second_review import classify


class SecondTests(unittest.TestCase):
    def rank(self,title,lane='secondary',tags=''):
        return classify(dict(title=title,lane=lane,tags=tags),-.9,
                        dict(incident=.1,release=.1,context=.8))

    def test_risk_override(self):
        self.assertEqual(self.rank('Unauthorized access to customer accounts')[0],'Read first')

    def test_release_override(self):
        self.assertEqual(self.rank('Introducing GPT-9')[0],'Read first')

    def test_preserve_priority(self):
        self.assertEqual(self.rank('Industry news','priority')[0],'Check next')

    def test_access(self):
        self.assertEqual(self.rank('Bringing ChatGPT to more school districts')[0],'Check next')

    def test_routine(self):
        self.assertEqual(self.rank('Training session',tags='Webinar')[0],'Keep for review')
