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

    def test_redirect_host_pause(self):
        def redirect(*args, trace, before_redirect, **kwargs):
            trace.update(stage='article', redirect_host='blog.google')
            before_redirect('blog.google')
            trace.update(stage='robots')
            raise FetchError('permission', 403)
        self.fetch.side_effect = redirect
        first, second = coverage.check(self.db, permitted=True)
        self.assertEqual(first['http_status'], 403)
        self.assertEqual(second['stage'], 'article')
        self.assertIsNone(second['http_status'])
        self.assertEqual(self.fetch.call_count, 2)

    def test_listing_is_rejected_before_capture(self):
        with patch('article_extract.is_listing', return_value=True):
            first = next(coverage.check(self.db, permitted=True))
        self.assertEqual(first['stage'], 'clean')
        self.assertIn('listing', first['note'])
        self.assertFalse(self.db.execute('SELECT * FROM fulltext_content').fetchall())

    def test_bill_is_never_captured_from_landing_page(self):
        row = dict(channel='us-bills', feed_key='us-bills', guid='test', active=True,
                   url='https://www.govinfo.gov/app/details/BILLS-119hr1ih',
                   title='H.R. 1 (IH) - Test', published_at='2026-01-01', status='review')
        with patch('article_extract.lookup', return_value=row), patch('fulltext_store.skipped'):
            first = next(coverage.check(self.db, permitted=True))
        self.assertEqual(first['note'], 'No verified bill text link')
        self.fetch.assert_called_once()
        self.assertFalse(self.db.execute('SELECT * FROM fulltext_content').fetchall())
