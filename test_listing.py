import unittest

from article_listing import is_listing

CARD = """<section class="gem-c-attachment">
<h3 class="gem-c-attachment__title"><a href="/files/data.csv">Expenses</a></h3>
<p>View online</p><p>Request an accessible format</p>
<p>We will provide this file in a different format for assistive technology users.</p>
</section>"""
TEXT = ("Expenses View online Request an accessible format We will provide this file "
        "in a different format for assistive technology users.\n")
PAGE = ('<main><h2>Documents</h2>' + CARD * 3 + '</main>').encode()


class ListingTests(unittest.TestCase):
    def test_downloads(self):
        self.assertTrue(is_listing(PAGE, 'Expenses report\n' + TEXT * 3))

    def test_retains_analysis(self):
        self.assertFalse(is_listing(PAGE, TEXT * 3 + 'Research findings show real impact. ' * 20))

    def test_requires_linked_cards_in_document_section(self):
        for marker in (b'href', b'Documents', b'gem-c-attachment', b'main'):
            with self.subTest(marker=marker):
                self.assertFalse(is_listing(PAGE.replace(marker, b'other'), TEXT * 3))

    def test_ignored_cards_and_repetition(self):
        self.assertFalse(is_listing(PAGE, 'Narrative about transport. ' * 40))
        self.assertFalse(is_listing(PAGE, TEXT * 10))
