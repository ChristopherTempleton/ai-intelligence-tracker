"""Opt-in single-article reader. One vetted article redirect. No cookies, proxies or retries."""
from dataclasses import dataclass
import fnmatch
import http.client
import ipaddress
import queue
import re
import socket
import ssl
import sys
import threading
import time
from urllib.parse import parse_qsl, unquote, urlsplit

from process_feeds import HOSTS

AGENT = 'TempletonResearchBot'
MAX_BYTES = 2 * 1024 * 1024
ROBOTS_BYTES = 512 * 1024
TIMEOUT = 15


@dataclass(frozen=True)
class _Redirect:
    status: int
    location: str


class FetchError(Exception):
    def __init__(self, reason, http_status=None):
        super().__init__(reason)
        self.reason = reason
        self.http_status = http_status if http_status is not None and 100 <= http_status <= 599 else None


def _remaining(deadline):
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise FetchError('timeout')
    return seconds


def _resolve(host, deadline):
    # Isolate the blocking OS resolver. A late response cannot start a request.
    result = queue.Queue()
    def resolve():
        try:
            result.put(socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM))
        except OSError:
            result.put([])
    threading.Thread(target=resolve, daemon=True).start()
    answers = result.get(timeout=_remaining(deadline))
    addresses = [ipaddress.ip_address(a[4][0]) for a in answers]
    if not addresses:
        raise FetchError('http')
    for ip in addresses:
        if (not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback
                or ip.is_link_local or getattr(ip, 'ipv4_mapped', None)
                or (ip.version == 6 and (ip.sixtofour or ip.teredo or ip.is_site_local))):
            raise FetchError('permission')
    return min(addresses, key=lambda ip: ip.version)


def _request(host, address, target, limit, deadline):
    context = ssl.create_default_context()
    if sys.platform == 'darwin' and not context.cert_store_stats()['x509_ca']:
        context.load_verify_locations('/etc/ssl/cert.pem')
    family = socket.AF_INET if address.version == 4 else socket.AF_INET6
    with socket.socket(family, socket.SOCK_STREAM) as raw:
        raw.settimeout(_remaining(deadline))
        raw.connect((str(address), 443))
        raw.settimeout(_remaining(deadline))
        with context.wrap_socket(raw, server_hostname=host) as tls:
            def interrupt():
                try:
                    tls.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            timer = threading.Timer(_remaining(deadline), interrupt)
            timer.start()
            try:
                request = (f'GET {target} HTTP/1.1\r\nHost: {host}\r\nUser-Agent: {AGENT}/1.0\r\n'
                           'Accept-Encoding: identity\r\nConnection: close\r\n\r\n')
                tls.sendall(request.encode('ascii'))
                with http.client.HTTPResponse(tls) as reply:
                    reply.begin()
                    if not 100 <= reply.status <= 599:
                        raise FetchError('http')
                    if reply.status in (301, 302, 303, 307, 308) and target != '/robots.txt':
                        locations = reply.headers.get_all('Location', [])
                        if len(locations) == 1:
                            return _Redirect(reply.status, locations[0])
                    if reply.status != 200:
                        return reply.status, '', b''
                    if (reply.getheader('Content-Encoding', 'identity').lower() != 'identity'
                            or reply.getheader('Transfer-Encoding', 'chunked').lower() != 'chunked'
                            or (reply.length is not None and reply.length > limit)):
                        raise FetchError('unsupported', 200)
                    length = reply.length
                    data = reply.read(limit+1)
                    if length is not None and len(data) != length:
                        raise FetchError('http', 200)
                    _remaining(deadline)
                    return reply.status, reply.headers.get_content_type(), data
            finally:
                timer.cancel()


def _allowed(data, target):
    # Conservative robots policy. Any matching prohibition wins, including
    # wildcard paths and decoded spellings. Skip sites requesting delays.
    if not data or len(data) > ROBOTS_BYTES:
        return False
    applies = False
    saw_agent = False
    grouped = False
    variants = {target, unquote(target), unquote(target.split('?')[0])}
    for raw in data.decode('utf-8-sig').splitlines():
        line = raw.partition('#')[0].strip()
        if not line:
            continue
        key, colon, value = line.partition(':')
        key, value = key.strip().lower(), value.strip()
        if not colon:
            return False
        if key == 'user-agent':
            if not value:
                return False
            applies = (grouped and applies) or value == '*' or value.lower() in AGENT.lower()
            saw_agent = True
        grouped = key == 'user-agent' or (grouped and key not in ('disallow','allow','crawl-delay','request-rate'))
        if key in ('disallow','crawl-delay','request-rate') and value:
            if not saw_agent:
                return False
            if applies:
                if key != 'disallow':
                    return False
                pattern = value.removesuffix('$')
                for path in (pattern, unquote(pattern)):
                    glob = path.replace('[','[[]').replace('?','[?]') + ('' if value.endswith('$') else '*')
                    if any(fnmatch.fnmatchcase(v,glob) for v in variants):
                        return False
    return saw_agent


def _checked_target(feed_key, url):
    if (not isinstance(url,str) or not url.isascii() or len(url)>8192
            or re.search(r'[\x00-\x20\x7f\\]|%(?![0-9a-fA-F]{2})',url)):
        raise FetchError('permission')
    u = urlsplit(url)
    host = u.hostname
    decoded = unquote(u.path,errors='strict')
    if (u.scheme != 'https' or host not in HOSTS.get(feed_key, ())
            or u.netloc.lower() not in (host,host+':443')
            or re.search(r'[\x00-\x1f\x7f\\%]|//|(?:^|/)\.{1,2}(?:/|$)',decoded)
            or any(re.search('token|secret|signature|password|auth|api.?key|^key$|^sig$',k,re.I)
                   for k,_ in parse_qsl(u.query,keep_blank_values=True))):
        raise FetchError('permission')
    target = (u.path or '/') + ('?'+u.query if u.query else '')
    return host, target


def _destination(feed_key, host, target, location):
    # Accept only unambiguous absolute HTTPS or root-relative paths.
    # Drop only simple publisher campaign parameters before validating the URL.
    if (feed_key == 'deepmind' and host == 'deepmind.google' and location
            and location.startswith('https://blog.google/innovation-and-ai/')
            and '?' in location and len(location) <= 8192):
        path, query = location.split('?', 1)
        if all(re.fullmatch(r'utm_(source|medium|campaign|content|term)=[A-Za-z0-9._~-]*', part)
               for part in query.split('&')):
            location = path
    if (feed_key == 'us-bills' or not location or location.startswith('//')
            or not re.fullmatch(r'[A-Za-z0-9._~:/-]+', location)):
        raise FetchError('permission')
    if location.startswith('/'):
        location = 'https://' + host + location
    key = feed_key
    if (feed_key == 'deepmind' and host == 'deepmind.google'
            and location.startswith('https://blog.google/innovation-and-ai/')):
        key = 'google-ai'
    new_host, new_target = _checked_target(key, location)
    if (key == feed_key and host != new_host) or (host, target) == (new_host, new_target):
        raise FetchError('permission')
    return new_host, new_target


def fetch_article(feed_key, url, *, permitted=False, trace=None, before_redirect=None):
    """Return only permitted HTML bytes. Callers must verify publisher rights."""
    if trace is None:
        trace = {}
    trace.update(stage='preflight', note='Permission or URL check')
    if permitted is not True:
        raise FetchError('permission')
    deadline = time.monotonic()+TIMEOUT
    try:
        host, target = _checked_target(feed_key, url)
        for hop in range(2):
            trace.update(stage='dns', note='DNS or public address check')
            address = _resolve(host,deadline)
            trace.update(stage='robots', note='Robots check unavailable')
            status,mime,data = _request(host,address,'/robots.txt',ROBOTS_BYTES,deadline)
            if status == 200:
                trace['note'] = 'Robots file format' if mime != 'text/plain' else 'Robots rules or unsupported directives'
            if status != 200 or mime != 'text/plain' or not _allowed(data,target):
                raise FetchError('permission',status)
            _remaining(deadline)
            trace.update(stage='article', note='Article transfer failed or unsupported response')
            reply = _request(host,address,target,MAX_BYTES,deadline)
            if not isinstance(reply, _Redirect):
                status, mime, data = reply
                break
            trace['note'] = 'Redirect not followed'
            if hop:
                raise FetchError('http', reply.status)
            try:
                host, target = _destination(feed_key, host, target, reply.location)
            except (FetchError, ValueError):
                raise FetchError('permission', reply.status) from None
            trace.update(redirect_host=host, redirect_status=reply.status)
            if before_redirect:
                before_redirect(host)
            _remaining(deadline)
        if status != 200:
            trace['note'] = 'Redirect not followed' if 300 <= status < 400 else 'Article HTTP response'
            reason = {401:'permission',402:'paywall',403:'permission',451:'permission'}.get(status,'http')
            raise FetchError(reason,status)
        if mime not in ('text/html','application/xhtml+xml') or len(data)>MAX_BYTES:
            trace['note'] = 'Unsupported media type or size'
            raise FetchError('unsupported',status)
        if not data.strip() or b'\0' in data:
            raise FetchError('parse',status)
        return data
    except (TimeoutError,queue.Empty):
        raise FetchError('timeout') from None
    except (OSError,http.client.HTTPException):
        raise FetchError('timeout' if time.monotonic()>=deadline else 'http') from None
    except ValueError:
        raise FetchError('permission') from None
