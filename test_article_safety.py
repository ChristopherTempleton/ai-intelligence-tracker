"""Offline adversarial fixtures for the isolated article reader."""
from io import BytesIO
import socket
import unittest
from unittest.mock import patch

import article_fetch as fetch
from article_clean import CleanError, clean_article


SOURCE = 'openai-news'
URL = 'https://openai.com/index/sample/'
ALLOW = (200, 'text/plain', b'User-agent: *\nAllow: /\n')
ARTICLE = (200, 'text/html', b'<article>Example</article>')
PUBLIC = '93.184.216.34'


def address(ip):
    if ':' in ip:
        return (socket.AF_INET6, socket.SOCK_STREAM, 6, '', (ip, 443, 0, 0))
    return (socket.AF_INET, socket.SOCK_STREAM, 6, '', (ip, 443))


class TransportSafety(unittest.TestCase):
    """Exercise the actual HTTP parser over memory streams without opening sockets."""
    def setUp(self):
        self.enterContext(patch('socket.getaddrinfo', return_value=[address(PUBLIC)]))
        self.raw = self.enterContext(patch('socket.socket')).return_value.__enter__.return_value
        self.ctx = self.enterContext(patch('ssl.create_default_context')).return_value
        self.tls = self.ctx.wrap_socket.return_value.__enter__.return_value

    def respond(self, headers):
        self.tls.makefile.side_effect = [
            BytesIO(b'HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\n\r\n' + ALLOW[2]),
            BytesIO(b'HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n' + headers + b'\r\n\r\nbody')]

    def test_pinned_ip_and_tls_hostname_for_both_requests(self):
        self.respond(b'Content-Length: 4')
        self.assertEqual(fetch.fetch_article(SOURCE, URL, permitted=True), b'body')
        self.assertEqual([c.args[0] for c in self.raw.connect.call_args_list], [(PUBLIC, 443)] * 2)
        self.assertEqual([c.kwargs['server_hostname'] for c in self.ctx.wrap_socket.call_args_list],
                         ['openai.com'] * 2)
        requests = [c.args[0] for c in self.tls.sendall.call_args_list]
        self.assertEqual([request.split()[1] for request in requests], [b'/robots.txt', b'/index/sample/'])
        for request in requests:
            self.assertIn(b'Host: openai.com\r\n', request)
            self.assertNotIn(b'cookie:', request.lower())
            self.assertNotIn(b'authorization:', request.lower())

    def test_compressed_truncated_or_oversized_response_rejected(self):
        for headers in (b'Content-Length: 9', b'Content-Encoding: gzip',
                        b'Content-Length: 99999999', b'Transfer-Encoding: gzip'):
            with self.subTest(headers=headers), self.assertRaises(fetch.FetchError):
                self.respond(headers)
                fetch.fetch_article(SOURCE, URL, permitted=True)


class FetchSafety(unittest.TestCase):
    def setUp(self):
        # Block real transport even if the fetcher's internal call path changes.
        self.enterContext(patch('socket.socket', side_effect=AssertionError('unexpected socket')))
        self.dns = self.enterContext(patch('socket.getaddrinfo', return_value=[address(PUBLIC)]))
        self.request = self.enterContext(patch.object(fetch, '_request'))

    def test_explicit_opt_in_before_dns(self):
        for kwargs in ({}, {'permitted': False}, {'permitted': 1}, {'permitted': 'yes'}):
            with self.subTest(kwargs=kwargs), self.assertRaises(fetch.FetchError) as caught:
                fetch.fetch_article(SOURCE, URL, **kwargs)
            self.assertEqual(caught.exception.reason, 'permission')
        self.dns.assert_not_called()
        self.request.assert_not_called()

    def test_bad_origin_or_ambiguous_url_never_reaches_dns(self):
        for key, url in (
            ('unknown', URL), ('techcrunch', URL), (SOURCE, 'http://openai.com/index/'),
            (SOURCE, 'https://openai.com.example.org/'), (SOURCE, 'https://openai.com@localhost/'),
            (SOURCE, 'https://user:private@openai.com/'), (SOURCE, 'https://openai.com:8080/'),
            (SOURCE, 'https://[::1]/'), (SOURCE, 'https://[broken/'),
            (SOURCE, URL + '\r\nHost: bad'), (SOURCE, URL + 'a\\b'),
            (SOURCE, URL + '?access_token=private'),
        ):
            with self.subTest(url=url, key=key):
                with self.assertRaises(fetch.FetchError) as caught:
                    fetch.fetch_article(key, url, permitted=True)
                self.assertNotIn('private', str(caught.exception))
        self.dns.assert_not_called()
        self.request.assert_not_called()

    def test_one_nonpublic_dns_answer_rejects_entire_set(self):
        for ip in ('127.0.0.1', '169.254.169.254', '10.1.2.3', '100.64.0.1', '::1',
                   'fc00::1', 'fe80::1', '::ffff:127.0.0.1', '224.0.0.1'):
            self.dns.return_value = [address(PUBLIC), address(ip)]
            with self.subTest(ip=ip), self.assertRaises(fetch.FetchError):
                fetch.fetch_article(SOURCE, URL, permitted=True)
        self.request.assert_not_called()

    def test_robots_denial_and_failure_stop_before_article(self):
        for reply in ((200, 'text/plain', b'User-agent: *\nDisallow: /index/\n'),
                      (200, 'text/html', b'<html>Check your browser</html>'),
                      (301, 'text/plain', b''), (403, 'text/plain', b''),
                      (429, 'text/plain', b''), (503, 'text/plain', b'')):
            with self.subTest(reply=reply):
                self.request.reset_mock()
                self.request.return_value = reply
                with self.assertRaises(fetch.FetchError):
                    fetch.fetch_article(SOURCE, URL, permitted=True)
                self.request.assert_called_once()

    def test_robots_multiple_agents_and_encoded_restrictions(self):
        for policy in (b'User-agent: *\nUser-agent: Other\nDisallow: /',
                       b'User-agent: *\nDisallow: /%69ndex/',
                       b'User-agent: *\nDisallow: /*/sample/$',
                       b'User-agent: *\nCrawl-delay: 20',
                       b'User-agent: *\nDisallow: /\xff'):
            with self.subTest(policy=policy):
                self.request.reset_mock()
                self.request.return_value = (200, 'text/plain', policy)
                with self.assertRaises(fetch.FetchError):
                    fetch.fetch_article(SOURCE, URL, permitted=True)
                self.request.assert_called_once()

    def test_untrusted_response_metadata_and_body(self):
        for reply in ((200, 'application/pdf', b'opaque'), (200, 'text/html', b''),
                      (200, 'text/html', b'body\x00'), (200, 'text/html', b'a' * (fetch.MAX_BYTES + 1)),
                      (999, 'text/html', b'')):
            with self.subTest(status=reply[0], mime=reply[1], length=len(reply[2])):
                self.request.side_effect = [ALLOW, reply]
                with self.assertRaises(fetch.FetchError) as caught:
                    fetch.fetch_article(SOURCE, URL, permitted=True)
                code = caught.exception.http_status
                self.assertTrue(code is None or 100 <= code <= 599)

    def test_timeout_does_not_echo_transport_detail(self):
        self.request.side_effect = [ALLOW, TimeoutError('private detail')]
        with self.assertRaises(fetch.FetchError) as caught:
            fetch.fetch_article(SOURCE, URL, permitted=True)
        self.assertEqual(caught.exception.reason, 'timeout')
        self.assertNotIn('private detail', str(caught.exception))

    def test_no_article_redirect_or_partial_content(self):
        for status in (206, 301, 302, 307, 308, 401, 403, 429, 500):
            with self.subTest(status=status):
                self.request.reset_mock()
                self.request.side_effect = [ALLOW, (status, 'text/html', b'private response')]
                with self.assertRaises(fetch.FetchError) as caught:
                    fetch.fetch_article(SOURCE, URL, permitted=True)
                self.assertNotIn('private response', str(caught.exception))
                self.assertEqual(self.request.call_count, 2)


PARAGRAPHS = (
    'The committee reviewed the evidence &amp; questioned the researchers about how they '
    'measured accuracy across several different collections of documents before the hearing.',
    'Independent reviewers compared the findings with published results and concluded that '
    'the original report had left important questions unanswered about the scope of the audit.',
)


def page(extra=''):
    return ('<html><body><article><p>' + PARAGRAPHS[0] + '</p>' + extra +
            '<p>' + PARAGRAPHS[1] + '</p></article></body></html>').encode()


class CleanSafety(unittest.TestCase):
    def test_non_article_material_never_becomes_evidence(self):
        data = page('<!-- decoy --><script>decoy</script><style>decoy</style>'
                    '<nav><p>decoy</p></nav><aside><p>decoy</p></aside>'
                    '<div hidden><p>decoy</p></div><noscript><p>decoy</p></noscript>')
        text = clean_article(data)
        self.assertNotIn('decoy', text)
        self.assertEqual(' '.join(text.split()), ' '.join(PARAGRAPHS).replace('&amp;', '&'))

    def test_not_enough_article_text(self):
        for data in (b'', b'\x00\xff', b'<article><p>News</p></article>',
                     b'<html><script>' + page() + b'</script></html>',
                     b'<html><nav>' + page() + b'</nav></html>',
                     page().replace(b'<p>', b'<p><a href="/">').replace(b'</p>', b'</a></p>')):
            with self.subTest(data=data[:30]), self.assertRaises(CleanError):
                clean_article(data)

    def test_wrong_article_and_collection_rejected(self):
        for data in (page('<h1>Completely unrelated report</h1>'),
                     b'<title>Automated document review audit</title>' + page('<h1>Other news</h1>'),
                     page('<h1>Automated document review audit</h1>') + page()):
            with self.assertRaises(CleanError):
                clean_article(data, expected_title='Automated document review audit')

    def test_blocked_page_with_plausible_paragraphs(self):
        for prompt in ('Subscribe to continue reading', 'Verify you are human'):
            with self.subTest(prompt=prompt):
                with self.assertRaises(CleanError) as caught:
                    clean_article(page('<div>' + prompt + '</div>'))
                self.assertIn(caught.exception.reason, ('paywall', 'unsupported', 'parse'))


if __name__ == '__main__':
    unittest.main()
