import unittest

from article_clean import CleanError, clean_article, govinfo_url
from test_article_clean import FIRST, SECOND, TITLE


NEWS = f"""<main><h1 class="story-title">{TITLE}</h1>
<div class="post-body"><div id="articlebody" class="articlebody">
<p>{FIRST}</p><p>{SECOND}</p>
<p>Enjoyed this story? Follow us on Google News for exclusive content we post.</p></div></div>
<article class="latest">Promotion</article><article class="latest">Webinar</article></main>"""

PACKAGE = 'BILLS-119hr123ih'
DETAIL = f'https://www.govinfo.gov/app/details/{PACKAGE}'
TARGET = f'https://www.govinfo.gov/content/pkg/{PACKAGE}/html/{PACKAGE}.htm'
NAME = 'H.R. 123 (IH) - Records Act'
PAGE = f"""<title>{NAME} - {PACKAGE} | Content Details | GovInfo</title>
<article id="details-content"><a href="{TARGET[6:]}">Text</a></article>"""
BILL = f"""<pre>[Congressional Bills 119th Congress]
[From the U.S. Government Publishing Office]
[H.R. 123 Introduced in House (IH)]
&lt;DOC&gt;
{FIRST}
{SECOND}
&lt;all&gt;</pre>"""


class RegionTests(unittest.TestCase):
    def test_news(self):
        self.assertEqual(clean_article(NEWS.encode(), expected_title=TITLE),
                         '\n\n'.join([TITLE, FIRST, SECOND]))

    def test_ambiguous(self):
        for html, title in [(NEWS, 'Overseas tax case'), (NEWS, ''),
                            (NEWS.replace('Webinar', '<p>Another report</p>'), TITLE),
                            (NEWS + NEWS, TITLE)]:
            with self.assertRaises(CleanError):
                clean_article(html.encode(), expected_title=title)

    def test_official_link(self):
        self.assertEqual(govinfo_url(PAGE.encode(), DETAIL, NAME), TARGET)
        for html in [PAGE.replace('www.govinfo.gov', 'other.example'),
                     PAGE.replace('.htm', '.htm?token=abc'), PAGE.replace('Records', 'Budget'),
                     PAGE.replace('123ih.htm', '123is.htm'), '<input type=password>' + PAGE]:
            self.assertIsNone(govinfo_url(html.encode(), DETAIL, NAME))
        self.assertIsNone(govinfo_url(PAGE.encode(), DETAIL + '/summary', NAME))

    def test_bill(self):
        self.assertEqual(clean_article(BILL.encode(), expected_title=NAME, bill_url=TARGET),
                         FIRST + '\n' + SECOND)
        for html in [BILL.replace('123', '124'), BILL.replace('IH', 'IS'),
                     BILL.replace('119th', '118th'), BILL.replace('H.R.', 'S.'),
                     BILL.replace('&lt;all&gt;', ''), PAGE, BILL * 2]:
            with self.assertRaises(CleanError):
                clean_article(html.encode(), expected_title=NAME, bill_url=TARGET)
