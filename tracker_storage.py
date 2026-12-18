"""Back up and restore completed AI tracker snapshots. Standard library only."""
import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path

RUN = re.compile(r'\d{8}T\d{6}Z-[a-f0-9]{8}')
TABLES = ('feed_items','recall_queue','reading_list','event_evidence','dashboard_records')
MAX_DB = 2 * 1024**3


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024**2), b''):
            h.update(block)
    return h.hexdigest()


def check_summary(summary):
    if (summary.get('status') != 'success' or not RUN.fullmatch(summary.get('run',''))
            or not all(type(summary.get('counts',{}).get(t)) is int for t in TABLES)):
        raise ValueError('Expected a completed run with record counts')


def reject_article_storage(db):
    if db.execute("""SELECT 1 FROM sqlite_schema WHERE lower(name) GLOB 'fulltext_*'
                     OR lower(name)='revisions'""").fetchone():
        raise ValueError('Article storage is excluded from tracker backups')


def validate(path, summary):
    check_summary(summary)
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        reject_article_storage(db)
        if db.execute('PRAGMA user_version').fetchone()[0] != 1:
            raise ValueError('Unsupported schema version')
        if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise ValueError('SQLite integrity check failed')
        if db.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('Broken foreign key')
        counts = {t:db.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in TABLES}
        if (any(counts[t]!=summary['counts'][t] for t in TABLES)
                or not counts['feed_items'] or not counts['dashboard_records']
                or counts['feed_items']!=counts['event_evidence']
                or counts['feed_items']!=counts['recall_queue']):
            raise ValueError('Database counts do not match completed run')


def unpack(archive, work):
    with zipfile.ZipFile(archive) as z:
        expected={'tracker.sqlite3','summary.json','manifest.json'}
        if len(z.namelist())!=3 or set(z.namelist())!=expected:
            raise ValueError('Unexpected archive contents')
        for name in expected:
            limit = MAX_DB if name=='tracker.sqlite3' else 2**20
            if z.getinfo(name).file_size>limit:
                raise ValueError('Backup member too large')
            with z.open(name) as src,(work/name).open('xb') as dest:
                shutil.copyfileobj(src,dest)
    info=json.loads((work/'manifest.json').read_bytes())
    if info.get('format')!=1:
        raise ValueError('Unsupported backup format')
    for name in ('tracker.sqlite3','summary.json'):
        if digest(work/name)!=info.get(name):
            raise ValueError('Checksum mismatch for '+name)
    summary=json.loads((work/'summary.json').read_bytes())
    validate(work/'tracker.sqlite3',summary)
    return summary


def verify(archive):
    with tempfile.TemporaryDirectory() as tmp:
        return unpack(archive,Path(tmp))


def backup(database,summary,folder):
    """Capture a consistent database and test the compressed copy before promotion."""
    check_summary(summary)
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    target=folder/('tracker-'+summary['run']+'.zip')
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        work=Path(tmp)
        dbpath=work/'tracker.sqlite3'
        with closing(sqlite3.connect(database.resolve().as_uri()+'?mode=ro',uri=True)) as src, \
             closing(sqlite3.connect(dbpath)) as dest:
            reject_article_storage(src)
            src.backup(dest)
        (work/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
        info={'format':1,'tracker.sqlite3':digest(dbpath),'summary.json':digest(work/'summary.json')}
        archive=work/'snapshot.zip'
        with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
            for name in ('tracker.sqlite3','summary.json'):
                z.write(work/name,name)
            z.writestr('manifest.json',json.dumps(info,sort_keys=True))
        os.chmod(archive,0o600)
        verify(archive)
        try:
            os.link(archive,target)
        except FileExistsError:
            if verify(target)!=summary:
                raise ValueError('Different backup already exists for this run')
            with zipfile.ZipFile(target) as z:
                if json.loads(z.read('manifest.json'))!=info:
                    raise ValueError('Existing backup has different data')
    return target


def restore(archive,folder):
    """Create an isolated runs folder. Never replace an existing destination."""
    folder.parent.mkdir(parents=True,exist_ok=True)
    if folder.exists() or folder.is_symlink():
        raise FileExistsError('Choose a new destination for recovery')
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        root=Path(tmp)
        work=root/'snapshot'
        work.mkdir(mode=0o700)
        summary=unpack(archive,work)
        run=summary['run']
        work.rename(root/run)
        shutil.copyfile(root/run/'summary.json',root/'latest.json')
        # Reserve the destination exclusively. Expose its pointer last.
        folder.mkdir(mode=0o700)
        (root/run).rename(folder/run)
        (root/'latest.json').rename(folder/'latest.json')
    return folder/run/'tracker.sqlite3'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='action',required=True)
    save=commands.add_parser('backup')
    save.add_argument('runs',type=Path)
    save.add_argument('--to',type=Path)
    commands.add_parser('verify').add_argument('archive',type=Path)
    recover=commands.add_parser('restore')
    recover.add_argument('archive',type=Path)
    recover.add_argument('destination',type=Path)
    args=parser.parse_args()
    if args.action=='backup':
        summary=json.loads((args.runs/'latest.json').read_text())
        check_summary(summary)
        archive=backup(args.runs/summary['run']/'tracker.sqlite3',summary,args.to or args.runs/'backups')
    elif args.action=='restore':
        print('Recovered database',restore(args.archive,args.destination))
        return
    else:
        archive=args.archive
    summary=verify(archive)
    print('Verified',archive,summary['counts'])
    print('SHA-256',digest(archive))


if __name__=='__main__':
    main()
