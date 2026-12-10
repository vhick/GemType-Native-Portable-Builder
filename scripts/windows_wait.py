"""Bounded Windows smoke-test shutdown and relocation checks.
Only inspect executable paths inside disposable smoke directories; never kill
unrelated host processes or bypass the actual move.
"""
import os
import subprocess
import time
from pathlib import Path


def app_processes(folder, executable):
    # Query exact executable name; compare normalized parent paths, including
    # physical and SUBST paths. No interpolated path in PowerShell source.
    if os.name != 'nt':
        return []
    env = os.environ.copy()
    env['NATIVE_SMOKE_ROOT'] = str(folder.absolute())
    env['NATIVE_SMOKE_REAL_ROOT'] = str(folder.resolve())
    env['NATIVE_SMOKE_EXE'] = executable
    ps = r'''
$ErrorActionPreference = 'Stop'
$name = $env:NATIVE_SMOKE_EXE
if ($name -notmatch '^[a-zA-Z0-9_.-]+$') { throw 'Invalid test executable name' }
$roots = @($env:NATIVE_SMOKE_ROOT, $env:NATIVE_SMOKE_REAL_ROOT)
Get-CimInstance Win32_Process -Filter "Name='$name'" | ForEach-Object {
  if ($_.ExecutablePath) {
    $parent = [IO.Path]::GetDirectoryName($_.ExecutablePath)
    foreach ($root in $roots) {
      if ($parent.TrimEnd('\') -ieq $root.TrimEnd('\')) { $_.ProcessId; break }
    }
  }
}
'''
    result = subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',ps],
                            env=env,capture_output=True,text=True,encoding='utf-8',
                            errors='replace',check=True,timeout=15)
    return [int(x) for x in result.stdout.split()]


def wait_for_application_exit(folder, executable, attempts=10):
    for i in range(attempts):
        pids=app_processes(folder,executable)
        if not pids:
            return
        print(f'Smoke shutdown: waiting for application-owned PIDs {pids}',flush=True)
        if i+1 < attempts:
            time.sleep(1)
    raise RuntimeError(f'SMOKE_CHILD_PROCESS_STILL_RUNNING: {folder}; PIDs {pids}')


def relocate_directory(source: Path, destination: Path, attempts=10):
    for i in range(attempts):
        if destination.exists():
            raise FileExistsError(f'SMOKE_RELOCATION_DESTINATION_EXISTS: {destination}')
        try:
            source.rename(destination)
        except OSError as e:
            # Windows access denied/sharing/lock violations may be transient.
            if getattr(e,'winerror',None) not in (5,32,33):
                raise
            if i+1 == attempts:
                raise RuntimeError(f'SMOKE_RELOCATION_LOCKED: {source} -> {destination}; {attempts} attempts') from e
            delay=min(1+i,5)
            print(f'Smoke relocation retry {i+1}/{attempts}: WinError {e.winerror}; waiting {delay}s',flush=True)
            time.sleep(delay)
        else:
            if source.exists() or not destination.is_dir():
                raise RuntimeError('SMOKE_RELOCATION_NOT_COMPLETED')
            return
