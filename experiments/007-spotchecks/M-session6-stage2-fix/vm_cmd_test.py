"""V-M: test the cmd quoting/argument logic of run_big.cmd's `detached` mode and stop_big.cmd's process filter, on
MODIFIED COPIES in D:/tools/tmp/vm/cmd test/ (a folder with a space, like the repo path). The real scripts are not run.
  * run_copy.cmd = run_big.cmd with the python command replaced by a harmless `python -c` that prints argv/cwd (the
    `pipeline.py run big_run.json` words stay as arguments), the outdir replaced by the scratch folder, `pause` removed;
    started exactly as the lead plans: cmd.exe /c ""<path>\\run_copy.cmd" detached" with another current directory.
  * stop filter: a dummy python (venv launcher) whose command line contains "pipeline.py run big_run.json vmtest" is
    started (it starts a child `ping`, standing in for texel); stop_big.cmd's PowerShell line with the filter string
    extended by " vmtest" (so it cannot match a real run) lists and kills the matches; we check that the tree is gone.
Usage: python -I vm_cmd_test.py
"""
import os, subprocess, time, shutil
BS = chr(92)
BIG = r'C:\Users\eljay\Music\Chess Positions\experiments\018-big-run'
D = r'D:\tools\tmp\vm\cmd test'
PYEXE = r'D:\tools\venv\Scripts\python.exe'


def main():
    os.makedirs(D, exist_ok=True)
    src = open(os.path.join(BIG, 'run_big.cmd'), 'rb').read().decode('ascii')
    print('run_big.cmd has CRLF line ends:', '\r\n' in src and '\n' not in src.replace('\r\n', ''))
    py = '"' + PYEXE + '" -I pipeline.py run big_run.json'
    print('python command occurrences:', src.count(py))
    rep = '"' + PYEXE + '" -I -c "import sys,os; print(sys.argv, os.getcwd())" pipeline.py run big_run.json'
    cp = src.replace(py, rep).replace(r'D:\tools\runs\big9e8', D + r'\big9e8').replace('\r\npause\r\n', '\r\nrem pause\r\n')
    open(os.path.join(D, 'run_copy.cmd'), 'wb').write(cp.encode('ascii'))
    shutil.rmtree(os.path.join(D, 'big9e8'), ignore_errors=True)
    cmdline = 'cmd.exe /c ""' + D + BS + 'run_copy.cmd" detached"'
    print('command line:', cmdline)
    r = subprocess.run(cmdline, cwd=r'C:\Windows', capture_output=True, text=True)
    print('detached: rc', r.returncode, '| stdout', repr(r.stdout[:200]), '| stderr', repr(r.stderr[:200]))
    con = os.path.join(D, 'big9e8', 'console.txt')
    print('detached: console.txt exists:', os.path.exists(con), '| content:',
          open(con).read().strip() if os.path.exists(con) else None)
    r2 = subprocess.run('cmd.exe /c ""' + D + BS + 'run_copy.cmd""', cwd=r'C:\Windows', capture_output=True, text=True)
    print('no argument: rc', r2.returncode, '| stdout', repr(r2.stdout.strip()[-200:]))

    # ---- stop filter
    dummy = subprocess.Popen([PYEXE, '-I', '-c',
                              'import subprocess,time; subprocess.Popen(["ping","-n","120","127.0.0.1"],'
                              'stdout=subprocess.DEVNULL); time.sleep(120)',
                              'pipeline.py', 'run', 'big_run.json', 'vmtest'],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(5)
    q = ("$all = Get-CimInstance Win32_Process; $ids = @(%d); foreach ($i in 1..4) { $ids += ($all | Where-Object { "
         "$ids -contains $_.ParentProcessId } | ForEach-Object { $_.ProcessId }) }; $all | Where-Object { $ids -contains "
         "$_.ProcessId } | Sort-Object ProcessId -Unique | ForEach-Object { '{0} {1} parent={2} :: {3}' -f $_.ProcessId, "
         "$_.Name, $_.ParentProcessId, $_.CommandLine }") % dummy.pid
    before = subprocess.run(['powershell', '-NoProfile', '-Command', q], capture_output=True, text=True).stdout.strip()
    print('dummy process tree before stop:\n' + before)
    stop = open(os.path.join(BIG, 'stop_big.cmd'), encoding='utf-8').read().splitlines()
    ps_line = [l for l in stop if l.startswith('powershell')][0]
    assert '*pipeline.py run big_run.json*' in ps_line
    ps_line = ps_line.replace('*pipeline.py run big_run.json*', '*pipeline.py run big_run.json vmtest*')
    open(os.path.join(D, 'stop_copy.cmd'), 'w', newline='\r\n').write('@echo off\n' + ps_line + '\n')
    r3 = subprocess.run('cmd.exe /c ""' + D + BS + 'stop_copy.cmd""', capture_output=True, text=True)
    print('stop_copy output:', r3.stdout.strip(), '| stderr:', r3.stderr.strip()[:300])
    time.sleep(2)
    print('dummy launcher exited:', dummy.poll() is not None)
    after = subprocess.run(['powershell', '-NoProfile', '-Command', q], capture_output=True, text=True).stdout.strip()
    print('dummy process tree after stop:', after or 'none')
    pings = subprocess.run(['powershell', '-NoProfile', '-Command',
                            "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*ping*-n*120*127.0.0.1*' } "
                            "| ForEach-Object { $_.ProcessId }"], capture_output=True, text=True).stdout.strip()
    print('leftover ping (grandchild) processes:', pings or 'none')


if __name__ == '__main__':
    main()
