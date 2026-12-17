"""Local comparison UI for the squad and boss simulators."""
import argparse
import json
import secrets
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from statistics import mean
from threading import Lock

from env import Build, CAP, DT, HP, IceEnv
from experiments import catalog, parse, squad_trial

HOST = '127.0.0.1'
FIELDS = {'wave', 'limit', 'seed', 'count', 'proximity', 'budget', 'build'}


def _int(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'Expected an integer from {low} to {high}.')
    return value


def _config(obj):
    if type(obj) is not dict or set(obj) != FIELDS:
        raise ValueError('Expected a complete set of experiment parameters.')
    if type(obj['wave']) is not int or obj['wave'] not in HP:
        raise ValueError('Unsupported wave.')
    _int(obj['count'], 1, 32)
    _int(obj['seed'], 0, 2147483648 - obj['count'])
    _int(obj['limit'], 1, 1200)
    _int(obj['budget'], 0, 1200)
    _int(obj['proximity'], 0, 100)
    choices = obj['build']
    if type(choices) is not dict or set(choices) != set(asdict(Build())):
        raise ValueError('Invalid imprint selection.')
    for n in choices.values():
        _int(n, 0, 8)
    if choices['bash'] + choices['soul_split'] > 7:
        raise ValueError('Soul Split and Bash can occupy at most seven final slots.')
    return Build(**choices)


def _arm(cfg, build):
    env = IceEnv(wave=cfg['wave'], limit=cfg['limit'], proximity=cfg['proximity']/100,
                 exposure_budget=cfg['budget'] or None)
    trace, rows = [], []
    for i in range(cfg['count']):
        seed = cfg['seed'] + i
        obs, done = env.reset(seed), False
        if i == 0:
            trace.append([0, 1, 0])
        while not done:
            obs, reward, done = env.step(build if obs['status'] == 'choose' else None)
            if i == 0:
                trace.append([obs['seconds'], obs['hp_fraction'], round(obs['exposed_seconds'], 6)])
        rows.append(dict(seed=seed, reward=reward, **{k:obs[k] for k in (
            'seconds', 'status', 'hp_fraction', 'exposed_seconds', 'near_seconds')}))
    clears = [r['seconds'] for r in rows if r['status'] == 'clear']
    stats = dict(cleared=len(clears), mean_clear_seconds=mean(clears) if clears else None,
                 censored=sum(r['status']=='censored' for r in rows),
                 stress_stop=sum(r['status']=='stress_stop' for r in rows),
                 mean_progress=mean(1-r['hp_fraction'] for r in rows),
                 mean_exposure=mean(r['exposed_seconds'] for r in rows),
                 mean_near=mean(r['near_seconds'] for r in rows))
    return dict(build=asdict(build), lineup=build.lineup(), stats=stats, rows=rows, trace=trace)


def compare(cfg):
    build = _config(cfg)
    base = _arm(cfg, Build())
    candidate = _arm(cfg, build)
    pairs = [y['seconds'] - x['seconds'] for x,y in zip(base['rows'], candidate['rows'])
             if x['status'] == y['status'] == 'clear']
    return dict(model='IceEnv / fixed stage 6 / LV1000', config=cfg,
                step_seconds=DT, cap_seconds=CAP, trace_seed=cfg['seed'],
                trace_columns=['seconds', 'hp_fraction', 'exposed_seconds'],
                base=base, candidate=candidate, paired_count=len(pairs),
                mean_paired_delta=mean(pairs) if pairs else None)


def _handler(template, adapter=None):
    nonce = secrets.token_urlsafe(24)
    page = template.replace('__NONCE__', nonce).encode('utf-8')
    squad_html = Path(__file__).with_name('squad.html').read_text(encoding='utf-8')
    pages = {'/': page, '/squad': squad_html.replace('__NONCE__', nonce).encode('utf-8')}
    options = json.dumps(catalog(), allow_nan=False).encode('utf-8')
    engine_html = Path(__file__).with_name('engine.html').read_text(encoding='utf-8')
    pages['/engine'] = engine_html.replace('__NONCE__', nonce).encode('utf-8')
    engine_options = json.dumps(adapter.catalog if adapter else dict(catalog(), available=False)).encode('utf-8')
    sample = (Path(__file__).parent/'data'/'battle.json').read_bytes()
    busy = Lock()

    class Handler(BaseHTTPRequestHandler):
        timeout = 10
        server_version = 'IceEnv'
        sys_version = ''

        def log_message(self, *args):
            pass

        def send_error(self, code, message=None, explain=None):
            self._error(code, 'Unsupported request.')

        def _reply(self, status, data, mime='application/json'):
            self.close_connection = True
            self.send_response(status)
            self.send_header('Content-Type', mime + '; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Connection', 'close')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
            self.send_header('Cross-Origin-Opener-Policy', 'same-origin')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options', 'DENY')
            self.send_header('Content-Security-Policy',
                f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; "
                "connect-src 'self'; img-src data:; frame-ancestors 'none'; "
                "base-uri 'none'; form-action 'none'")
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(data)

        def _error(self, status, msg):
            self._reply(status, json.dumps({'error':msg}).encode('utf-8'))

        def _only(self, key, value):
            return self.headers.get_all(key, []) == [value]

        def _host(self):
            return f'{HOST}:{self.server.server_port}'

        def do_GET(self):
            if not self._only('Host', self._host()):
                return self._error(403, 'Local requests only.')
            if self.path == '/engine/catalog':
                return self._reply(200, engine_options)
            if self.path == '/engine/sample':
                return self._reply(200, sample)
            if self.path == '/catalog':
                return self._reply(200, options)
            if self.path not in pages:
                return self._error(404, 'Page not found.')
            self._reply(200, pages[self.path], 'text/html')

        def do_POST(self):
            if self.path=='/engine/run' and adapter is None:
                return self._error(409, 'A local adapter is required. No simulation was run.')
            if self.path not in ('/run', '/squad/run', '/engine/run'):
                return self._error(404, 'Unknown endpoint.')
            if (not self._only('Host', self._host())
                    or not self._only('Origin', 'http://'+self._host())
                    or not self._only('X-Ice-Lab',nonce)
                    or self.headers.get_all('Sec-Fetch-Site',[]) not in ([],['same-origin'])):
                return self._error(403, 'Refresh the local page and try again.')
            if ('Transfer-Encoding' in self.headers or 'Content-Encoding' in self.headers
                    or len(self.headers.get_all('Content-Type', [])) != 1
                    or self.headers.get_content_type() != 'application/json'
                    or self.headers.get_content_charset('utf-8') != 'utf-8'):
                return self._error(415, 'Expected UTF-8 JSON.')
            size = self.headers.get('Content-Length','')
            if not self._only('Content-Length',size) or not size.isascii() or not size.isdigit():
                return self._error(411, 'Invalid request length.')
            if len(size)>5 or int(size)>(4096 if self.path=='/run' else 32768):
                return self._error(413, 'Request too large.')
            try:
                buf = self.rfile.read(int(size))
                if len(buf) != int(size):
                    raise ValueError
                cfg = parse(buf.decode('utf-8'))
            except (ValueError, RecursionError, OSError):
                return self._error(400, 'Invalid JSON.')
            if not busy.acquire(blocking=False):
                return self._error(429, 'Another experiment is in progress. Try again shortly.')
            try:
                run = squad_trial if self.path == '/squad/run' else compare
                if self.path == '/engine/run':
                    run = adapter.run
                output = json.dumps(run(cfg), ensure_ascii=True, allow_nan=False,
                                    separators=(',', ':')).encode('utf-8')
            except ValueError as error:
                return self._error(400, str(error))
            except Exception:
                return self._error(500, 'Simulation failed.')
            finally:
                busy.release()
            self._reply(200, output)

    return Handler


def main():
    parser = argparse.ArgumentParser(description='Slotbound Lab | Squad and boss experiments')
    parser.add_argument('--port', type=int, default=0, help='Local port, assigned by the OS by default')
    parser.add_argument('--engine',metavar='PATH',help='Trusted external Python adapter for battle mode')
    parser.add_argument('--open',action='store_true',help='Open the battle page on startup')
    opts = parser.parse_args()
    port = opts.port
    from adapter import BattleAdapter
    adapter=BattleAdapter(opts.engine,catalog()) if opts.engine else None
    if not 0 <= port <= 65535:
        parser.error('Port must be between 0 and 65535.')
    try:
        template = Path(__file__).with_name('sandbox.html').read_text(encoding='utf-8')
        with ThreadingHTTPServer((HOST,port), _handler(template,adapter)) as server:
            page=f'http://{HOST}:{server.server_port}/engine'
            print('Battle simulator   ' if adapter else 'Recorded battle    ',page,flush=True)
            if opts.open:
                import webbrowser
                webbrowser.open(page)
            print(f'Squad experiments   http://{HOST}:{server.server_port}/squad',flush=True)
            print(f'Boss calibration    http://{HOST}:{server.server_port}/',flush=True)
            print('Press Control-C to stop. All experiments run locally.',flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        print('Stopped.')
    except OSError as exc:
        parser.exit(1, f'Could not start. Check sandbox.html and loopback access or try another port. Error {exc.errno}\n')


if __name__ == '__main__':
    main()
