"""History out of Temp, one-time restore, librespeed switch with Ookla fallback, failures logged."""
import importlib.util, os, sys, json, sqlite3, tempfile, types, logging
from pathlib import Path
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('sm', os.path.join(HERE, 'speedtest_monitor.py'))
sm = importlib.util.module_from_spec(spec); spec.loader.exec_module(sm)
fails = []
def ok(c, m):
    print(('PASS ' if c else '  FAIL ') + m)
    if not c: fails.append(m)
tmp = Path(tempfile.mkdtemp())
old, new = tmp / 'old', tmp / 'new'; old.mkdir()
# old db in WAL mode with an uncheckpointed row
c = sqlite3.connect(str(old / 'speedtest_data.db')); c.execute('pragma journal_mode=wal'); c.execute('pragma wal_autocheckpoint=0')
c.execute('create table readings(ts text, download real)'); c.execute("insert into readings values('2026-08-14T07:00:00', 500)"); c.commit()
(old / 'speedtest_config.json').write_text('{"theme":"Neon"}')
(old / 'history_restore.json').write_text('{}')
ok(sm._nm_move_user_data(old, new), 'move returns True for a writable folder')
c2 = sqlite3.connect(str(new / 'speedtest_data.db'))
ok(c2.execute('select count(*) from readings').fetchone()[0] == 1, 'database copied including the WAL contents')
c2.close(); c.close()
ok(json.loads((new / 'speedtest_config.json').read_text())['theme'] == 'Neon', 'settings copied')
ok((new / 'history_restore.json').exists(), 'restore file carried over')
(new / 'speedtest_config.json').write_text('{"theme":"Ocean"}')
sm._nm_move_user_data(old, new)
ok(json.loads((new / 'speedtest_config.json').read_text())['theme'] == 'Ocean', 'never overwrites the new copy')
ok((old / 'speedtest_data.db').exists(), 'old files left in place')
blocked = tmp / 'afile'; blocked.write_text('x')
ok(sm._nm_move_user_data(old, blocked / 'sub') is False, 'unusable folder reported (caller keeps Temp)')

# restore import into a real SpeedDB
db = sm.SpeedDB(str(tmp / 'r.db'))
db.insert_reading('2026-11-21T13:53:22', 806.7, 107.8, 12.2)
rp = tmp / 'history_restore.json'
rp.write_text(json.dumps({'timestamps': ['2026-08-14T07:29:22', '2026-11-21T13:53:22'], 'download': [600, 1], 'upload': [90, 1], 'ping': [12, 1],
                          'dns_timestamps': ['2026-08-14T07:29:23'], 'dns_values': [20]}))
fake = types.SimpleNamespace(_db=db)
old_db_file = sm.DB_FILE; sm.DB_FILE = str(tmp / 'r.db')
sm.SpeedTestMonitor._import_history_restore(fake)
conn = sqlite3.connect(str(tmp / 'r.db'))
ok(conn.execute('select count(*) from readings').fetchone()[0] == 2, 'restore adds old tests, skips ones already there')
ok(conn.execute('select download from readings where ts like "2026-11-21%"').fetchone()[0] == 806.7, 'existing test untouched')
ok(not rp.exists() and (tmp / 'history_restore.imported.json').exists(), 'restore file renamed so it runs once')
sm.SpeedTestMonitor._import_history_restore(fake)
ok(conn.execute('select count(*) from readings').fetchone()[0] == 2, 'second start does nothing')
sm.DB_FILE = old_db_file

# engine switch
saved = []
cfg = {'speedtest_path': 'C:/Program Files/NetworkMonitor/speedtest.exe'}
fm = types.SimpleNamespace(config=cfg, _save_config=lambda: saved.append(dict(cfg)))
orig_find = sm._nm_st_find
sm._nm_st_find = lambda: ('C:/Program Files/NetworkMonitor/librespeed-cli.exe', 'librespeed')
sm.SpeedTestMonitor._switch_to_librespeed_once(fm)
ok(cfg['speedtest_path'].endswith('librespeed-cli.exe'), 'switched to librespeed-cli')
ok(cfg['speedtest_fallback_path'].endswith('speedtest.exe'), 'Ookla kept as fallback')
cfg['speedtest_path'] = 'C:/x/speedtest.exe'
sm.SpeedTestMonitor._switch_to_librespeed_once(fm)
ok(cfg['speedtest_path'] == 'C:/x/speedtest.exe', 'only once (a later manual choice is respected)')
sm._nm_st_find = orig_find
src = open(os.path.join(HERE, 'speedtest_monitor.py'), encoding='utf-8').read()
ok("'speedtest_fallback_path'):" in src and "'engine_librespeed_v1'):" in src, 'new settings survive a restart')

# run_speedtest: librespeed fails -> Ookla fallback runs; failure text reaches the log
logs = []
class H(logging.Handler):
    def emit(self, r): logs.append(r.getMessage())
sm.log.addHandler(H())
fb = tmp / 'speedtest.exe'; fb.write_text('x')
ls = tmp / 'librespeed-cli.exe'; ls.write_text('x')
sm._nm_ping_samples = lambda *a, **k: [10.0] * 8
class P:
    def __init__(self, *a): pass
    def start(self): return self
    def stop(self): return []
sm._NmLoadPinger = P
sm._nm_st_measure = lambda exe, eng, timeout=180: {'ok': False, 'error': 'server list unavailable'}
calls = []
class R:
    def __init__(self, rc, out, err): self.returncode, self.stdout, self.stderr = rc, out, err
def run(cmd, **k):
    calls.append(cmd[0])
    return R(429, '', '[error] Limit reached: Too many requests received.')
sm.subprocess.run = run
mon = types.SimpleNamespace(config={'speedtest_path': str(ls), 'speedtest_fallback_path': str(fb)}, _speedtest_exe=str(ls),
                            _rx=lambda t, p: None)
res = sm.SpeedTestMonitor.run_speedtest(mon)
ok(res['ok'] is False, 'failed run reported')
print('calls', calls); ok(calls[:3] == [str(fb)]*3, 'fallback CLI used after librespeed failed')
ok(any('librespeed failed: server list unavailable' in m for m in logs), 'librespeed error logged')
ok(any('Limit reached' in m for m in logs), 'Ookla stderr logged')
ok(any(m.startswith('[speedtest] failed:') for m in logs), 'final failure logged')
print('RESULT', 'ALL PASS' if not fails else '%d FAIL' % len(fails)); sys.exit(1 if fails else 0)
