# Start one tap.py run as its own process, outside the SSH session, so a dropped
# connection can't kill it mid-move (WMI-created processes are not in sshd's job).
# Usage: start_tap.ps1 -ArgLine "--contact 2999 --depth 30"   |   -ArgLine "--park-only"
# Prints "STARTED <pid> <log>", "BUSY <pid> <log>" if a run is still going, or an error.
param([string]$ArgLine = "", [switch]$DryRun)
$ErrorActionPreference = 'Stop'
$dir  = $PSScriptRoot
$lock = Join-Path $dir 'run.lock'

# Only the flags tap.py needs on the Surface (no --snap: that is Mac-only).
$tapArgs = @($ArgLine -split '\s+' | Where-Object { $_ })
foreach ($x in $tapArgs) {
    if ($x -notmatch '^(--park-only|--find|--depth|--contact|\d{1,4})$') { "BAD ARG $x"; exit 3 }
}

# One run at a time: ignore a duplicate trigger while a run is active.
if (Test-Path $lock) {
    $old = (Get-Content $lock -Raw).Trim()
    $p = Get-Process -Id ([int]($old -split ' ')[0]) -ErrorAction SilentlyContinue
    if ($p -and $p.ProcessName -in 'cmd', 'python') { "BUSY $old"; exit 2 }
}

New-Item -ItemType Directory -Force (Join-Path $dir 'logs') | Out-Null
$log = Join-Path $dir ('logs\tap-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.log')
$py  = Join-Path $dir '.venv\Scripts\python.exe'
$cmd = "cmd.exe /c `"`"$py`" -u `"$dir\tap.py`" $($tapArgs -join ' ') > `"$log`" 2>&1`""
if ($DryRun) { "DRYRUN $cmd"; exit 0 }

$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create `
        -Arguments @{ CommandLine = $cmd; CurrentDirectory = $dir }
if ($r.ReturnValue -ne 0) { "START FAILED $($r.ReturnValue)"; exit 1 }
"$($r.ProcessId) $log" | Set-Content $lock
"STARTED $($r.ProcessId) $log"
