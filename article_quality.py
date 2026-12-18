"""Offline warning signals for extracted articles. Silence does not establish completeness."""
import re
from collections import Counter

from bs4 import BeautifulSoup

from article_clean import _HIDDEN, _JUNK, _PROMPT


_CHROME = re.compile(
    r"^(?:cookie (?:settings|preferences|policy)|manage (?:your )?(?:privacy|consent) (?:settings|preferences)|"
    r"accept (?:all )?cookies|sign up for (?:our|the) newsletter|subscribe to our newsletter|"
    r"skip to (?:main )?content|share this (?:article|post)|was this (?:page|article) helpful|"
    r"an official website of the united states government|do not sell or share my personal information)\b", re.I)
_CUTOFF = re.compile(
    r"(?:\.{3}|…|\[\.\.\.\]|\b(?:continue reading|read the full (?:article|story)|"
    r"continued on (?:the )?next page|view full article)[. →»]*)$", re.I)


def _key(text):
    return "".join(text.casefold().split()).replace("\u200b", "")


def _missing_prose(data, body):
    # Compare substantial, distinct paragraphs in the primary article region.
    # Exclude page furniture, hidden content and link lists before estimating loss.
    soup = BeautifulSoup(data, "html.parser", from_encoding="utf-8")
    for node in soup.select("script, style, template, noscript, nav, aside, footer, form, dialog, svg, del"):
        node.extract()
    for tag in reversed(soup.find_all(True)):
        attrs = tag.get("id", "") + " " + " ".join(tag.get("class", []))
        if (tag.has_attr("hidden") or tag.has_attr("inert") or tag.get("aria-hidden", "").lower() == "true"
                or tag.get("role") in {"navigation", "banner", "dialog", "complementary", "contentinfo"}
                or _HIDDEN.search(tag.get("style", "")) or _JUNK.search(attrs)):
            tag.extract()
    articles = soup.select("article, [role=article]")
    if len(articles) == 1:
        root = articles[0]
    else:
        root = soup.select_one("[itemprop=articleBody], .article-body, .entry-content, .post-content, .post-body #articlebody.articlebody, "
                               ".article-content, .wp-block-post-content, .field--name-body, .text-with-summary")
        root = root or soup.select_one("main, [role=main]")
    if root is None:
        return False
    paragraphs = set()
    for p in root.find_all("p"):
        text = " ".join(p.get_text().split())
        if len(text) < 100 or _PROMPT.search(text) or _CHROME.search(text):
            continue
        if sum(len(a.get_text()) for a in p.find_all("a")) < len(text) * .5:
            paragraphs.add(_key(text))
    normalized = _key(body)
    missing = [p for p in paragraphs if p not in normalized]
    return (len(missing) >= 2 and len(missing) >= .2 * len(paragraphs)
            or sum(map(len, missing)) >= max(500, len(normalized) * .4))


def assess(data: bytes, body: str) -> list[str]:
    """Return only fixed labels. Do not retain or log any source text."""
    warnings = []
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    counts = Counter(_key(line) for line in lines if len(line) >= 80)
    repeated = sum((n - 1) * len(line) for line, n in counts.items())
    if repeated and repeated >= .2 * sum(len(line) * n for line, n in counts.items()):
        warnings.append("Repeated paragraphs")
    if any(_CHROME.search(line) for line in lines):
        warnings.append("Possible page boilerplate")
    if lines and _CUTOFF.search(lines[-1]):
        warnings.append("Possible excerpt")
    if _missing_prose(data, body):
        warnings.append("Possible missing paragraphs")
    return warnings
