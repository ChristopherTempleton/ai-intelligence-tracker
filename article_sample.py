"""Fixed per-channel retrieval audit. No requests or database changes.

Population counts all indexed reports per channel. Take the newest, middle
and oldest of the latest ten distinct pages. For shared logs use report IDs
instead, because different changes often have identical page URLs.
"""
from urllib.parse import urldefrag

from collect_feeds import FEEDS, PAGES
from direct_pages import LOGS


def sample(db):
    groups = {key: [] for key in sorted(set(FEEDS) | set(PAGES))}
    for row in db.execute("""
        SELECT q.item,q.feed_key AS channel,q.title,q.url,q.published_at,s.name
        FROM recall_queue q JOIN source_registry s ON s.key=q.feed_key
        ORDER BY q.feed_key,q.published_at DESC,q.item
    """):
        if row['channel'] in groups:
            groups[row['channel']].append(dict(row))
    result = []
    for channel, rows in groups.items():
        pages = {}
        for row in rows:
            key = row['item'] if channel in LOGS else urldefrag(row['url']).url
            pages.setdefault(key, row)
            if len(pages) == 10:
                break
        window = list(pages.values())
        if len(window) < 3:
            raise ValueError('Insufficient distinct sample entries for '+channel)
        for rank, index in enumerate((0, len(window)//2, len(window)-1), 1):
            result.append(dict(window[index], rank=rank, population=len(rows)))
    return result
