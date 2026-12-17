"""Read dated, public vendor listings without executing page scripts."""
import hashlib
import re
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit

PAGES = {
    'anthropic':'https://www.anthropic.com/news',
    'meta':'https://ai.meta.com/blog/',
    'mistral':'https://mistral.ai/news/',
    'deepseek':'https://api-docs.deepseek.com/updates/',
    'claude':'https://platform.claude.com/docs/en/release-notes/overview',
    'gemini':'https://aistudio.google.com/docs/changelog',
    'openai-api':'https://developers.openai.com/api/docs/changelog',
    'grok':'https://docs.grok.com/developers/release-notes',
}
LOGS={'claude':'Claude API','deepseek':'DeepSeek API','gemini':'Gemini API',
      'openai-api':'OpenAI API','grok':'Grok API'}
DATE=r'[A-Za-z]+ \d{1,2},? 20\d\d'


def day(raw):
    for fmt in ('%B %d %Y','%b %d %Y','%Y-%m-%d'):
        try:
            return datetime.strptime(raw.replace(',','').strip(),fmt).date()
        except ValueError:
            pass
    raise ValueError('Unknown date format')


def text(node):
    return ' '.join(node.get_text(' ',strip=True).replace('\u200b','').split())


def news(s,key):
    if key=='anthropic':
        for t in s.select('time'):
            card=t.find_parent('li') or t.parent.parent
            for a in card.select('a[href]'):
                if a.find_parent('header') or not text(a):
                    continue
                yield text(t),next(a.stripped_strings),a['href']
                break
    elif key=='meta':
        for a in s.select('a[href*="/blog/"]'):
            if text(a)!='Learn More':
                continue
            parts=list(a.parents)[3]
            fields=list(parts.stripped_strings)
            if len(fields)>=3 and re.fullmatch(DATE,fields[-2]):
                yield fields[-2],fields[0] if len(fields[0])>20 else fields[1],a['href']
    elif key=='mistral':
        for a in s.select('a[href^="/news/"]'):
            parts=list(a.stripped_strings)
            date=next((x for x in parts if re.fullmatch(DATE,x)),None)
            if date and len(parts)>2:
                yield date,parts[1],a['href']


def gemini(raw):
    sections=re.split(r'(?m)^## ('+DATE+r')\s*\{#([\w-]+)\}[^\n]*',raw)
    for date,anchor,body in zip(sections[1::3],sections[2::3],sections[3::3]):
        body=re.sub(r'(?m)^\*\*[^*\n]+ updates:\*\*\s*$', '',body)
        bullets=re.split(r'(?m)^[*-]\s+',body.strip())
        for part in bullets:
            clean=re.sub(r'\[([^\]]+)\]\([^)]+\)',r'\1',part)
            clean=re.sub(r'[*`#]','',clean).strip()
            if clean:
                yield date,clean,'#'+anchor


def releases(s,key):
    if key=='deepseek':
        for h in s.select('h3[id]'):
            parent=h.find_previous('h2',id=re.compile('^date-'))
            if parent:
                yield parent['id'][5:],text(h),'#'+h['id']
    elif key=='claude':
        for h in s.select('article h3[id]'):
            if not re.fullmatch(DATE,text(h)):
                continue
            for node in h.find_next_siblings():
                if node.name in ('h2','h3'):
                    break
                for li in node.find_all('li',recursive=False) if node.name=='ul' else [node] if node.name=='p' else []:
                    if text(li):
                        yield text(h),text(li),'#'+(li.get('id') or h['id'])
    elif key=='openai-api':
        for card in s.select('main div.grid'):
            date=next(card.stripped_strings,'')
            if not re.fullmatch(r'[A-Za-z]+ \d{1,2}',date):
                continue
            month=card.find_previous('h3')
            year=re.search(r'20\d\d',text(month))
            body=card.select_one('div[class*="ChangelogMarkdown"]') or card
            if year:
                yield date+' '+year[0],text(body),''
    elif key=='grok':
        # Infer the undated year from the next explicit historical year.
        years=[int(y[0]) for h in s.select('h2') if (y:=re.search(r'20\d\d',text(h)))]
        for h in s.select('h3[id]'):
            month=h.find_previous('h2')
            if not month:
                continue
            year=re.search(r'20\d\d',text(month))
            label=next(h.parent.parent.parent.stripped_strings,'')
            if re.fullmatch(r'[A-Za-z]+ \d{1,2}',label) and (year or years):
                yield label+' '+(year[0] if year else str(max(years)+1)),text(h),'#'+h['id']


def parse_page(data,key):
    if len(data)>12*1024*1024 or b'\0' in data:
        raise ValueError('Invalid page size or encoding')
    base=PAGES[key]
    raw=data.decode('utf-8-sig')
    if key=='gemini':
        entries=gemini(raw)
    else:
        from bs4 import BeautifulSoup
        soup=BeautifulSoup(raw,'html.parser')
        entries=releases(soup,key) if key in LOGS else news(soup,key)
    rows={}
    bad=0
    for rawdate,body,href in entries:
        try:
            date=day(rawdate)
            link=urljoin(base,href)
            parts=urlsplit(link)
            if (parts.scheme!='https' or parts.netloc!=urlsplit(base).netloc or
                    re.search(r'[\s\\\x00-\x1f]',link) or date>datetime.now(timezone.utc).date()):
                raise ValueError('Invalid link or date')
            body=' '.join(body.split())
            if not body:
                raise ValueError('Missing title')
            stamp=date.isoformat()+'T00:00:00+00:00'
            title=(LOGS[key]+' — ' if key in LOGS else '')+body
            # Keep separate changes on a shared page. Text revisions remain reviewable.
            identity=link+('\n'+body if key in LOGS else '')
            guid=hashlib.sha256(identity.encode()).hexdigest()
            if len(title)>200:
                title=title[:198].rsplit(' ',1)[0]+'…'
            rows[guid,stamp]=(title,link,'API changelog' if key in LOGS else 'Company news',1)
        except ValueError:
            bad+=1
    if not rows:
        raise ValueError('No dated entries found. Check page format.')
    return rows,len(rows)+bad,bad
