#!/bin/zsh
# Run one tap.py on the Surface so that a dropped SSH connection can't interrupt it.
#   ./surface-tap.sh --contact 2999 --depth 30     one PS tap
#   ./surface-tap.sh --park-only                   just return to rest
# The Surface starts tap.py as its own process (windows/start_tap.ps1); this script only shows
# its log, and reconnects and keeps showing it if the connection drops.
# Ctrl+C once: asks the run to stop (lift off, park, release). Ctrl+C again: stop watching
# (the run carries on on the Surface; logs are in arm-control\logs).
H=${SURFACE_HOST:-surface}
SSH=(ssh -o ConnectTimeout=20 -o ServerAliveInterval=5 -o ServerAliveCountMax=3 -o WarnWeakCrypto=no-pq-kex)
PS='powershell -NoProfile -ExecutionPolicy Bypass -File arm-control\'

start=$("${SSH[@]}" $H "${PS}start_tap.ps1 -ArgLine \"$*\"" | tr -d '\r')
print -r -- "$start"
[[ $start == STARTED\ * ]] || exit 1
log=${start#STARTED * }

n=0; ints=0; stop_sent=0
trap '((ints++))' INT
while true; do
  "${SSH[@]}" $H "${PS}follow_tap.ps1 -Log \"$log\" -Skip $n" | tr -d '\r' |
    while IFS= read -r l; do print -r -- "$l"; ((n++)); done
  st=${pipestatus[1]}
  if (( ints >= 2 )); then print ">>> stopped watching; the run continues on the Surface ($log)"; exit 130; fi
  if (( ints == 1 && !stop_sent )); then
    if "${SSH[@]}" $H 'New-Item -ItemType File -Force arm-control\STOP | Out-Null'; then
      stop_sent=1; print ">>> stop requested: lifting off and parking (Ctrl+C again to stop watching)"
    else
      ints=0; print ">>> could not reach the Surface to request a stop; retrying"
    fi
    continue
  fi
  (( st == 0 )) && break
  print ">>> connection lost (ssh exit $st); the run continues on the Surface. Reconnecting..."
  sleep 3
done
grep -q '^released; end' <<< "$("${SSH[@]}" $H "Get-Content \"$log\"" | tr -d '\r')" || { print ">>> WARNING: no clean release line in $log"; exit 1; }
