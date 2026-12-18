"""Recognize GOV.UK attachment listings without following document links."""
from collections import Counter
import re

from bs4 import BeautifulSoup


def _tokens(text):
    return Counter(re.findall(r"\w+", text.casefold()))


def is_listing(data: bytes, body: str) -> bool:
    """Reject only when GOV.UK document cards account for most extracted words.

    Count occurrences so a single card cannot explain repeated prose. Require
    the Documents section and actual attachment links. A report with a short
    list of appendices and substantive findings should remain eligible.
    """
    if b'gem-c-attachment' not in data or not body.strip():
        return False
    soup = BeautifulSoup(data, 'html.parser', from_encoding='utf-8')
    main = soup.find('main')
    if not main or not any(h.get_text(strip=True).casefold() == 'documents'
                           for h in main.find_all('h2')):
        return False
    cards = Counter()
    for card in main.select('section.gem-c-attachment'):
        if card.select_one('.gem-c-attachment__title a[href]'):
            cards.update(_tokens(card.get_text(' ', strip=True)))
    words = _tokens(body)
    overlap = sum((words & cards).values())
    return overlap >= 40 and overlap > sum(words.values()) / 2
