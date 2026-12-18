import unittest

from article_clean import clean_article
from article_quality import assess


PARAGRAPHS = (
    "The department released its preliminary findings on Friday after interviewing witnesses "
    "and reviewing more than twenty thousand pages of court records.",
    "The new report says that two requests were still pending. It does not suggest that any "
    "of the records were destroyed before investigators arrived.",
    "Investigators will have another ninety days to collect statements from former employees "
    "before the court decides whether to grant an extension.",
    "In a separate order, the judge permitted the parties to submit additional exhibits by "
    "the end of June, subject to the existing confidentiality rules.",
)


def page(*parts):
    return ("<article><h1>Records review</h1>" + "".join(f"<p>{part}</p>" for part in parts)
            + "</article>").encode()


class QualityTests(unittest.TestCase):
    def test_clean_article_and_excluded_material(self):
        data = page(*PARAGRAPHS[:2]).replace(b"preliminary", b"<em>preliminary</em>")
        for tag in ("aside", "div hidden", "div class='newsletter'", "footer"):
            extra = f"<{tag}><p>{PARAGRAPHS[2]}</p><p>{PARAGRAPHS[3]}</p></{tag.split()[0]}>"
            html = data.replace(b"</article>", extra.encode() + b"</article>")
            self.assertEqual(assess(html, clean_article(html)), [])

    def test_missing_paragraphs(self):
        data = page(*PARAGRAPHS)
        self.assertEqual(assess(data, clean_article(page(*PARAGRAPHS[:2]))),
                         ["Possible missing paragraphs"])
        self.assertEqual(assess(data, clean_article(page(*PARAGRAPHS[:3]))), [])

    def test_repetition_and_boilerplate(self):
        data = page(*PARAGRAPHS, *PARAGRAPHS, "Cookie preferences")
        self.assertEqual(assess(data, clean_article(data)),
                         ["Repeated paragraphs", "Possible page boilerplate"])

    def test_excerpt(self):
        data = page(*PARAGRAPHS, "Continue reading →")
        self.assertEqual(assess(data, clean_article(data)), ["Possible excerpt"])

    def test_legitimate_repeated_labels_and_mid_sentence_ellipsis(self):
        data = page("Exception", *PARAGRAPHS[:2], "Exception", *PARAGRAPHS[2:],
                    "The judge discussed cookie settings … and the implications for privacy.")
        self.assertEqual(assess(data, clean_article(data)), [])
