"""Build only public site assets. Do not publish the repository checkout."""
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import urllib.request
import urllib.error
import time
from index_rules import decode, require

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
    (dest/'data/index.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    print('Index checked',data['checked'],'links',len(data['items']))

if __name__=='__main__':build()
