"""Extract one public, static HTML article. No scripts, resource loads or fallback to metadata."""
import re
from bs4 import BeautifulSoup, Comment

EXTRACTOR_VERSION = "html-2.6.8.2"


class CleanError(ValueError):
    def __init__(self, reason, detail=""):
        self.detail = detail
        self.reason = reason
        super().__init__(reason)


_WALL = re.compile(
    r"\b(?:subscribe|sign in|log in|register|create an account|unlock).{0,45}"
    r"(?:continue reading|read (?:the |this )?(?:full|rest|article|story)|access (?:this|the)|keep reading)"
    r"|\b(?:subscriber[s]?[- ]only|premium content|subscription required|already a subscriber|"
    r"you.ve reached your (?:free |monthly )?(?:article )?limit)\b", re.I)
_CHALLENGE = re.compile(
    r"verify (?:that )?you(?: are|.re) (?:a )?human|checking your browser|"
    r"enable (?:javascript|cookies) to continue|just a moment\.\.\.|attention required!|"
    r"access denied|are you a robot|security verification required", re.I)
_JUNK = re.compile(
    r"(?:^|\s)(?:(?:site|page|post|article|global|uswds|usa|nist|region|block|wp-block)[_-]+)?"
    r"(?:nav|navbar|navigation|menu|sidebar|footer|breadcrumb[s]?|"
    r"share|sharing|social|related|recommended|comments?|newsletter|cookie[s]?|"
    r"consent|advertisement|ads?|promo|popup|modal|hidden|sr-only|visually-hidden|"
    r"banner|feedback|skip-link|read-next|table-of-contents|toc)(?:$|[\s_-])", re.I)
_HIDDEN = re.compile(r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0)\s*(?:!important\s*)?(?:;|$)", re.I)
_PROMPT = re.compile(
    r"^(?:skip to (?:main )?content|share (?:this|on)|accept all|reject all|"
    r"manage cookies|(?:we|this (?:web)?site) use[s]? cookies|subscribe to our|"
    r"sign up for (?:our|the) newsletter|follow us on|all rights reserved|"
    r"read more$|back to top$)", re.I)
_BLOCKS = "h1 h2 h3 h4 h5 h6 header section article div p li blockquote br tr dt dd pre figcaption".split()


def _words(text):
    return set(re.findall(r"[^\W_]+", text.casefold())) - set(
        "a an and are as at by for from how in is of on or the to with our new introducing".split())


def _matches(expected, actual):
    words = _words(expected)
    common = words & _words(actual)
    return bool(common) and len(common) >= 0.6 * len(words)


def _visible(node):
    return " ".join(node.get_text(" ", strip=True).split())


def clean_article(data: bytes, *, expected_title: str = "") -> str:
    """Return normalized paragraphs separated by blank lines, or a controlled skip reason."""
    if not isinstance(data, bytes) or not data.strip() or b"\x00" in data:
        raise CleanError("parse", "Empty or invalid encoding")
    try:
        soup = BeautifulSoup(data, "html.parser", from_encoding="utf-8")
    except (ValueError, AssertionError, UnicodeError, RecursionError) as exc:
        raise CleanError("parse", "HTML parser rejected page") from exc
    title = _visible(soup.title) if soup.title else ""
    if (soup.select_one('input[type="password"], [id*="paywall" i], [class*="paywall" i]')
            or any(re.search(r'"isAccessibleForFree"\s*:\s*"?false', s.get_text(), re.I)
                   for s in soup.select('script[type="application/ld+json"]'))):
        raise CleanError("paywall", "Sign-in or access marker")
    for tag in soup.select("head, title, script, style, template, noscript, svg, iframe, canvas"):
        tag.extract()
    for comment in soup.find_all(string=lambda s: isinstance(s, Comment)):
        comment.extract()
    visible = title + " " + _visible(soup)
    if _WALL.search(visible):
        raise CleanError("paywall", "Subscription prompt")
    if _CHALLENGE.search(visible):
        raise CleanError("unsupported", "Browser challenge marker")

    for tag in reversed(soup.find_all(True)):
        attrs = tag.get("id", "") + " " + " ".join(tag.get("class", []))
        if (tag.name in {"nav", "footer", "aside", "form", "button", "dialog", "select", "del"}
                or tag.has_attr("hidden") or tag.has_attr("inert")
                or tag.get("aria-hidden", "").lower() == "true"
                or tag.get("role") in {"navigation", "banner", "dialog", "complementary", "contentinfo"}
                or _JUNK.search(attrs) or _HIDDEN.search(tag.get("style", ""))):
            tag.extract()

    # A hero and link cards may also use <article>. Require one unambiguous
    # prose body before treating cards as ancillary to the story.
    selector = ("[itemprop=articleBody], .article-body, .entry-content, .post-content, "
                ".article-content, .wp-block-post-content, .field--name-body, .text-with-summary")
    bodies = [node for node in soup.select(selector) if node.find("p")]
    ancestors = {id(parent) for body in bodies for parent in body.parents}
    bodies = [node for node in bodies if id(node) not in ancestors]
    if len(bodies) > 1:
        raise CleanError("unsupported", "Multiple possible article bodies")
    articles = soup.select("article, [role=article]")
    if bodies:
        root = bodies[0]
        for article in articles:
            if article is root or id(article) in ancestors:
                continue
            classes = article.get("class", [])
            hero = "card-block--hero" in classes and article.find("h1")
            card = "card-block--default" in classes and article.find("a")
            if not (hero or card) or sum(len(_visible(p)) >= 65 for p in article.find_all("p")) >= 2:
                raise CleanError("unsupported", "Additional story containers")
            if card:
                article.extract()
    elif len(articles) > 1:
        raise CleanError("unsupported", "Multiple article regions")
    else:
        root = articles[0] if articles else None
    root = root or soup.select_one('main, [role=main]') or soup.body or soup
    headings = root.find_all("h1") or soup.find_all("h1")
    heading = _visible(headings[0]) if headings else title
    if len(headings) > 1 or (expected_title and not _matches(expected_title, heading)):
        raise CleanError("unsupported", "Ambiguous or mismatched heading")
    if re.fullmatch(r"(?:log ?in|sign ?in|register|release notes|changelog|page not found|404|search results)", heading, re.I):
        raise CleanError("unsupported", "Non-article page")
    if not articles and not headings and not title and (root is soup or root is soup.body):
        raise CleanError("unsupported", "No article structure")
    if sum(len(_visible(a)) for a in root.find_all("a")) > len(_visible(root)) * .35:
        raise CleanError("unsupported", "High proportion of links")

    # Separate structural blocks only. Inline emphasis must not split dates, words or citations.
    for tag in root.find_all(_BLOCKS):
        tag.insert_before("\x00")
        tag.insert_after("\x00")
    for cell in root.find_all(["td", "th"]):
        cell.insert_after(" ")
    lines = [" ".join(line.replace("\u200b", "").split())
             for line in root.get_text().split("\x00")]
    lines = [line for line in lines if line and not _PROMPT.search(line)]
    if bodies and headings and root.find("h1") is None:
        lines.insert(0, heading)
    text = "\n\n".join(lines)
    words = text.split()
    if (len(text) < 250 or len(words) < 40 or sum(len(line) >= 65 for line in set(lines)) < 2
            or len(_words(text)) < 15 or text.count("\ufffd") > 2):
        raise CleanError("parse", "Insufficient prose or unreliable encoding")
    return text
