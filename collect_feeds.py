"""Collect reviewed RSS, Atom and direct vendor pages as review candidates. Never publish."""
import argparse
from direct_pages import PAGES, parse_page
import html
import source_coverage as coverage_sources
import re
import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

# Check the registered endpoints against the reviewed endpoint allowlist.
PILOT = {
    "openai-news": "https://openai.com/news/rss.xml",
    "ms-security": "https://www.microsoft.com/en-us/security/blog/feed/",
    "us-bills": "https://www.govinfo.gov/rss/bills.xml",
    "techcrunch": "https://techcrunch.com/category/artificial-intelligence/feed/",
}
ATOM_FEEDS = {"uk-dsit", "verge"}
EXPANDED = {
    "ediscoverytoday": "https://ediscoverytoday.com/feed/",
    "lawnext": "https://www.lawnext.com/feed",
    "verge": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
    "wired": "https://www.wired.com/feed/tag/ai/latest/rss",
    "google-ai": "https://blog.google/innovation-and-ai/technology/ai/rss/",
    "hf-blog": "https://huggingface.co/blog/feed.xml",
    "bleeping": "https://www.bleepingcomputer.com/feed/",
    "uk-dsit": "https://www.gov.uk/government/organisations/department-for-science-innovation-and-technology.atom",
    "cisa": "https://www.cisa.gov/cybersecurity-advisories/all.xml",
    "securityweek": "https://www.securityweek.com/category/artificial-intelligence/feed/",
    "deepmind": "https://deepmind.google/blog/rss.xml",
    "nvidia": "https://blogs.nvidia.com/blog/category/deep-learning/feed/",
    "aws": "https://aws.amazon.com/blogs/machine-learning/feed/",
    "ms-ai": "https://www.microsoft.com/en-us/research/feed/",
    "hackernews": "https://feeds.feedburner.com/TheHackersNews",
    "nist-news": "https://www.nist.gov/news-events/news/rss.xml",
}
FEEDS = {**PILOT, **EXPANDED}
LIMIT = 12 * 1024 * 1024
AI = re.compile(r"\b(?:ai|artificial intelligence|machine learning|llms?|deepfake[s]?|"
                r"generative ai|copilot|chatgpt|openai|language models?|foundation models?)\b", re.I)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class AccessDenied(ValueError):
    pass


def download(url):
    result = subprocess.run([
        "curl", "-q", "--proto", "=https", "--fail", "--silent", "--show-error",
        "--connect-timeout", "10", "--max-time", "35", "--max-filesize", str(LIMIT),
        "--retry", "1", "--retry-max-time", "45", url
    ], capture_output=True, timeout=85)
    if result.returncode == 22 and re.search(rb'\b403\b', result.stderr):
        raise AccessDenied('HTTP 403')
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace")[:250] or "Download failed")
    return result.stdout


def clean(text):
    return " ".join(html.unescape(text or "").split())


def parse(data, key):
    if len(data) > LIMIT or b"\x00" in data or re.search(br"<!DOCTYPE|<!ENTITY", data, re.I):
        raise ValueError("Unsupported XML or response too large")
    root = ET.fromstring(data)
    atom = key in ATOM_FEEDS
    ns = "{http://www.w3.org/2005/Atom}" if atom else ""
    items = root.findall(ns+"entry" if atom else "./channel/item")
    if not items:
        raise ValueError("Expected nonempty feed")
    rows = {}
    rejected = 0
    for item in items:
        try:
            title = clean(item.findtext(ns+"title"))
            link = (item.findtext("link") or "").strip()
            if atom:
                link = next((x.get("href","").strip() for x in item.findall(ns+"link")
                             if x.get("rel","alternate")=="alternate"), "")
            parts = urlsplit(link)
            if (not title or parts.scheme != "https" or not parts.hostname or parts.username is not None
                    or parts.port is not None or any(c.isspace() for c in link)):
                raise ValueError("Incomplete item")
            if atom:
                # Verge refreshes updated timestamps on edits. Preserve publication identity.
                fields = ("published","updated") if key == "verge" else ("updated","published")
                raw = item.findtext(ns+fields[0]) or item.findtext(ns+fields[1]) or ""
                dt = datetime.fromisoformat(raw.replace("Z","+00:00"))
            else:
                dt = parsedate_to_datetime(item.findtext("pubDate") or "")
            if dt.tzinfo is None:
                raise ValueError("Missing time zone")
            stamp = dt.astimezone(timezone.utc).isoformat(timespec="seconds")
            guid = (item.findtext(ns+"id" if atom else "guid") or "").strip() or link
            tags = " | ".join(clean(x.text) for x in item.findall("category") if clean(x.text))
            if atom:
                tags = " | ".join(clean(x.get("term")) for x in item.findall(ns+"category"))
            # Broad feeds need a review hint. Keep all items to avoid silent losses.
            hint = key in ("openai-news", "techcrunch", "verge", "wired") or bool(AI.search(title + " " + tags))
            rows[guid, stamp] = (title, link, tags, int(hint))
        except (ValueError, TypeError, OverflowError):
            rejected += 1
    if not rows:
        raise ValueError(f"No usable items among {len(items)} entries")
    return rows, len(items), rejected


def setup(db):
    db.execute("PRAGMA foreign_keys=ON")
    if not db.execute("SELECT 1 FROM sqlite_schema WHERE name='source_registry'").fetchone():
        raise ValueError("Run register_sources.py first")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS feed_runs (
            run_id INTEGER PRIMARY KEY,
            feed_key TEXT NOT NULL REFERENCES source_registry(key),
            started_at TEXT NOT NULL, finished_at TEXT NOT NULL,
            received INTEGER NOT NULL, added INTEGER NOT NULL, updated INTEGER NOT NULL,
            rejected INTEGER NOT NULL, error TEXT
        ) STRICT;
        CREATE TABLE IF NOT EXISTS feed_items (
            feed_key TEXT NOT NULL REFERENCES source_registry(key),
            guid TEXT NOT NULL, published_at TEXT NOT NULL,
            title TEXT NOT NULL, url TEXT NOT NULL, tags TEXT NOT NULL,
            ai_hint INTEGER NOT NULL CHECK(ai_hint IN (0,1)),
            first_seen TEXT NOT NULL, last_changed TEXT NOT NULL,
            PRIMARY KEY(feed_key, guid, published_at)
        ) STRICT;
        CREATE INDEX IF NOT EXISTS feed_review ON feed_items(ai_hint, published_at DESC);
    """)


def collect(db, key, fetch=download, *, strict=False):
    source = db.execute("SELECT url, active, access FROM source_registry WHERE key=?", (key,)).fetchone()
    if not source:
        raise ValueError(f"Unregistered feed {key}")
    url, active, access = source
    if not active:
        print(key, "inactive, skipped")
        return True
    start = now()
    try:
        if key in PAGES:
            if access != 'manual' or url != PAGES[key]:
                raise ValueError('Endpoint differs from reviewed page registry')
            try:
                rows, total, bad = parse_page(fetch(url), key)
            except (AttributeError, IndexError, StopIteration, TypeError, RuntimeError) as exc:
                raise ValueError('Unexpected page layout') from exc
        elif key not in FEEDS or access != ("atom" if key in ATOM_FEEDS else "rss") or url != FEEDS[key]:
            raise ValueError("Endpoint differs from reviewed feed registry")
        else:
            try:
                data = fetch(url)
            except AccessDenied:
                if key != 'cisa':
                    raise
                rows, total, bad = coverage_sources.fallback(db, fetch)
            else:
                rows, total, bad = parse(data, key)
        if key in coverage_sources.NEWS:
            rows, total, bad = coverage_sources.supplement(key, (rows, total, bad), fetch, parse)
        if strict and bad:
            raise ValueError(f"Rejected batch with {bad} malformed entries among {total}")
        added = changed = 0
        seen = now()
        with db:
            db.execute("BEGIN IMMEDIATE")
            for (guid, stamp), fields in rows.items():
                identity = (key, guid, stamp)
                old = db.execute("""SELECT title,url,tags,ai_hint FROM feed_items
                                    WHERE feed_key=? AND guid=? AND published_at=?""", identity).fetchone()
                if old is None:
                    db.execute("INSERT INTO feed_items VALUES (?,?,?,?,?,?,?,?,?)",
                               (*identity, *fields, seen, seen))
                    added += 1
                elif tuple(old) != fields:
                    db.execute("""UPDATE feed_items SET title=?,url=?,tags=?,ai_hint=?,last_changed=?
                                  WHERE feed_key=? AND guid=? AND published_at=?""", (*fields, seen, *identity))
                    changed += 1
            db.execute("INSERT INTO feed_runs VALUES (NULL,?,?,?,?,?,?,?,NULL)",
                       (key, start, now(), total, added, changed, bad))
        print(f"{key}: {total} received, {added} new, {changed} updated, {bad} rejected")
        return bad == 0
    except (ValueError, ET.ParseError, subprocess.SubprocessError, OSError, sqlite3.IntegrityError) as exc:
        with db:
            db.execute("INSERT INTO feed_runs VALUES (NULL,?,?,?,0,0,0,0,?)", (key, start, now(), str(exc)[:300]))
        print(key, str(exc), file=sys.stderr)
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--feed", choices={**FEEDS, **PAGES})
    group.add_argument("--expanded-only", action="store_true")
    group.add_argument("--pages-only", action="store_true")
    group.add_argument("--all", action="store_true", help="Check all feeds and direct pages")
    args = parser.parse_args()
    keys = FEEDS
    if args.all:
        keys = {**FEEDS, **PAGES}
    elif args.pages_only:
        keys = PAGES
    elif args.feed:
        keys = [args.feed]
    elif args.expanded_only:
        keys = EXPANDED
    with closing(sqlite3.connect(args.database.resolve().as_uri() + "?mode=rw", uri=True)) as db:
        setup(db)
        results = [collect(db, key) for key in keys]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
