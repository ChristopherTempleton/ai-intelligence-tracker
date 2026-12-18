import unittest

from calibration_metrics import evaluate


def row(item, event, label, headline, body=None):
    return dict(item=item, event=event, label=label, topic='security',
                headline=headline, body=body)


class CalibrationTests(unittest.TestCase):
    def test_event_recall_and_slot_cost(self):
        rows = [row('a', 'A', 1, 91), row('b', 'A', 1, 90),
                row('c', 'B', 0, 85), row('d', 'C', None, 83),
                row('e', 'D', 1, None, 100), row('f', 'E', 1, 0)]
        result = evaluate(rows, 4, 1, 80)
        self.assertEqual(result['baseline'], dict(ids=list('abcd'), hits=['A'],
                                                  false=1, unknown=1, duplicate=1))
        self.assertEqual(result['hybrid'], dict(ids=list('eabc'), hits=['A', 'D'],
                                                false=1, unknown=0, duplicate=1))
        self.assertEqual(result['positive_events'], 3)
        self.assertEqual(result['delta'], 1/3)
        self.assertEqual(result['ci95'], [0, 1])
        self.assertEqual(result['gained'], ['D'])
        self.assertEqual(result, evaluate(rows[::-1], 4, 1, 80))

    def test_loss_at_same_budget_despite_no_score_decrease(self):
        rows = [row('z', 'X', 1, 70), row('y', 'Y', 1, 4, 95)]
        result = evaluate(rows, 1, 1, 95)
        self.assertEqual(result['lost'], ['X'])
        self.assertEqual(result['gained'], ['Y'])
        self.assertEqual(result['delta'], 0)
        self.assertEqual(result['ci95'], [-1, 1])

    def test_ties_and_missing_scores(self):
        rows = [row('c', 'X', None, None, 80), row('a', 'Y', 0, 40),
                row('b', 'Z', 0, 40, 79), row('d', 'D', None, 30, 80)]
        result = evaluate(rows, 10, .5, 80)
        self.assertEqual(result['baseline']['ids'], list('abdc'))
        self.assertEqual(result['hybrid']['ids'], list('abdc'))
        self.assertIsNone(result['delta'])
        self.assertIsNone(result['ci95'])
        self.assertEqual(evaluate(rows, 4, 1, 80)['hybrid']['ids'], list('dcab'))

    def test_zero_slots_and_empty_sample(self):
        result = evaluate([row('a', 'X', 1, 100)], 0, 1, 0)
        self.assertEqual(result['baseline']['ids'], [])
        self.assertEqual(result['ci95'], [0, 0])
        self.assertEqual(evaluate([], 10, 1, 0)['positive_events'], 0)

    def test_invalid_data(self):
        a = row('a', 'X', 1, 20)
        for rows in ([a, a], [dict(a, headline=float('nan'))], [dict(a, body=101)],
                     [dict(a, event='')], [dict(a, label='0')]):
            with self.assertRaises(ValueError):
                evaluate(rows, 1, 1, 50)
        with self.assertRaises(ValueError):
            evaluate([a], -1, 1, 50)


class CalibrationSplitTests(unittest.TestCase):
    def setUp(self):
        from calibrate_review import fit
        self.train = [row('a','A',0,75,10),row('b','B',1,10,95)]
        self.plan = fit(self.train,1)

    def test_freeze_and_overlap(self):
        from calibrate_review import compare
        for i,event in [('a','C'),('c','A')]:
            with self.assertRaises(ValueError):
                compare([row(i,event,1,75,10)],self.plan)
        self.assertEqual(self.plan['threshold'],90)
        self.assertEqual(self.plan['weight'],0.8)

    def test_unknown_displacement(self):
        from calibrate_review import compare
        result = compare([row('c','C',None,70,10),row('d','D',1,20,100)],self.plan)
        self.assertEqual(result['unknown_displaced'],['c'])
        self.assertFalse(result['review_for_expansion'])

    def test_no_unscored_displacement(self):
        from calibrate_review import compare
        result = compare([row('c','C',1,70),row('d','D',1,20,100)],self.plan)
        self.assertEqual(result['unscored_displaced'],['c'])
        self.assertEqual(result['lost'],['C'])
        self.assertFalse(result['review_for_expansion'])

    def test_reject_conflicting_or_insufficient_training(self):
        from calibrate_review import fit
        for rows in [[row('a','A',None,5)], [row('a','A',1,50),row('b','A',0,40)]]:
            with self.assertRaises(ValueError):
                fit(rows,1)
