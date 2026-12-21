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
from index_rules import decode, require, timestamp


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
        print('Historical fallback')
        return
    data=decode(os.environ['PACKET'],dt.datetime.now(dt.timezone.utc))
    url='https://christophertempleton.com/ai-intelligence-tracker/data/index.json?prior='+str(time.time_ns())
    try:
        with urllib.request.urlopen(url,timeout=15) as res:
            require(res.url==url)
            old=json.loads(res.read(300000))
            require(data['issued']>old['issued'] and data['checked']>=old['checked'])
    except urllib.error.HTTPError as exc:
        if exc.code!=404:raise
    (dest/'data').mkdir()
    raw=(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n').encode('utf-8')
    (dest/'data/index.json').write_bytes(raw)
    write_overview(dest/'data',raw)
    print('Index checked',data['checked'],'links',len(data['items']))

if __name__=='__main__':build()
