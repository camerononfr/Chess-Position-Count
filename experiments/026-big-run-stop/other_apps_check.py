"""Session 6b: did another program on the PC act around 08:52:28 on 2026-12-05 (the moment the run stopped)?
Read-only; prints only times, counts and log categories (no message bodies, no account data).
Run: D:\\tools\\venv\\Scripts\\python.exe -I other_apps_check.py > other_apps_check_output.txt
"""
import datetime as dt, json, os, re, shutil, sqlite3, tempfile

TZ = dt.timezone(dt.timedelta(hours=11))
LO, HI = dt.datetime(2026, 12, 5, 8, 40, tzinfo=TZ), dt.datetime(2026, 12, 5, 8, 56, tzinfo=TZ)
home = os.path.expanduser('~')
pat = re.compile(r'exec_command|\bshell\b|taskkill|stop-process|\bkill\b|python|texel|pipeline\.py', re.I)

print('window:', LO.isoformat(), 'to', HI.isoformat())

# 1. Codex agent log (sqlite, copied first so the live file is not touched)
src = os.path.join(home, '.codex', 'logs_2.sqlite')
print('\n=== Codex agent log', src)
if os.path.exists(src):
    tmp = tempfile.mkdtemp()
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(src + ext):
            shutil.copy2(src + ext, os.path.join(tmp, 'l.sqlite' + ext))
    c = sqlite3.connect(os.path.join(tmp, 'l.sqlite'))
    rows = c.execute('select ts, level, target, feedback_log_body from logs where ts between ? and ? order by ts, ts_nanos',
                     (int(LO.timestamp()), int(HI.timestamp()))).fetchall()
    print(f'{len(rows)} rows')
    for ts, lv, tg, body in rows:
        hits = sorted(set(m.group(0).lower() for m in pat.finditer(body or '')))
        what = 'model-list request' if 'api.path="models"' in (body or '') else ''
        print(f'  {dt.datetime.fromtimestamp(ts, TZ):%H:%M:%S} {lv:5s} {tg:45s} {what:18s} '
              f'command/kill/python/texel words: {hits if hits else "none"}')
    c.close()
    shutil.rmtree(tmp, ignore_errors=True)

# 2. Antigravity (Gemini): any of its files written in the window?
print('\n=== Antigravity / Gemini files written in the window')
n = 0
for root in (os.path.join(home, '.gemini'), os.path.join(os.environ.get('APPDATA', ''), 'Antigravity')):
    for dp, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(dp, f)
            try:
                t = dt.datetime.fromtimestamp(os.path.getmtime(p), TZ)
            except OSError:
                continue
            if LO <= t <= HI:
                n += 1
                print(f'  {t:%H:%M:%S} {os.path.relpath(p, home)}')
print(f'{n} files')

# 3. This Claude session's transcript: gap between the end of session 6 and the owner's message
tx = os.path.join(home, '.claude', 'projects', 'C--Users-eljay-Music-Chess-Positions',
                  '73c508a5-40ad-4136-9436-1473a3e0c752.jsonl')
print('\n=== Claude session transcript', os.path.basename(tx))
calls = []
for line in open(tx, encoding='utf-8'):
    try:
        o = json.loads(line)
    except ValueError:
        continue
    content = (o.get('message') or {}).get('content') if isinstance(o.get('message'), dict) else None
    if o.get('timestamp') and isinstance(content, list) and any(x.get('type') == 'tool_use' for x in content):
        calls.append(dt.datetime.fromisoformat(o['timestamp'].replace('Z', '+00:00')).astimezone(TZ))
before = max(t for t in calls if t < LO)
after = min(t for t in calls if t >= LO)
print(f'last tool call before the window: {before:%Y-%m-%d %H:%M:%S}; first tool call after: {after:%Y-%m-%d %H:%M:%S}')
