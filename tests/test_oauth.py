import base64
import hashlib
from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit, urlencode
from urllib.request import build_opener, ProxyHandler
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/hokio"))
import server


class Consent(unittest.TestCase):
    def test_pkce_real_loopback_with_simulated_browser_and_issuer(self):
        results = []
        clients = []
        query = {}

        def browser(url):
            self.assertEqual(url.split('?')[0], 'https://hokio.dev/oauth/authorize')
            query.update(parse_qs(urlsplit(url).query))
            self.assertEqual(query["resource"], [server.RESOURCE])
            self.assertTrue(all(s.endswith(':read') for s in query['scope'][0].split()))
            self.assertEqual(query["redirect_uri"], [server.CALLBACK])

            def request():
                opener = build_opener(ProxyHandler({}))
                for state in ['wrong', query['state'][0]]:
                    params = urlencode({'state': state, 'code': 'fixture', 'iss': server.SITE})
                    try:
                        with opener.open(server.CALLBACK + '?' + params, timeout=4) as response:
                            results.append(response.status)
                    except HTTPError as e:
                        results.append(e.code)
                        e.close()
            clients.append(threading.Thread(target=request, daemon=True))
            clients[-1].start()
            return True

        def exchange(url, data, headers):
            self.assertEqual(url, 'https://hokio.dev/oauth/token')
            fields = parse_qs(data.decode())
            self.assertEqual(fields['code'], ['fixture'])
            digest = hashlib.sha256(fields['code_verifier'][0].encode()).digest()
            self.assertEqual(base64.urlsafe_b64encode(digest).decode().rstrip('='),
                             query['code_challenge'][0])
            return {"access_token": "only-a-fixture", "expires_in": 60}

        with patch.object(server.webbrowser, 'open', browser), patch.object(server, 'post', exchange):
            token, _ = server.authorize()
        clients[0].join(timeout=5)
        self.assertEqual(results, [400, 200])
        self.assertEqual(token, 'only-a-fixture')
