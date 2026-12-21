"""Build only public site assets. Do not publish the repository checkout."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import shutil
import urllib.request
import urllib.error
import time
from index_rules import decode, require, stamp, timestamp

ROOT='https://christophertempleton.com/ai-intelligence-tracker/'
CUTOFF='research-index-archive-cutoff'
HEAD='<!doctype html>\n<html lang="en">\n<head>\n'
HTML_LIMIT=65536


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError('Unexpected archive redirect')


def mark_archive(path):
    # Keep the replay boundary in the staged page when both data files vanish.
    html=path.read_bytes().decode('utf-8')
    require(html.startswith(HEAD) and CUTOFF not in html.lower())
    # An already prepared packet may be up to 30 seconds ahead of this clock.
    cutoff=stamp(dt.datetime.now(dt.timezone.utc)+dt.timedelta(seconds=30))
    tag=f'  <meta name="{CUTOFF}" content="{cutoff}">\n'
    raw=(HEAD+tag+html[len(HEAD):]).encode('utf-8')
    require(len(raw)<=HTML_LIMIT)
    path.write_bytes(raw)


def archive_cutoff():
    url=ROOT+'?archive='+str(time.time_ns())
    req=urllib.request.Request(url,headers={'Cache-Control':'no-cache','Accept':'text/html'})
    with urllib.request.build_opener(NoRedirect).open(req,timeout=15) as res:
        require(res.status==200 and res.url==url and res.headers.get_content_type()=='text/html')
        raw=res.read(HTML_LIMIT+1)
    require(len(raw)<=HTML_LIMIT)
    html=raw.decode('utf-8')
    # Validate the tracker shell even when the packet endpoint returned 200.
    head,close,body=html.partition('</head>')
    require(head.startswith(HEAD) and close and '<body' in body and
            body.rstrip().endswith('</body>\n</html>'))
    require(f'<link rel="canonical" href="{ROOT}">' in head.lower())
    if CUTOFF not in html.lower():
        require(head.startswith(HEAD+'  <meta charset="utf-8">'))
        return None
    # Only accept the single literal marker we emit at the start of the head.
    prefix=HEAD+f'  <meta name="{CUTOFF}" content="'
    require(html.startswith(prefix) and html.lower().count(CUTOFF)==1)
    value,sep,rest=html[len(prefix):].partition('">\n')
    require(sep and rest.startswith('  <meta charset="utf-8">'))
    return timestamp(value)


def write_overview(folder, raw):
    """Emit positions only, tied to the exact validated, ordered link file."""
    try:
        from overview import select
        data=json.loads(raw)
        items=data['items']
        checked=timestamp(data['checked'])
        positions=select([row.copy() for row in items],data['checked'])
        require(type(positions) is list and len(positions)<=5)
        require(all(type(i) is int and 0<=i<len(items) and
                    dt.timedelta(0)<=checked-timestamp(items[i]['date'])<dt.timedelta(days=5)
                    for i in positions))
        require(len(set(positions))==len(positions))
        result=dict(version='priority-1',index=hashlib.sha256(raw).hexdigest(),positions=positions)
        encoded=json.dumps(result,separators=(',',':'))+'\n'
    except Exception as exc:
        # An optional ordering failure must neither block nor change the Index.
        print('::warning::Overview omitted. Latest by section remains available.',type(exc).__name__)
        return
    (folder/'overview.json').write_bytes(encoded.encode('ascii'))
    print('Automated priority links',len(positions))

def build():
    dest=Path('site')
    dest.mkdir()
    for file in ('index.html','reader.js','reader.css','archive.js'):
        path=Path(file)
        require(path.is_file() and not path.is_symlink())
        shutil.copyfile(path,dest/file)
    if os.environ.get('ARCHIVE_ONLY')=='true':
        require(not os.environ.get('PACKET'))
        mark_archive(dest/'index.html')
        print('Historical fallback')
        return
    data=decode(os.environ['PACKET'],dt.datetime.now(dt.timezone.utc))
    url=ROOT+'data/index.json?prior='+str(time.time_ns())
    try:
        with urllib.request.urlopen(url,timeout=15) as res:
            require(res.url==url)
            old=json.loads(res.read(300000))
            require(data['issued']>old['issued'] and data['checked']>=old['checked'])
    except urllib.error.HTTPError as exc:
        if exc.code!=404 or exc.url!=url:raise
        exc.close()
        missing=True
    else:
        missing=False
    # Mixed responses can come from different cached releases. Neither
    # combination proves a safe starting point, even for a newer packet.
    cutoff=archive_cutoff()
    require(missing==(cutoff is not None))
    if missing:
        require(cutoff<timestamp(data['issued'])<=dt.datetime.now(dt.timezone.utc))
    (dest/'data').mkdir()
    raw=(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n').encode('utf-8')
    (dest/'data/index.json').write_bytes(raw)
    write_overview(dest/'data',raw)
    print('Index checked',data['checked'],'links',len(data['items']))

if __name__=='__main__':build()
