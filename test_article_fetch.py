"""Offline checks only. No DNS, publisher requests or tokens."""
import socket
import unittest
from unittest.mock import patch

import article_fetch as f

URL='https://www.wired.com/story/ai/'
ALLOW=(200,'text/plain',b'User-agent: *\nDisallow: /admin')
PAGE=(200,'text/html',b'<html>News</html>')


def answer(ip):
    return (socket.AF_INET,socket.SOCK_STREAM,6,'',(ip,443))


class FetchTests(unittest.TestCase):
    def setUp(self):
        self.resolve=self.enterContext(patch.object(socket,'getaddrinfo',return_value=[answer('8.8.8.8')]))
        self.request=self.enterContext(patch.object(f,'_request'))

    def blocked(self,reason,url=URL):
        with self.assertRaises(f.FetchError) as caught:
            f.fetch_article('wired',url,permitted=True)
        self.assertEqual(caught.exception.reason,reason)
        return caught.exception.http_status

    def test_no_permission(self):
        for flag in (False,1,'yes'):
            with self.assertRaises(f.FetchError):
                f.fetch_article('wired',URL,permitted=flag)
        self.resolve.assert_not_called()

    def test_urls(self):
        for value in ('http://www.wired.com','https://www.wired.com:80','https://secret@www.wired.com',
                      'https://www.wired.com.bad','https://www.wired.com\\@bad','https://www.wired.com\r',
                      URL+'?access_token=test',URL+'%2e%2e/private',URL+'%252e'):
            self.blocked('permission',value)
        self.resolve.assert_not_called()

    def test_pin_same_address(self):
        self.request.side_effect=[ALLOW,PAGE]
        self.assertEqual(f.fetch_article('wired',URL+'#fragment',permitted=True),PAGE[2])
        self.resolve.assert_called_once()
        self.assertEqual([(c.args[0],str(c.args[1]),c.args[2]) for c in self.request.call_args_list],
                         [('www.wired.com','8.8.8.8',p) for p in ('/robots.txt','/story/ai/')])

    def test_mixed_private_address(self):
        for ip in ['127.0.0.1','169.254.169.254','10.0.0.1','::1','::ffff:127.0.0.1','fc00::1','224.0.0.2']:
            self.resolve.return_value=[answer('8.8.8.8'),answer(ip)]
            self.blocked('permission')
        self.request.assert_not_called()

    def test_robots(self):
        for reply in [(404,'text/plain',b''),(200,'text/html',b'<html/>'),
                      (200,'text/plain',b'User-agent: *\nDisallow: /*/ai/'),
                      (200,'text/plain',b'User-agent: *\nUser-agent: Other\nDisallow: /story/')]:
            self.request.return_value=reply
            self.blocked('permission','https://www.wired.com/%73tory/ai/')
        self.assertEqual(self.request.call_count,4)

    def test_unavailable_articles(self):
        for response,reason in [((302,'',b''),'http'),((402,'',b''),'paywall'),
                                ((403,'',b''),'permission'),((200,'application/pdf',b'PDF'),'unsupported'),
                                ((200,'text/html',b'a'*(f.MAX_BYTES+1)),'unsupported'),
                                ((200,'text/html',b''),'parse')]:
            self.request.side_effect=[ALLOW,response]
            self.assertEqual(self.blocked(reason),response[0])
            self.assertEqual(self.request.call_args.args[2],'/story/ai/')

    def test_sanitized(self):
        self.request.side_effect=TimeoutError('private')
        self.assertIsNone(self.blocked('timeout'))
        self.request.side_effect=OSError('private')
        self.assertIsNone(self.blocked('http'))
