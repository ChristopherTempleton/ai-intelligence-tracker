import unittest
from article_clean import CleanError, clean_article


TITLE = "Court limits record production"
FIRST = ("On May 4, 2026, the district court ordered the parties to preserve all documents "
         "created after June 1, 2025, but did not require immediate production.")
SECOND = ("The ruling applies only to the named custodians. Additional records may be requested "
          "if plaintiffs first show good cause under Rule 26(b)(1).")
BODY = f"<h1>{TITLE}</h1><p>{FIRST}</p><p>{SECOND}</p>"


class ArticleTests(unittest.TestCase):
    def reject(self, html, reason, **kwargs):
        with self.assertRaises(CleanError) as error:
            clean_article(html.encode(), **kwargs)
        self.assertEqual(error.exception.reason, reason)

    def test_structure(self):
        html = f"""<html><head><title>News</title></head>
            <nav>Menu</nav><main><article><header><h1>{TITLE}</h1>
            <time>May 4, 2026</time></header><!-- junk --><script>junk</script>
            <p>{FIRST.replace("not", "<em>not</em>")}</p>
            <p hidden>junk</p><p aria-hidden="true">junk</p><p style="display: none!important">junk</p>
            <div class="cookie-banner">junk</div><div class="related-posts">junk</div>
            <aside>junk</aside><noscript>junk</noscript><nav>Menu</nav>
            <h2>Limits &amp; scope</h2><p>{SECOND}</p>
            <ul><li>Only A</li><li>Not B</li></ul><p>Accept all cookies</p>
            </article></main><footer>junk</footer></html>""".encode()
        expected = "\n\n".join([TITLE, "May 4, 2026", FIRST, "Limits & scope", SECOND, "Only A", "Not B"])
        self.assertEqual(clean_article(html, expected_title=TITLE), expected)
        self.assertEqual(clean_article(html), expected)

    def test_title(self):
        html = f"<title>{TITLE} | Daily Report</title><main><p>{FIRST}</p><p>{SECOND}</p></main>"
        self.assertIn(SECOND, clean_article(html.encode(), expected_title=TITLE))
        self.reject(html, "unsupported", expected_title="Court decides a tax dispute")

    def test_gates(self):
        for gate in ("Subscribe to continue reading", '<input type=password>',
                     '<script type="application/ld+json">{"isAccessibleForFree":false}</script>'):
            self.reject(gate + BODY, "paywall")
        for gate in ("Verify you are human", "Checking your browser"):
            self.reject(gate + BODY, "unsupported")

    def test_listings_and_junk(self):
        self.reject(f"<article>{BODY}</article>" * 2, "unsupported")
        self.reject(f"<main><a href='#'>{BODY}</a></main>", "unsupported")
        self.reject("<article><p>Short excerpt</p></article>", "parse")
        self.reject("<article><p>noise</p></article>".replace("noise", "hello " * 100), "parse")
        self.reject("", "parse")

    def test_sidebar_layout(self):
        html = f"""<article class="post-with-sidebar"><div class="nvidia-content">
            <div class="entry-content">{BODY}</div></div>
            <div class="sidebar">decoy</div></article>"""
        self.assertEqual(clean_article(html.encode(), expected_title=TITLE),
                         "\n\n".join([TITLE, FIRST, SECOND]))

    def test_separate_hero_and_cards(self):
        html = f"""<main id="wp--skip-link--target"><article class="card-block--hero">
            <h1>{TITLE}</h1></article><div class="wp-block-columns is-style-sidebar">
            <div class="wp-block-column"><div class="entry-content wp-block-post-content">
            <div class="MSTTSPlayerContentSource"><p>{FIRST}</p><p>{SECOND}</p></div>
            </div></div></div><article class="card-block--default"><a href="#">decoy</a>
            </article><article class="card-block--default"><a href="#">more</a></article></main>"""
        self.assertEqual(clean_article(html.encode(), expected_title=TITLE),
                         "\n\n".join([TITLE, FIRST, SECOND]))
        self.reject(html + f"<article>{BODY}</article>", "unsupported")
        self.reject(html + f'<div class="entry-content">{BODY}</div>', "unsupported")

    def test_government_layout(self):
        for cls in ("field--name-body", "text-with-summary"):
            html = f"""<section class="nist-page__content"><div class="usa-banner">decoy</div>
                <div>unrelated</div><div class="{cls}">{BODY}
                <div class="nist-feedback">decoy</div></div></section>"""
            self.assertEqual(clean_article(html.encode(), expected_title=TITLE),
                             "\n\n".join([TITLE, FIRST, SECOND]))


class HeadingRegressionTests(unittest.TestCase):
    def test_headline_with_extended_feed_clause(self):
        title = "Court limits record production after discovery sanctions motion"
        extra = ", citing procedural defects under federal civil rules"
        page = BODY.replace(TITLE, title).encode()
        self.assertIn(FIRST, clean_article(page, expected_title=title + extra))
        with self.assertRaises(CleanError):
            clean_article(page, expected_title=title + " denied" + extra)

    def test_author_cards_are_not_story_headings(self):
        story = f'<main>{BODY}<div class="author-overview"><h1>Guest writer</h1></div></main>'
        self.assertNotIn('Guest writer', clean_article(story.encode(), expected_title=TITLE))
        with self.assertRaises(CleanError):
            clean_article(story.replace('author-overview', 'other').encode(), expected_title=TITLE)

    def test_layout_class_is_not_a_table_of_contents(self):
        page = f'<article><div class="toc-visible:md:grid">{BODY}</div><div class="toc-links">Links</div><p>Keep reading</p><p>View all</p></article>'
        self.assertEqual(clean_article(page.encode()), '\n\n'.join([TITLE, FIRST, SECOND]))
