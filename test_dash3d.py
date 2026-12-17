"""/dashboard3d: page, live feed, history dns_ts, main-window button, phone menu."""
import importlib.util, os, sys, json, types, time
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('sm', os.path.join(HERE, 'speedtest_monitor.py'))
sm = importlib.util.module_from_spec(spec); spec.loader.exec_module(sm)
fails = []
def ok(c, m):
    print(('PASS ' if c else '  FAIL ') + m)
    if not c: fails.append(m)
S = sm._ThreeDServer
src = open(os.path.join(HERE, 'speedtest_monitor.py'), encoding='utf-8').read()
class Mon:
    config = {'interval_minutes': 15}
    _interval_minutes = 15
    data = {'timestamps': ['2026-11-13T07:00:00'], 'download': [500.0], 'upload': [90.0], 'ping': [12.0],
            'dns_values': [20.0], 'dns_timestamps': ['2026-11-13T07:01:00']}
fake = types.SimpleNamespace(_monitor=Mon())
html = S._build_dash3d_html(fake)
html = html.decode() if isinstance(html, bytes) else html
ok(html.startswith('<!DOCTYPE html>') and html.rstrip().endswith('</html>'), 'page is a full document')
ok('/vendor/three.min.js' in html and 'cdnjs' not in html, 'three.js from the local vendor route')
ok('/api/history?range=' in html and '/api/dash_live' in html, 'page reads history + live feed')
live = S._dash_live(fake)
ok(set(['t', 'rx', 'tx', 'interval_min', 'last_ts', 'build']) <= set(live), 'live feed fields')
ok(live['interval_min'] == 15 and live['last_ts'] == '2026-11-13T07:00:00', 'live feed values')
json.dumps(live)
class H:
    def _json(self, code, obj): self.obj = obj
class DB:
    def load_range(self, a, b):
        return {'timestamps': ['t1', 't2'], 'download': [1, 2], 'upload': [1, 2], 'ping': [1, 2],
                'dns_values': [5, 6, 7], 'dns_timestamps': ['d1', 'd2', 'd3']}
m2 = Mon(); m2._db = DB(); h = H()
S._serve_history(types.SimpleNamespace(_monitor=m2), h, 'week')
ok(h.obj['dns_ts'] == ['d1', 'd2', 'd3'] and h.obj['dns'] == [5, 6, 7], 'history returns dns_ts')
ok(h.obj['timestamps'] == ['t1', 't2'] and 'stats' in h.obj, 'history keeps old fields')
h2 = H(); S._serve_history(types.SimpleNamespace(_monitor=Mon()), h2, 'all')
ok(isinstance(h2.obj.get('dns_ts'), list), 'fallback path still answers')
class DB2:
    def load_range(self, a, b):
        n = 3000
        return {'timestamps': ['t%d' % i for i in range(n)], 'download': list(range(n)), 'upload': list(range(n)),
                'ping': list(range(n)), 'dns_values': list(range(n)), 'dns_timestamps': ['d%d' % i for i in range(n)]}
m3 = Mon(); m3._db = DB2(); h3 = H(); S._serve_history(types.SimpleNamespace(_monitor=m3), h3, 'all')
ok(len(h3.obj['timestamps']) == 1200 and h3.obj['timestamps'][-1] == 't2999' and h3.obj['download'][-1] == 2999, 'thinning keeps the newest test')
ok(h3.obj['dns_ts'][-1] == 'd2999' and len(h3.obj['dns_ts']) == len(h3.obj['dns']), 'dns thinning aligned')
ok('gapT' in html and 'LineCurve3' in html and 'p98' in html, 'gaps, straight segments, percentile scale')
ok("elif path == '/dashboard3d':" in src and "elif path == '/api/dash_live':" in src, 'routes registered')
ok(hasattr(sm.ModernWindow, '_open_dash3d') and 'command=self._open_dash3d' in src, 'main window 3D button')
ok("h:'/dashboard3d'" in src, 'phone menu entry')
print('RESULT', 'ALL PASS' if not fails else '%d FAIL' % len(fails)); sys.exit(1 if fails else 0)
