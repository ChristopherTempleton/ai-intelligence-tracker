"""Private, opt-in article cache. Only cleaned bodies and revision receipts."""
import argparse
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import time

from fulltext_store import digest, MAX_BYTES

TTL = 3600
HISTORY = 30 * 86400
MAX_FILE = 16 * 1024**2
MAX_TEXT = 10 * 1024**2
MAX_ROWS = 1000
APP_ID = 0x41494331
FILE = 'articles.sqlite3'
STAGE = '.articles.pending'
LOCK = '.articles.lock'
SCHEMA = """
CREATE TABLE revisions(
 id INTEGER PRIMARY KEY, item TEXT NOT NULL, title TEXT NOT NULL, url TEXT NOT NULL,
 extractor TEXT NOT NULL, checksum TEXT NOT NULL, captured INTEGER NOT NULL,
 expires INTEGER NOT NULL CHECK(expires=captured+3600), body TEXT, reason TEXT,
 CHECK((body IS NULL)=(reason IS NOT NULL))
) STRICT;
CREATE UNIQUE INDEX current_revision ON revisions(item) WHERE body IS NOT NULL;
"""


@dataclass(frozen=True)
class Record:
    body: str = field(repr=False)
    captured: int
    expires: int
    checksum: str


def private(path, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if (not kind(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077
            or (not directory and info.st_nlink != 1)):
        raise ValueError('Expected private, owner-only storage')


def fit(db):
    db.execute('DELETE FROM revisions WHERE id NOT IN (SELECT id FROM revisions ORDER BY id DESC LIMIT ?)',
               (MAX_ROWS,))
    size = 0
    for ident, length in db.execute("""SELECT id,length(CAST(body AS BLOB)) FROM revisions
                                       WHERE body IS NOT NULL ORDER BY id DESC""").fetchall():
        size += length
        if size > MAX_TEXT:
            db.execute("UPDATE revisions SET body=NULL,reason='capacity' WHERE id=?", (ident,))
    # Serializing a compacted in-memory database avoids persistent WALs and free pages.
    while True:
        db.commit()
        db.execute('VACUUM')
        image = db.serialize()
        if len(image) <= MAX_FILE:
            return image
        if db.execute('SELECT count(*) FROM revisions').fetchone()[0] <= 1:
            raise ValueError('Revision exceeds cache budget')
        db.execute('DELETE FROM revisions WHERE id IN (SELECT id FROM revisions ORDER BY id LIMIT '
                   'max(1,(SELECT count(*) FROM revisions)/10))')


class ArticleCache:
    def __init__(self, directory):
        self.root = Path(directory).absolute()
        path = self.root.resolve()
        if (path.is_relative_to(Path(__file__).resolve().parent)
                or {'runs','backups','recovered-runs','.git'} & set(path.parts)
                or any((p/'.git').exists() for p in (path,*path.parents))):
            raise ValueError('Choose a private cache outside repositories and run folders')

    @contextmanager
    def _transaction(self):
        import fcntl
        self.root.mkdir(mode=0o700, exist_ok=True)
        private(self.root, True)
        if any(p.name not in {LOCK, FILE, STAGE} for p in self.root.iterdir()):
            raise ValueError('Use a dedicated cache directory')
        lock = self.root / LOCK
        if not lock.exists() and (self.root / STAGE).exists():
            raise ValueError('Unrecognized staging file')
        with os.fdopen(os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), 'r+b') as handle:
            private(lock)
            fcntl.flock(handle, fcntl.LOCK_EX)
            files = {p.name for p in self.root.iterdir()}
            if files - {FILE, STAGE, LOCK}:
                raise ValueError('Use a dedicated cache directory')
            path, temp = self.root / FILE, self.root / STAGE
            if STAGE in files:
                private(temp)
                temp.unlink()
            with closing(sqlite3.connect(':memory:')) as db:
                db.execute('PRAGMA temp_store=MEMORY')
                db.execute('PRAGMA trusted_schema=OFF')
                if FILE in files:
                    private(path)
                    if not 0 < path.stat().st_size <= MAX_FILE:
                        raise ValueError('Invalid cache size')
                    db.deserialize(path.read_bytes())
                    if (db.execute('PRAGMA application_id').fetchone()[0] != APP_ID or
                            db.execute('PRAGMA integrity_check').fetchall() != [('ok',)] or
                            db.execute("SELECT 1 FROM sqlite_schema WHERE type IN ('trigger','view')").fetchone()):
                        raise ValueError('Invalid article cache')
                else:
                    db.executescript(SCHEMA)
                    db.execute(f'PRAGMA application_id={APP_ID}')
                if db.execute('''SELECT 1 FROM revisions WHERE typeof(captured)!='integer'
                    OR typeof(expires)!='integer' OR expires!=captured+?''', (TTL,)).fetchone():
                    raise ValueError('Invalid cache timestamp')
                db.execute('PRAGMA secure_delete=ON')
                now = int(time.time())
                db.execute('DELETE FROM revisions WHERE captured<=?', (now-HISTORY,))
                db.execute("""UPDATE revisions SET body=NULL,reason='expired'
                              WHERE body IS NOT NULL AND (captured<=? OR captured>?)""", (now-TTL,now))
                yield db, now
                if db.total_changes or FILE not in files:
                    image = fit(db)
                    try:
                        with os.fdopen(os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600),'wb') as f:
                            f.write(image)
                            f.flush()
                            os.fsync(f.fileno())
                        os.replace(temp, path)
                        with closing_fd(self.root) as fd:
                            os.fsync(fd)
                    finally:
                        temp.unlink(missing_ok=True)

    def get(self, item, title, url, extractor):
        with self._transaction() as (db, now):
            row = db.execute("""SELECT body,captured,expires,checksum FROM revisions
                WHERE item=? AND title=? AND url=? AND extractor=? AND body IS NOT NULL""",
                (item,title,url,extractor)).fetchone()
            if row and digest(title,url,row[0]) != row[3]:
                raise ValueError('Cache digest mismatch')
        # No caller sees a hit until cleanup commits successfully.
        return Record(*row) if row and row[1] <= time.time() < row[1]+TTL else None

    def put(self, item, title, url, extractor, body):
        if (not re.fullmatch('[a-f0-9]{16}',item) or not title or not url.startswith('https://')
                or not extractor or len((title+url+extractor).encode()) > 16384
                or not body.strip() or '\0' in body or len(body.encode()) > min(MAX_TEXT,MAX_BYTES)):
            raise ValueError('Invalid article cache entry')
        checksum = digest(title,url,body)
        with self._transaction() as (db, now):
            row = db.execute('SELECT checksum,extractor,captured FROM revisions WHERE item=? AND body IS NOT NULL',
                             (item,)).fetchone()
            if row and row[:2] == (checksum, extractor):
                return row[2]
            else:
                db.execute("UPDATE revisions SET body=NULL,reason='superseded' WHERE item=? AND body IS NOT NULL",
                           (item,))
                db.execute("""INSERT INTO revisions(item,title,url,extractor,checksum,captured,expires,body)
                              VALUES (?,?,?,?,?,?,?,?)""", (item,title,url,extractor,checksum,now,now+TTL,body))

        return now

    def purge(self, item=None):
        with self._transaction() as (db, _):
            db.execute("""UPDATE revisions SET body=NULL,reason='cleared'
                          WHERE body IS NOT NULL AND (? IS NULL OR item=?)""", (item,item))

    def history(self, item):
        """Report version identity and availability without returning article text."""
        with self._transaction() as (db, _):
            db.row_factory = sqlite3.Row
            rows = db.execute("""SELECT item,title,url,extractor,checksum,captured,expires,
                coalesce(reason,'available') AS state FROM revisions WHERE item=? ORDER BY id DESC""",
                (item,)).fetchall()
        return [dict(row) for row in rows]

    def stats(self):
        with self._transaction() as (db, _):
            active, receipts, size = db.execute("""SELECT count(body),count(*),
                coalesce(sum(length(CAST(body AS BLOB))),0) FROM revisions""").fetchone()
        return dict(active=active, receipts=receipts, text_bytes=size,
                    file_bytes=(self.root/FILE).stat().st_size)


@contextmanager
def closing_fd(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        yield fd
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('sweep','purge'))
    parser.add_argument('directory', type=Path)
    parser.add_argument('--history', help='Include private revision receipts for this item')
    args = parser.parse_args()
    try:
        cache = ArticleCache(args.directory)
        if args.action == 'purge':
            cache.purge()
        result = cache.stats()
        if args.history:
            result['history'] = cache.history(args.history)
        print(json.dumps(result))
    except (ValueError, OSError, sqlite3.Error):
        parser.error('Cache maintenance failed. Keep cache access disabled and check private storage.')


if __name__ == '__main__':
    main()
