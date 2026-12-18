"""Memory-only redirect checks, including real HTTP header parsing."""
from io import BytesIO
import unittest
from unittest.mock import Mock, patch

import article_fetch as f
from test_article_safety import address, PUBLIC

ROBOTS = b'HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\n\r\nUser-agent: *\nDisallow: /stop'
PAGE = b'HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\nbody'
URL = 'https://openai.com/index/test'
BLOG = 'https://blog.google/innovation-and-ai/research/test/'


def redirect(location):
    return ('HTTP/1.1 308 Redirect\r\nLocation: '+location+'\r\n\r\n').encode()


class RedirectTests(unittest.TestCase):
    def setUp(self):
        self.dns = self.enterContext(patch('socket.getaddrinfo', return_value=[address(PUBLIC)]))
        self.enterContext(patch('socket.socket'))
        ctx = self.enterContext(patch('ssl.create_default_context')).return_value
        self.tls = ctx.wrap_socket.return_value.__enter__.return_value
        self.callback = Mock()
        self.trace = {}

    def fetch(self, *answers, key='openai-news', url=URL):
        self.tls.makefile.side_effect = list(map(BytesIO, answers))
        self.tls.sendall.reset_mock()
        return f.fetch_article(key, url, permitted=True, trace=self.trace, before_redirect=self.callback)

    def test_same_host(self):
        self.assertEqual(self.fetch(ROBOTS, redirect('/index/test/'), ROBOTS, PAGE), b'body')
        self.callback.assert_called_once_with('openai.com')
        self.assertEqual(self.dns.call_count, 2)
        self.assertEqual([c.args[0].split()[1] for c in self.tls.sendall.call_args_list],
                         [b'/robots.txt', b'/index/test', b'/robots.txt', b'/index/test/'])
        self.assertEqual(self.trace['redirect_status'], 308)

    def test_explicit_publisher_pair(self):
        self.assertEqual(self.fetch(ROBOTS, redirect(BLOG), ROBOTS, PAGE, key='deepmind',
                                    url='https://deepmind.google/blog/test/'), b'body')
        self.assertEqual(self.trace['redirect_host'], 'blog.google')
        self.assertEqual([c.args[0] for c in self.dns.call_args_list], ['deepmind.google','blog.google'])
        with self.assertRaises(f.FetchError):
            self.fetch(ROBOTS, redirect('https://blog.google/unrelated/'), key='deepmind',
                       url='https://deepmind.google/blog/test/')

    def test_no_unapproved_destination(self):
        for location in ('//openai.com/x', 'http://openai.com/x', 'https://openai.com:80/x',
                         BLOG, '/x?token=bad', URL, '/foo/../bar', '/%2e%2e/x', '/x\\y',
                         '/x\r\nLocation: /other', 'https://user@openai.com/x', '/x#fragment'):
            with self.subTest(location=location), self.assertRaises(f.FetchError):
                self.fetch(ROBOTS, redirect(location))
            self.assertEqual(self.tls.sendall.call_count, 2)
        with self.assertRaises(f.FetchError):
            self.fetch(ROBOTS, redirect('/other'), key='us-bills', url='https://www.govinfo.gov/test')
        self.callback.assert_not_called()

    def test_destination_checks(self):
        with self.assertRaises(f.FetchError):
            self.fetch(ROBOTS, redirect('/stop'), ROBOTS)
        self.assertEqual(self.trace['stage'], 'robots')
        with self.assertRaises(f.FetchError):
            self.fetch(ROBOTS, redirect('/good'), ROBOTS, redirect('/again'))
        with self.assertRaises(f.FetchError):
            self.fetch(redirect('/robots2'))
        self.dns.side_effect = [[address(PUBLIC)], [address('127.0.0.1')]]
        with self.assertRaises(f.FetchError):
            self.fetch(ROBOTS, redirect('/good'))
        self.assertEqual(self.tls.sendall.call_count, 2)

    def test_paused_host(self):
        self.callback.side_effect = f.FetchError('permission')
        with self.assertRaises(f.FetchError):
            self.fetch(ROBOTS, redirect('/good'))
        self.assertEqual(self.dns.call_count, 1)

    def test_campaign_parameters_are_removed_only_on_reviewed_pair(self):
        url = BLOG + '?utm_source=deepmind.google&utm_medium=referral&utm_content='
        dest = f._destination('deepmind', 'deepmind.google', '/blog/x', url)
        self.assertEqual(dest, ('blog.google', '/innovation-and-ai/research/test/'))
        for suffix in ('&token=key', '#frag', '&utm_other=1', '&utm_medium=%20'):
            with self.assertRaises(f.FetchError):
                f._destination('deepmind', 'deepmind.google', '/blog/x', url + suffix)
