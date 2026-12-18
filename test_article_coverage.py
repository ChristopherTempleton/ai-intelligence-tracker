"""Offline checks of diagnostic boundaries."""
import unittest
from unittest.mock import patch

import article_coverage as coverage
import test_article_extract as fixtures
from article_fetch import FetchError


class CoverageTests(unittest.TestCase):
    def setUp(self):
        fixtures.ExtractTests.setUp(self)
        rows = [dict(item=item, channel=key, rank=i, url='https://www.lawnext.com/decision')
                for i, (item, key) in enumerate([(fixtures.GOOD, 'lawnext'),
                                                 (fixtures.BLOCKED, 'wired')], 1)]
        self.enterContext(patch.object(coverage, 'sample', return_value=rows))
        self.enterContext(patch.object(coverage.time, 'sleep'))

    def test_no_opt_in(self):
        self.assertEqual([r['stage'] for r in coverage.check(self.db)], ['preflight']*2)
        self.fetch.assert_not_called()

    def test_stop_after_forbidden(self):
        def forbidden(*args, trace, **kwargs):
            trace.update(stage='robots', note='Robots check unavailable')
            raise FetchError('permission', 403)
        self.fetch.side_effect = forbidden
        first, second = coverage.check(self.db, permitted=True)
        self.assertEqual((first['stage'], first['http_status']), ('robots', 403))
        self.assertEqual(second['outcome'], 'deferred')
        self.assertIsNone(second['http_status'])
        self.fetch.assert_called_once()

    def test_metadata_only(self):
        self.fetch.side_effect = [fixtures.HTML, fixtures.HTML.replace(b'Discovery decision', b'Other story')]
        first, second = coverage.check(self.db, permitted=True)
        self.assertEqual((first['stage'], first['warnings']), ('accepted', []))
        self.assertNotIn('immediate production', str(first))
        self.assertNotIn('content_id', first)
        self.assertEqual(second['stage'], 'clean')
        self.assertIn('heading', second['note'])
