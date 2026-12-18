"""Private, in-memory experiments on copies of tracker snapshots. No HTTP client."""
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sqlite3

from analysis_contract import AnalysisInput, run_analysis

SCHEMA = Path(__file__).with_name('fulltext_schema.sql')
MAX_BYTES = 1_000_000


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def digest(title, url, text):
    data = json.dumps([title, url, text], ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


class _Sandbox(sqlite3.Connection):
    """Marker for isolated, private working copies."""


def memory_only(db):
    if not isinstance(db, _Sandbox) or any(r[2] for r in db.execute("PRAGMA database_list")) or not db.execute(
            'PRAGMA foreign_keys').fetchone()[0]:
        raise ValueError('Expected a temporary in-memory database with foreign keys enabled')


@contextmanager
def sandbox(snapshot):
    """Clone a private snapshot, apply the extension and discard everything on exit."""
    with closing(sqlite3.connect(':memory:', factory=_Sandbox)) as db:
        with closing(sqlite3.connect(Path(snapshot).resolve().as_uri()+'?mode=ro', uri=True)) as src:
            src.backup(db)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA temp_store=MEMORY')
        db.execute('PRAGMA foreign_keys=ON')
        memory_only(db)
        if db.execute('PRAGMA user_version').fetchone()[0] != 1:
            raise ValueError('Unsupported tracker version')
        db.execute('SELECT feed_key,guid,published_at,title,url FROM feed_items LIMIT 0')
        db.executescript(SCHEMA.read_text(encoding='utf-8'))
        yield db


def skipped(db, key, reason, http_status=None):
    """Keep only a controlled reason code, never publisher HTML or raw exceptions."""
    memory_only(db)
    if reason not in ('permission', 'paywall', 'unsupported', 'timeout', 'parse', 'http'):
        raise ValueError('Unknown reason code')
    status = 'blocked' if reason in ('permission','paywall','unsupported') else 'error'
    with db:
        db.execute("""INSERT INTO fulltext_attempts
          (feed_key,guid,published_at,attempted_at,status,http_status,error)
          VALUES (?,?,?,?,?,?,?)""", (*key, now(), status, http_status, reason))


def sweep(db):
    """Expire bodies and derived private text in long-running analysis sessions."""
    memory_only(db)
    stamp = now()
    with db:
        db.execute("""DELETE FROM fulltext_analysis WHERE content_id IN (
            SELECT content_id FROM fulltext_content WHERE body IS NOT NULL AND retain_until<=?)""", (stamp,))
        db.execute("""UPDATE fulltext_content SET body=NULL,purged_at=?
            WHERE body IS NOT NULL AND retain_until<=?""", (stamp,stamp))


def capture(db, key, body, extractor, *, deadline=None):
    """Record already-permitted plain text. The caller must handle permission checks."""
    memory_only(db)
    if not isinstance(body, str) or not body.strip() or '\0' in body or len(body.encode()) > MAX_BYTES:
        raise ValueError('Missing, invalid or oversized article text')
    row = db.execute('SELECT title,url FROM feed_items WHERE (feed_key,guid,published_at)=(?,?,?)',
                     key).fetchone()
    if not row:
        raise KeyError('Unregistered feed item')
    title, url = row
    sha = digest(title,url,body)
    stamp = now()
    expires = datetime.fromisoformat(stamp)+timedelta(hours=1)
    if deadline is not None:
        expires = min(expires, datetime.fromtimestamp(deadline, timezone.utc))
    expiry = expires.isoformat()
    if expiry <= stamp:
        raise ValueError('Expired article')
    sweep(db)
    with db:
        existing = db.execute("""SELECT content_id,retain_until FROM fulltext_content
            WHERE (feed_key,guid,published_at,content_hash)=(?,?,?,?) AND body IS NOT NULL""",
            (*key,sha)).fetchone()
        if existing:
            if datetime.fromisoformat(existing[1]) <= datetime.fromisoformat(stamp):
                raise ValueError('Expired content')
            ident = existing[0]
        else:
            ident = db.execute("""INSERT INTO fulltext_content
                (feed_key,guid,published_at,title,url,content_hash,extracted_at,extractor,body,retain_until)
                VALUES (?,?,?,?,?,?,?,?,?,?)""", (*key,title,url,sha,stamp,extractor,body,expiry)).lastrowid
        db.execute("""INSERT INTO fulltext_attempts
            (feed_key,guid,published_at,attempted_at,status,content_id)
            VALUES (?,?,?,?,'ok',?)""", (*key,stamp,ident))
    return ident


def analyze(db, content_id, engine):
    """Use an explicitly supplied offline engine. Write all validated results atomically."""
    memory_only(db)
    sweep(db)
    row = db.execute('SELECT * FROM fulltext_content WHERE content_id=?',(content_id,)).fetchone()
    if not row or not row['body'] or datetime.fromisoformat(row['retain_until']) <= datetime.now(timezone.utc):
        raise ValueError('Content missing or expired')
    if digest(row['title'],row['url'],row['body']) != row['content_hash']:
        raise ValueError('Content changed since capture')
    article = AnalysisInput(item_id=str(content_id),title=row['title'],text=row['body'],
                            publisher=row['feed_key'],url=row['url'])
    result = run_analysis(article, engine, allow_network=False)
    if row['retain_until'] <= now():
        sweep(db)
        raise ValueError('Article expired during analysis')
    if result.cost_microusd:
        raise ValueError('Unexpected cost from offline engine')
    with db:
        ident = db.execute("""INSERT INTO fulltext_analysis
            (content_id,method,provider,version,pipeline_version,classification,topic,
             significance,confidence,summary,elapsed_ms,cost_microusd,analyzed_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (content_id,result.method,result.provider,result.version,result.pipeline_version,
             result.classification,result.topic,result.significance,result.confidence,
             result.summary,result.elapsed_ms,result.cost_microusd,now())).lastrowid
        db.executemany("""INSERT INTO fulltext_evidence
            (analysis_id,start_offset,end_offset) VALUES (?,?,?)""",
            [(ident,e.start,e.end) for e in result.evidence])
        db.executemany('INSERT INTO fulltext_entities (analysis_id,entity) VALUES (?,?)',
                       [(ident,name) for name in dict.fromkeys(result.entities)])
    return ident
