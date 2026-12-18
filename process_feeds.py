"""Rebuild the local review queue from feed metadata. No web requests or publishing."""
import argparse
from direct_pages import PAGES, LOGS
import csv
import re
import sqlite3
import unicodedata
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl, urlencode

HOSTS = {"openai-news": {"openai.com"}, "us-bills": {"www.govinfo.gov"},
         "ms-security": {"www.microsoft.com", "techcommunity.microsoft.com"},
         "techcrunch": {"techcrunch.com"}}
HOSTS.update({
    "ediscoverytoday": {"ediscoverytoday.com"},
    "lawnext": {"www.lawnext.com"},
    "verge": {"www.theverge.com"},
    "wired": {"www.wired.com"},
    "google-ai": {"blog.google"},
    "hf-blog": {"huggingface.co"},
    "bleeping": {"www.bleepingcomputer.com"},
    "uk-dsit": {"www.gov.uk"},
    "cisa": {"www.cisa.gov"},
    "securityweek": {"www.securityweek.com"},
    "deepmind": {"deepmind.google"},
    "nvidia": {"blogs.nvidia.com"},
    "aws": {"aws.amazon.com"},
    "ms-ai": {"www.microsoft.com"},
    "hackernews": {"thehackernews.com"},
    "nist-news": {"www.nist.gov"},
})
HOSTS.update({k:{urlsplit(url).hostname} for k,url in PAGES.items()})
HOSTS["meta"].add("about.fb.com")
BILL = re.compile(r"BILLS-(\d+[a-z]+\d+)([a-z]+)", re.I)
INCIDENT = re.compile(r"\b(breach(?:es)?|hack(?:ed|ing|s)?|leak(?:ed|s)?|security incident|data exposure|"
                      r"attack(?:s|ers)?|malicious|compromise[d]?|threat actors?|espionage|ransomware|"
                      r"vulnerabilit(?:y|ies)|unauthorized access|phishing|extortion|targets? .*agent)\b", re.I)
POLICY = re.compile(r"\b(legislation|new laws?|ai laws?|legislature|regulation[s]?|regulatory|ai act|executive order|"
                    r"bills?|ftc|lawmakers|congressional|senate|testimony|testifying|government policy)\b", re.I)
MODEL = re.compile(r"\b(gpt[- ]?\d[.\w-]*|gpt-(?:live|realtime|rosalind|red)|chatgpt images \d|o[134](?:-\w+)?|dall[· -]?e|whisper|sora|"
                   r"claude \d|gemini \d|new (?:\w+ ){0,2}models?|frontier cyber model)\b", re.I)
RELEASE = re.compile(r"\b(introduc\w+|launch\w*|releas\w+|new|upgrad\w+|retir\w+|"
                     r"deprecat\w+|available|improv\w+|updat\w+|announc\w+|hello|preview)\b", re.I)
CONTEXT = re.compile(r"\b(ai|agentic|artificial intelligence|llms?|chatgpt|anthropic|claude|openai|"
                     r"copilot|machine learning|language models?|deepfakes?|generative|automated decision|"
                     r"synthetic media|algorithmic|mistral|gemini)\b", re.I)


def norm(s):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", s).casefold()))


def canonical(url):
    u = urlsplit(url)
    if (u.scheme != "https" or not u.hostname or u.username is not None or u.port not in (None,443)
            or any(c.isspace() or ord(c)<32 for c in url) or "\\" in url):
        raise ValueError("unsafe URL")
    params = [(k,v) for k,v in parse_qsl(u.query, keep_blank_values=True)
              if not k.lower().startswith("utm_") and k.lower() not in ("gclid","fbclid")]
    return "https://" + u.hostname + u.path.rstrip("/") + ("?" + urlencode(params) if params else "")


def validate(r):
    url = canonical(r["url"])
    csaf = r["feed_key"] == "cisa" and re.fullmatch(
        r"https://raw\.githubusercontent\.com/cisagov/CSAF/develop/csaf_files/(IT|OT|VA)/white/20\d\d/[a-z0-9-]+\.json", url)
    if not csaf and urlsplit(url).hostname not in HOSTS.get(r["feed_key"], set()):
        raise ValueError("unexpected source host")
    if not norm(r["title"]) or not r["guid"].strip():
        raise ValueError("missing title or identifier")
    dt, seen = (datetime.fromisoformat(r[k]) for k in ("published_at","first_seen"))
    if dt.tzinfo is None or seen.tzinfo is None or dt > seen + timedelta(hours=24):
        raise ValueError("check publication time")
    if r["feed_key"] == "us-bills" and not (BILL.fullmatch(r["guid"]) and url.endswith("/"+r["guid"])):
        raise ValueError("check bill ID and version")
    if r["feed_key"] in LOGS:
        # A shared documentation URL is not a unique event identifier.
        url += "#" + r["guid"]
    return url, dt


def classify(r):
    title, key = re.sub("[‑–‐]", "-", r["title"]), r["feed_key"]
    ai = CONTEXT.search(title+" "+r["tags"])
    if key in ("nist-news","uk-dsit") and ai and not INCIDENT.search(title):
        return "legislation", "policy", "government AI activity, confirm legal status"
    if key == "us-bills":
        if ai:
            return "legislation", "policy", "bill metadata contains " + ai[0]
        return None, "low", "no explicit AI signal in bill metadata"
    if key == "ms-security" and not ai:
        return None, "low", "no explicit AI signal in security metadata"
    if key == "techcrunch" and not ai and not MODEL.search(title):
        return None, "low", "AI section only, check relevance"
    incident = INCIDENT.search(title)
    if incident and re.search(r"vulnerabilit|preparing for|beyond patching|adversarial attacks|stops attacks", title, re.I):
        return "security", "normal", "security research or prevention"
    if incident:
        return "security", "high", "possible incident or advisory: " + incident[0]
    policy = POLICY.search(title)
    if policy:
        return "legislation", "policy", "policy or enforcement signal: " + policy[0]
    if key == "openai-news" and r["tags"].lower() in {
            "story", "startup", "openai academy", "webinar", "webinars", "guides", "demos", "ai adoption"}:
        return "news", "low", "training, demo or adoption material"
    if MODEL.search(title):
        if re.search(r"system card|safety overview|model guide|follow-up|reducing bias", title, re.I):
            return "models", "normal", "model documentation"
        if re.search(r"^(using |how )|powered by|new (result|era|tools)|with (gpt|sora)",title,re.I):
            return "news", "normal", "application or research mention"
        if (RELEASE.search(title) or MODEL.fullmatch(title) or
                re.match(r"^(?:openai )?(gpt-|sora |o[134]\b)[^:]{0,22}:", title, re.I)):
            return "models", "high", "possible model change"
    if key == "ms-security" or r["tags"].lower() == "security" or re.search(r"\b(cybersecurity|prompt injection|cyber defense)\b",title,re.I):
        return "security", "normal", "security topic, no confirmed incident inferred"
    return "news", "normal", "general feed coverage, relevance unverified"


DDL = """
CREATE TABLE IF NOT EXISTS feed_assessments (
  feed_key TEXT, guid TEXT, published_at TEXT, canonical_url TEXT,
  category TEXT CHECK(category IN ('security','models','legislation','news')),
  priority TEXT NOT NULL, status TEXT NOT NULL, reason TEXT NOT NULL,
  archive_id TEXT, related_url TEXT,
  PRIMARY KEY(feed_key,guid,published_at),
  FOREIGN KEY(feed_key,guid,published_at) REFERENCES feed_items(feed_key,guid,published_at)
) STRICT;
CREATE VIEW IF NOT EXISTS review_queue AS
SELECT r.priority,r.category,r.status,r.reason,r.feed_key,r.published_at,i.title,i.url,
       r.related_url,r.archive_id,r.guid
FROM feed_assessments r JOIN feed_items i USING(feed_key,guid,published_at)
WHERE status IN ('review','possible_overlap');
"""
QUEUE = """SELECT * FROM review_queue ORDER BY
 CASE priority WHEN 'high' THEN 1 WHEN 'policy' THEN 2 ELSE 3 END,
 published_at DESC,feed_key,guid"""


def process(db):
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(DDL)
    counts = Counter()
    with db:
        db.execute("BEGIN IMMEDIATE")
        archive = defaultdict(list)
        for a in db.execute("SELECT id,category,source_url FROM dashboard_records"):
            archive[canonical(a["source_url"])].append(a)
        db.execute("DELETE FROM feed_assessments")
        seen, recent, exact = {}, [], {}
        # Compare new headlines to records with known archive citations first.
        items = db.execute("SELECT * FROM feed_items ORDER BY published_at DESC,feed_key,guid").fetchall()
        def unpublished(row):
            try:
                return canonical(row["url"]) not in archive
            except ValueError:
                return True
        for r in sorted(items, key=unpublished):
            url = related = aid = category = None
            priority = "low"
            try:
                url, dt = validate(r)
            except ValueError as exc:
                status, why = "invalid", str(exc)
            else:
                category, priority, why = classify(r)
                name = norm(r["title"])
                status = "review" if priority != "low" else "low_signal"
                if len(archive[url]) == 1:
                    a = archive[url][0]
                    aid, category = a["id"], a["category"]
                    status, why = "archive_link", "same citation as published card"
                elif len(archive[url]) > 1:
                    status, why = "possible_overlap", "citation supports multiple cards"
                elif (url,name) in exact:
                    related = exact[url,name]
                    status, why = "repeat", "same normalized link and headline"
                elif url in seen:
                    related = seen[url]
                    status, why = "possible_overlap", "same link with different headline"
                seen.setdefault(url,r["url"])
                exact.setdefault((url,name),r["url"])
                if status in ("review","archive_link","possible_overlap"):
                    bill = BILL.fullmatch(r["guid"]) if r["feed_key"] == "us-bills" else None
                    measure = bill[1] if bill else None
                    words = set(re.findall(r"\w+(?:[.-]\w+)*", r["title"].lower())) - {"a","the","to","and","in","of","for","on","with","is"}
                    if status == "review":
                        for other_dt, other_name, tokens, other_url, number in recent:
                            if measure and measure == number:
                                why = "same measure, retain both legislative versions"
                            elif abs(dt-other_dt) > timedelta(days=14) or measure or number:
                                continue
                            elif name == other_name:
                                why = "same headline within 14 days"
                            elif len(words & tokens) >= 5 and len(words & tokens)/len(words | tokens) >= .8:
                                why = "similar headlines within 14 days"
                            else:
                                continue
                            related, status = other_url, "possible_overlap"
                            break
                    recent.append((dt,name,words,r["url"],measure))
            db.execute("INSERT INTO feed_assessments VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (r["feed_key"],r["guid"],r["published_at"],url,category,priority,status,why,aid,related))
            counts[status] += 1
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Broken reference")
    return counts


def export(db, path):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        cursor = db.execute(QUEUE)
        writer.writerow([c[0] for c in cursor.description])
        for row in cursor:
            writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v for v in row])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database",type=Path)
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    if args.csv and args.csv.suffix.lower() != ".csv":
        parser.error("Expected a .csv output")
    with closing(sqlite3.connect(args.database.resolve().as_uri()+"?mode=rw",uri=True)) as db:
        print(process(db))
        if args.csv:
            export(db,args.csv)
