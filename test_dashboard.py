"""HTTP integration checks. Run python3 -m unittest -v test_dashboard in the project root.

Every connection goes directly to an ephemeral IPv4 loopback port. No browser,
game files, external addresses, proxy configuration or extra packages are used.
"""
import http.client
import json
import re
import threading
import unittest
from pathlib import Path

import sandbox


class DashboardHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if sandbox.HOST != '127.0.0.1':
            raise AssertionError('Dashboard must bind to IPv4 loopback only')
        template = Path(sandbox.__file__).with_name('sandbox.html').read_text(encoding='utf-8')
        cls.server = sandbox.ThreadingHTTPServer(('127.0.0.1', 0), sandbox._handler(template))
        cls.addClassCleanup(cls.server.server_close)
        cls.origin = 'http://127.0.0.1:%d' % cls.server.server_port
        thread = threading.Thread(target=cls.server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join, 5)
        cls.addClassCleanup(cls.server.shutdown)

    def request(self, path, body=None, headers=None, expected=200):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=10)
        try:
            conn.request('GET' if body is None else 'POST', path, body, headers or {})
            response = conn.getresponse()
            raw = response.read()
            self.assertEqual(response.status, expected, (path, raw[:160]))
            self.assertEqual(response.getheader('Cache-Control'), 'no-store')
            self.assertIsNone(response.getheader('Access-Control-Allow-Origin'))
            if response.headers.get_content_type() == 'text/html':
                self.assertEqual(expected, 200)
                return raw.decode('utf-8'), response.headers
            self.assertEqual(response.headers.get_content_type(), 'application/json')
            data = json.loads(raw)
            if expected >= 400:
                self.assertIsInstance(data['error'], str)
                self.assertTrue(data['error'])
            return data
        finally:
            conn.close()

    def page_nonce(self, path):
        page, headers = self.request(path)
        self.assertNotIn('__NONCE__', page)
        match = re.search(r'<script\b[^>]*\bnonce="([a-zA-Z0-9_-]+)"', page)
        self.assertIsNotNone(match)
        nonce = match.group(1)
        self.assertGreaterEqual(len(nonce), 24)
        self.assertIn('nonce="' + nonce + '"', page.split('</style>', 1)[0])
        policy = headers['Content-Security-Policy']
        for kind in ('style-src', 'script-src'):
            self.assertIn(kind+" 'nonce-"+nonce+"'", policy)
        self.assertIn("connect-src 'self'", policy)
        self.assertIn("frame-ancestors 'none'", policy)
        self.assertIn('X-Ice-Lab', page)
        self.assertIn('/squad/run' if path == '/squad' else '/run', page)
        return nonce

    def post(self, path, obj, expected=200, **changes):
        headers = {'Origin': self.origin, 'Content-Type': 'application/json',
                   'Sec-Fetch-Site': 'same-origin',
                   'X-Ice-Lab': self.page_nonce('/squad' if path == '/squad/run' else '/')}
        headers.update(changes)
        body = obj if isinstance(obj, bytes) else json.dumps(obj).encode('utf-8')
        return self.request(path, body, {k:v for k,v in headers.items() if v is not None},
                            expected)

    @staticmethod
    def boss():
        return dict(wave=1000, seed=53, count=2, limit=450, budget=0, proximity=100,
                    build=dict(transfer=0, soul_split=2, timeless=8, bash=5, earthquake=8))

    def test_both_pages_and_catalog(self):
        self.page_nonce('/')
        self.page_nonce('/squad')
        data = self.request('/catalog')
        self.assertEqual(len(data['units']), 155)
        self.assertEqual(len({u['id'] for u in data['units']}), 155)
        self.assertTrue({'transfer','soul_split'} <= set(data['modeled_marks']))
        self.assertTrue({'baseline','volley'} <= set(data['presets']))
        self.assertEqual(set(data['scenarios']), {'boss','judgment','pack','swarm','ranged'})
        self.assertEqual(data['bounds']['count'], [1,20])
        self.request('/sandbox.py', expected=404)
        self.request('/catalog', headers={'Host':'localhost'}, expected=403)

    def test_public_replay_and_no_fallback(self):
        page,_=self.request('/engine')
        self.assertNotIn('__NONCE__',page)
        self.assertIn('/engine/sample',page)
        data=self.request('/engine/catalog')
        self.assertIs(data['available'],False)
        self.assertNotIn('saved',data)
        self.assertEqual('custom',self.request('/engine/sample')['runtime']['source'])
        self.post('/engine/run',{'saved':True},409)

    def test_boss_clear_and_censored_control(self):
        config = self.boss()
        run = self.post('/run', config)
        self.assertEqual(run['config'], config)
        self.assertEqual(run['base']['stats']['cleared'], 2)
        self.assertEqual(run['candidate']['stats']['censored'], 2)
        self.assertEqual(run['paired_count'], 0)
        self.assertIsNone(run['mean_paired_delta'])
        self.assertEqual(run['candidate']['trace'][-1][0], 450)
        self.assertEqual([r['seed'] for r in run['base']['rows']], [53,54])

    def test_squad_custom_team_and_same_seed_repeat(self):
        data = self.request('/catalog')
        team = data['presets']['baseline']['team'][:2]
        team[0].update(level=120, x=350, y=200, marks={'transfer':3})
        config = dict(a=team, b='volley', mode='pack', seed=7, count=2, limit=12,
                      enemies=3, hp=4000, atk=50, spawn=0.3, range=80)
        run = self.post('/squad/run', config)
        self.assertEqual(run['config']['a'], team)
        self.assertEqual(run['config']['b'], data['presets']['volley']['team'])
        for key in ('a','b'):
            arm = run[key]
            self.assertEqual(arm['wins']+arm['losses']+arm['timeouts'], 2)
            self.assertEqual([r['seed'] for r in arm['rows']], [7,8])
            self.assertTrue(arm['traces'])
            self.assertTrue(all(len(row)==4 and 0 <= row[3] <= 1 for row in arm['traces']))
        self.assertEqual(run, self.post('/squad/run', config))

    def test_invalid_simulation_settings(self):
        boss = self.boss()
        for override in ({'seed':True}, {'count':33}, {'limit':0}, {'wave':1001},
                         {'build':dict(boss['build'], bash=6)}, {'unknown':1}):
            with self.subTest(boss=override):
                self.post('/run', dict(boss, **override), 400)
        for cfg in ({'a':[]}, {'a':'missing'}, {'count':21}, {'mode':'boss','enemies':2},
                    {'b':[{'id':'A50a3','x':395}]}, {'a':[{'id':'A50a3','level':0}]},
                    {'a':[{'id':'A50a3','marks':{'transfer':6}}]}):
            with self.subTest(squad=cfg):
                self.post('/squad/run', cfg, 400)

    def test_origin_host_and_nonce_required(self):
        # The alternate origin below is only a header value on a loopback connection.
        for path, payload in [('/run',self.boss()),('/squad/run',{'count':1})]:
            for change in ({'Origin':'https://foreign.invalid'}, {'Origin':None},
                           {'Host':'localhost'}, {'Sec-Fetch-Site':'cross-site'},
                           {'X-Ice-Lab':None}, {'X-Ice-Lab':'wrong'}):
                with self.subTest(path=path, headers=change):
                    self.post(path, payload, 403, **change)

    def test_malformed_requests(self):
        for path, limit in [('/run',4096),('/squad/run',32768)]:
            with self.subTest(path=path):
                self.post(path, b'{}', 415, **{'Content-Type':'text/plain'})
                self.post(path, b'{' + b' ' * (limit-1) + b'}', 413)
                for raw in (b'{', b'\xff', b'[]', b'{"seed":1,"seed":2}', b'{"hp":NaN}'):
                    self.post(path, raw, 400)
        self.post('/unknown', {}, 404)


if __name__ == '__main__':
    unittest.main()
