"""Supplement specialist feeds with official newsroom and CISA data."""
from datetime import datetime, timezone
import json
import os
import re
from urllib.parse import urlsplit

NEWS = {'meta': 'https://about.fb.com/feed/', 'nvidia': 'https://blogs.nvidia.com/feed/'}
CSAF = 'https://raw.githubusercontent.com/cisagov/CSAF/develop/csaf_files/'
KEV = 'https://raw.githubusercontent.com/cisagov/kev-data/main/known_exploited_vulnerabilities.json'


def note(message):
    print(message, flush=True)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as out:
            print(message, file=out)
            print(file=out)


def supplement(key, primary, fetch, parse):
    rows, _, bad = primary
    extra, _, rejected = parse(fetch(NEWS[key]), key)
    for identity, item in extra.items():
        if urlsplit(item[1]).netloc != urlsplit(NEWS[key]).netloc:
            raise ValueError('Unexpected newsroom host')
        rows.setdefault(identity, item)
    note(f'{key} · {len(extra)} newsroom entries · newest {max(k[1] for k in extra)[:10]}')
    return rows, len(rows)+bad+rejected, bad+rejected


def published(value):
    dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if dt.tzinfo is None or dt.date() > datetime.now(timezone.utc).date():
        raise ValueError('Invalid advisory date')
    return dt.astimezone(timezone.utc).isoformat(timespec='seconds')


def fallback(db, fetch):
    # Match the advisory ID across RSS and CSAF even when their timestamps differ.
    known = {url.rstrip('/').split('/')[-1].upper() for (url,) in db.execute(
        "SELECT url FROM feed_items WHERE feed_key='cisa' AND url LIKE 'https://www.cisa.gov/%'")}
    rows = {}
    try:
        for group in ('OT', 'IT', 'VA'):
            base = CSAF + group + '/white/'
            data = json.loads(fetch(base + 'cisa-csaf-' + group.lower() + '-feed-tlp-white.json'))
            entries = data['feed']['entry']
            if not entries:
                raise ValueError('Empty CSAF index')
            for entry in sorted(entries, key=lambda e: published(e['published']), reverse=True)[:30]:
                code, link = entry['id'], entry['content']['src']
                if not re.fullmatch(r'[A-Za-z0-9-]+', code) or not re.fullmatch(
                        re.escape(base) + r'20\d\d/' + re.escape(code.lower()) + r'\.json', link):
                    raise ValueError('Unexpected CSAF reference')
                if code.upper() in known:
                    continue
                title = entry['title'].strip()
                if not title:
                    raise ValueError('Missing CSAF title')
                rows['csaf:'+code, published(entry['published'])] = (title, link, 'CISA CSAF '+group, 0)
        catalog = json.loads(fetch(KEV))['vulnerabilities']
        if not catalog:
            raise ValueError('Empty CISA KEV catalog')
        for v in sorted(catalog, key=lambda v: v['dateAdded'], reverse=True)[:30]:
            code = v['cveID']
            if not re.fullmatch(r'CVE-20\d\d-\d{4,}', code):
                raise ValueError('Invalid KEV identifier')
            stamp = published(v['dateAdded']+'T00:00:00Z')
            link = 'https://www.cisa.gov/known-exploited-vulnerabilities-catalog?search='+code
            rows['kev:'+code, stamp] = (code+' — '+v['vulnerabilityName'], link, 'CISA KEV · date added', 0)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError('Unexpected CISA data format') from exc
    note(f'CISA RSS blocked (403). Official CSAF and KEV fallback · {len(rows)} entries · '
         'general alerts may be missing. Retrying RSS next run.')
    return rows, len(rows), 0
