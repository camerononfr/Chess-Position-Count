"""V-M follow-up: soundness of the runner lock (pipeline.acquire_runner_lock, msvcrt.locking on outdir/runner.lock) and
of the rewritten stop_big.cmd, on Windows. Scratch outdir D:/tools/tmp/vm/lock/out; the real config/outdir untouched.
Holder process H = venv python running `acquire_runner_lock(OUT)` (the real function, current pipeline.py), then
starting a long-lived child (ping, standing in for texel) and sleeping; its command line carries the marker
"pipeline.py run big_run.json vmlock" so that a copy of stop_big.cmd with the filter extended by " vmlock" can target it.
Checks:
  L1 while H holds the lock: `pipeline.py run cfg` is refused (rc, message, config.json not written);
  L2 while H holds the lock: `pipeline.py status cfg` works (rc 0) and Ctx(read_only=True) takes no lock;
  L3 the lock handle is not inheritable (os.get_inheritable) and the child of H does not keep the lock: kill ONLY the
     interpreter holding the lock (taskkill /F without /T; the ping child survives) -> a new process acquires at once;
  L4 worst case: H makes the handle inheritable and starts the child with close_fds=False (child inherits the handle);
     kill only the interpreter -> can a new process acquire while the child still has the handle?
  L5 kill only the venv LAUNCHER (taskkill /F, no /T): does the interpreter child survive and keep the lock?
  L6 stop_big.cmd copy (filter + " vmlock"): kills launcher, interpreter and ping; prints no error; lock free after.
Usage: python -I vm_followup_lock.py
"""
import os, sys, json, time, shutil, subprocess
BIG = r'C:\Users\eljay\Music\Chess Positions\experiments\018-big-run'
PY = r'D:\tools\venv\Scripts\python.exe'
ROOT = 'D:/tools/tmp/vm/lock'
OUT = ROOT + '/out'
CFG = ROOT + '/cfg.json'
HOLD = ('import sys,os,subprocess,time; sys.path.insert(0, r"%s"); import pipeline as P; f = P.acquire_runner_lock(r"%s"); '
        'inh = sys.argv[1] == "inherit"; inh and os.set_inheritable(f.fileno(), True); '
        'print("inheritable", os.get_inheritable(f.fileno()), flush=True); '
        'subprocess.Popen(["ping", "-n", "200", "127.0.0.1"], stdout=subprocess.DEVNULL, close_fds=not inh); '
        'time.sleep(200)') % (BIG, OUT)
TRY = ('import sys; sys.path.insert(0, r"%s"); import pipeline as P\n'
       'try:\n    P.acquire_runner_lock(r"%s"); print("ACQUIRED")\nexcept SystemExit as e:\n    print("REFUSED")') % (BIG, OUT)


def ps(q):
    return subprocess.run(['powershell', '-NoProfile', '-Command', q], capture_output=True, text=True).stdout.strip()


def tree(launcher_pid):
    q = ("$all = Get-CimInstance Win32_Process; $ids = @(%d); foreach ($i in 1..4) { $ids += ($all | Where-Object { "
         "$ids -contains $_.ParentProcessId } | ForEach-Object { $_.ProcessId }) }; $all | Where-Object { $ids -contains "
         "$_.ProcessId } | Sort-Object ProcessId -Unique | ForEach-Object { '' + $_.ProcessId + ' ' + $_.Name + ' parent=' "
         "+ $_.ParentProcessId }") % launcher_pid
    return [l for l in ps(q).splitlines() if l.strip()]


def alive(pid):
    return str(pid) in ps(f'Get-Process -Id {pid} -ErrorAction SilentlyContinue | ForEach-Object {{ $_.Id }}')


def try_acquire():
    return subprocess.run([PY, '-I', '-c', TRY], capture_output=True, text=True).stdout.strip()


def start_holder(mode):
    p = subprocess.Popen([PY, '-I', '-c', HOLD, mode, 'pipeline.py', 'run', 'big_run.json', 'vmlock'],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    first = p.stdout.readline().strip()
    time.sleep(2)
    t = tree(p.pid)
    interp = [int(l.split()[0]) for l in t if 'python' in l.lower() and int(l.split()[0]) != p.pid]
    pings = [int(l.split()[0]) for l in t if 'PING' in l.upper()]
    return p, first, t, (interp[0] if interp else None), (pings[0] if pings else None)


def kill(pid, tree_=False):
    subprocess.run(['taskkill', '/F'] + (['/T'] if tree_ else []) + ['/PID', str(pid)], capture_output=True)


def main():
    shutil.rmtree(ROOT, ignore_errors=True)
    os.makedirs(OUT)
    c = json.load(open(os.path.join(BIG, 'big_run.json'), encoding='utf-8'))
    c['outdir'] = OUT
    json.dump(c, open(CFG, 'w'))
    res = {}
    # ---- L1/L2/L3: default handle (as in the pipeline)
    p, first, t, interp, ping = start_holder('default')
    print('holder (default):', first, '| tree:', t)
    r = subprocess.run([PY, '-I', 'pipeline.py', 'run', CFG], cwd=BIG, capture_output=True, text=True, timeout=120)
    msg = (r.stdout + r.stderr).strip()
    print(f'L1 second runner: rc {r.returncode}; {msg[:160]}; config.json written: {os.path.exists(OUT + "/config.json")}')
    res['L1'] = r.returncode != 0 and 'another runner' in msg and not os.path.exists(OUT + '/config.json')
    r = subprocess.run([PY, '-I', 'pipeline.py', 'status', CFG], cwd=BIG, capture_output=True, text=True, timeout=120)
    ro = subprocess.run([PY, '-I', '-c', 'import sys; sys.path.insert(0, r"%s"); import pipeline as P; '
                         'c = P.Ctx(r"%s", read_only=True); print("read-only lock attr:", c.lock)' % (BIG, CFG)],
                        capture_output=True, text=True)
    print(f'L2 status while locked: rc {r.returncode} (last line: {r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""!r}); '
          f'{ro.stdout.strip()} rc {ro.returncode}')
    res['L2'] = r.returncode == 0 and 'None' in ro.stdout and ro.returncode == 0
    print('   try_acquire while held:', try_acquire())
    kill(interp)
    time.sleep(1)
    a = try_acquire()
    print(f'L3 killed only the interpreter {interp} (no /T); ping {ping} alive: {alive(ping)}; launcher alive: '
          f'{p.poll() is None}; new process: {a}')
    res['L3'] = a == 'ACQUIRED'
    kill(p.pid, True)
    kill(ping)
    # ---- L4: forced inheritance (worst case, not what the pipeline does)
    p, first, t, interp, ping = start_holder('inherit')
    print('holder (inherit):', first, '| tree:', t)
    print('   try_acquire while held:', try_acquire())
    kill(interp)
    time.sleep(1)
    a = try_acquire()
    print(f'L4 killed only the interpreter; ping (with the inherited handle) alive: {alive(ping)}; new process: {a}')
    res['L4 (informative)'] = a
    kill(p.pid, True)
    kill(ping)
    # ---- L5: kill only the launcher
    p, first, t, interp, ping = start_holder('default')
    kill(p.pid)
    time.sleep(2)
    a = try_acquire()
    print(f'L5 killed only the venv launcher {p.pid}: interpreter {interp} alive: {alive(interp)}; ping alive: '
          f'{alive(ping)}; new process: {a}')
    res['L5 (informative)'] = f'interpreter alive {alive(interp)}, lock {a}'
    if interp and alive(interp):
        kill(interp, True)
    if ping and alive(ping):
        kill(ping)
    # ---- L6: stop_big.cmd copy
    p, first, t, interp, ping = start_holder('default')
    stop = open(os.path.join(BIG, 'stop_big.cmd'), encoding='utf-8').read().splitlines()
    line = [l for l in stop if l.startswith('powershell')][0]
    assert "*pipeline.py run big_run.json*" in line
    line = line.replace('*pipeline.py run big_run.json*', '*pipeline.py run big_run.json vmlock*')
    open(ROOT + '/stop_copy.cmd', 'w', newline='\r\n').write('@echo off\n' + line + '\n')
    s = subprocess.run(['cmd', '/c', os.path.normpath(ROOT + '/stop_copy.cmd')], capture_output=True, text=True)
    time.sleep(2)
    a = try_acquire()
    gone = not alive(p.pid) and not alive(interp) and not alive(ping)
    print(f'L6 stop copy: stdout {s.stdout.strip()!r} stderr {s.stderr.strip()!r}; launcher/interpreter/ping all gone: '
          f'{gone}; new process: {a}')
    res['L6'] = gone and a == 'ACQUIRED' and 'ERROR' not in s.stdout + s.stderr and s.stdout.count('stopping') == 1
    print('RESULTS:', res)
    hard = [k for k in ('L1', 'L2', 'L3', 'L6') if not res[k]]
    print('RESULT:', 'PASS' if not hard else 'FAIL ' + ', '.join(hard))


if __name__ == '__main__':
    main()
