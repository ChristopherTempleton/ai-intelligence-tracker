"""Public link index v1. No SQL, article bodies, credentials, or editorial editions."""
import base64
import datetime as dt
from html import unescape
import json
import re
import unicodedata
import zlib

# Keys are local aliases. Never derive publishers or labels from the content of an item.
SOURCES = {
    'OpenAI News': r'openai\.com/index/',
    'Google AI': r'blog\.google/innovation-and-ai/',
    'Google DeepMind': r'deepmind\.google/blog/',
    'Microsoft Research': r'www\.microsoft\.com/en-us/research/blog/',
    'Microsoft Security': r'www\.microsoft\.com/en-us/security/blog/',
    'NIST': r'www\.nist\.gov/news-events/news/',
    'GovInfo': r'www\.govinfo\.gov/app/details/BILLS-',
    'TechCrunch': r'techcrunch\.com/\d{4}/\d\d/\d\d/',
    'SecurityWeek': r'www\.securityweek\.com/',
    'eDiscovery Today': r'ediscoverytoday\.com/\d{4}/\d\d/\d\d/',
}
TOPICS = {'Discovery','New capabilities','Security','Federal bills','eDiscovery','AI news'}
BLOCK = re.compile(r'(?i)@|://|www\.|[<>\\{}]|\b(?:confidential|internal only|embargoed|private draft|client id|api[_ -]?key|password|subscriber.only|withdrawn|retracted|retraction|correction|sponsored|advertorial|promo code|coupon|register now|webinar|join us|save \d+%|early bird|black friday|cyber monday|gift guide|discount|sponsorship|customer stor(?:y|ies)|meet our customers|partner spotlight|holiday deals)\b|\b\d{3}-\d{2}-\d{4}\b|[A-Za-z0-9_]{38,}')
def require(ok):
    if not ok:
        raise ValueError('Invalid index or handoff')

def stamp(t):
    return t.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

def timestamp(v):
    require(type(v) is str and re.fullmatch(r'20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ',v))
    return dt.datetime.fromisoformat(v)

def privacy_hold(value):
    text=' '.join(unicodedata.normalize('NFKC',unescape(value)).casefold().split())
    return (BLOCK.search(text) or re.search(r'\b(?:internal (?:research )?notes?|privileged (?:memo|material)|do not publish|client.{0,65}matter|(?:client|matter)\s*(?:id\b|no\.|number\b|#)|not for (?:distribution|release)|private key|access token|secret key)\b',text)
            or re.search(r'(?<!\d)(?:\+?1[ .-]?)?\(?[2-9]\d{2}\)?[ .-]?[2-9]\d{2}[ .-]?\d{4}(?!\d)',text))

def valid_text(title):
    return (type(title) is str and 6 <= len(title) <= 350 and title == title.strip()
            and not privacy_hold(title) and all(not unicodedata.category(c).startswith('C') for c in title))

def valid_url(name,url):
    return (name in SOURCES and type(url) is str and len(url) <= 450 and
            re.fullmatch('https://'+SOURCES[name]+r'[a-zA-Z0-9][a-zA-Z0-9/_-]*',url)
            and not privacy_hold(url[8:].split('/',1)[1].replace('-',' ').replace('_',' ')) and '//' not in url[8:] and not re.search(r'(?i)(?:private|token|password|draft|unsubscribe|preview)[/_-]|[a-zA-Z0-9_]{40,}',url))

def check(obj,now):
    require(set(obj)=={'version','checked','issued','responding','items'} and obj['version']=='links-1')
    checked=timestamp(obj['checked'])
    require(checked<=timestamp(obj['issued'])<=now+dt.timedelta(seconds=30))
    require(dt.timedelta(0)<=now-checked<dt.timedelta(hours=8))
    require(type(obj['responding']) is int and 0<=obj['responding']<=len(SOURCES))
    require(type(obj['items']) is list and len(obj['items'])<=250)
    seen=set()
    previous=checked
    for row in obj['items']:
        require(set(row)=={'publisher','title','url','date','topic'})
        require(valid_text(row['title']) and valid_url(row['publisher'],row['url']))
        require(row['topic'] in TOPICS and row['url'] not in seen)
        seen.add(row['url'])
        t=timestamp(row['date'])
        require(checked-dt.timedelta(days=14)<=t<=previous)
        previous=t
    return obj

def encode(data):
    return base64.b64encode(zlib.compress(json.dumps(data,ensure_ascii=False,separators=(',',':')).encode(),9)).decode()

def decode(encoded,now):
    require(0<len(encoded)<=57000)
    z=zlib.decompressobj()
    raw=z.decompress(base64.b64decode(encoded,validate=True),300000)
    require(z.eof and not z.unused_data)
    obj=json.loads(raw)
    require(json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode()==raw)
    check(obj,now)
    require(now-timestamp(obj['issued'])<dt.timedelta(minutes=20))
    return obj
