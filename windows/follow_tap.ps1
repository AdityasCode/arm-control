# Print a tap log as it grows, starting after -Skip lines; exit 0 once the run's process is gone.
# Safe to kill at any time (e.g. the SSH connection drops): the run itself is unaffected.
param([Parameter(Mandatory)][string]$Log, [int]$Skip = 0)
$ErrorActionPreference = 'Stop'
$lock = Join-Path $PSScriptRoot 'run.lock'
$runPid = $null
if (Test-Path $lock) {
    $parts = (Get-Content $lock -Raw).Trim() -split ' ', 2
    if ($parts[1] -eq $Log) { $runPid = [int]$parts[0] }
}
function Alive { $runPid -and (Get-Process -Id $runPid -ErrorAction SilentlyContinue) }

for ($i = 0; -not (Test-Path $Log) -and $i -lt 50; $i++) { Start-Sleep -Milliseconds 200 }
$fs = [IO.File]::Open($Log, 'Open', 'Read', 'ReadWrite')
$sr = New-Object IO.StreamReader($fs)
$out = [Console]::Out
$buf = ''; $n = 0
while ($true) {
    $alive = Alive                      # check before reading, so nothing written after is missed
    $buf += $sr.ReadToEnd()
    $lines = $buf -split "`r?`n"
    $buf = $lines[-1]                   # keep a partial last line for the next read
    foreach ($l in $lines[0..($lines.Count - 2)]) {
        if ($lines.Count -lt 2) { break }
        if ($n -ge $Skip) { $out.WriteLine($l) }
        $n++
    }
    $out.Flush()
    if (-not $alive) {
        if ($buf -and $n -ge $Skip) { $out.WriteLine($buf) }
        $out.Flush(); break
    }
    Start-Sleep -Milliseconds 200
}
$sr.Close()
