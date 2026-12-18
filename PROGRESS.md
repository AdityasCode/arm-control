# PS5 wake arm — progress

Goal: remotely trigger one gentle press of the spare DualSense's PS button, then play via Remote Play.
Safety rules for rest/return are in `tap.py`.

## Done
- [x] Mac USB link to both arms, read-only mapping (port set via `ARM_PORT` or `.arm_port`)
- [x] Console boots from spare USB DualSense after clean shutdown + power cycle
- [x] First powered move (wrist ID 4, tiny, held on enable with no jump)
- [x] Camera frames via `capture.sh` (NexiGo, angled overhead view)
- [x] Rest pose: fully folded at base 1080, away from the target; never released in a raised pose
- [x] Safe sequence: lift → swing at travel height → hover → slow fixed-depth press → back → fold → release
- [x] Test button: 5/5 landed and released cleanly; slower approach: 3/3 clicked, gentle
- [x] Real DualSense: PS button found (`--find` contact 2999); `tap.py --contact 2999 --depth 30` woke the PS5
- [x] Ctrl+C stops pushing, lifts slowly, folds to rest, then releases

## Operating rule
- Leave the PS5 in **Rest Mode** with "Stay connected to the internet" and "Enable turning on PS5 from network". Remote Play wakes it; no arm motion in normal use.
- The arm is the fallback for a fully-off console (e.g. after a power outage). After an outage the console shows a "wasn't turned off properly" screen: tap, then try Remote Play and press OK there. If Remote Play can't connect, leave it. Never press blind, never test by pulling power.
- Outage detection: the controller PC's charger shares a strip with the PS5; Windows logs AC loss/restore (System log, Kernel-Power event 105).

## Next
- [x] Controller PC: Tailscale (unattended) + OpenSSH Server as auto services, key-only login (`ssh surface`); works over hotspot
- [x] Windows: `sts.py` + `tap.py` in `C:\Users\adity\arm-control` (venv + pyserial, `.arm_port` = COM3, follower serial 5AE6084807…). Read-only check OK; Ctrl+C over `ssh -tt` stops mid-move and parks; full tap (`--contact 2999 --depth 30`) from the Surface worked (2026-12-18)
  - Run from the Mac: `./surface-tap.sh --contact 2999 --depth 30` (or `--park-only`). The Surface starts tap.py as its own process (`windows/start_tap.ps1`, via WMI), so a dropped SSH connection can't kill it mid-move; the Mac only shows the log (`windows/follow_tap.ps1`) and reconnects if it drops. Ctrl+C once = STOP file → tap.py lifts, parks, releases; Ctrl+C again = stop watching. A second trigger while a run is active is refused (BUSY). Logs: `arm-control\logs` on the Surface. `--snap` is Mac-only.
  - Tested 2026-12-18: park-only; Ctrl+C mid-lift → parked; launcher killed mid-run → run still finished and released; duplicate trigger → BUSY.
- [x] Repeatability (2026-12-18, from the Surface): 10 taps all reached 3003–3004 (1-tick spread); `--find` contact 2999 before and after; temps ≤ 31 °C. Note `--find` holds the button ~8–10 s (DualSense power-off is a ~10 s hold) — don't use it with the PS5 in a state you care about.
- [x] Controller PC settings: UEFI battery limit, no sleep/hibernate on AC, USB selective suspend off (AC), updates paused to Jan 15, startup trimmed (Tailscale GUI + Defender kept); Python 3.12 installed
- [ ] Verify outage log: unplug the controller PC's charger 10 s → expect `AC=False` then `AC=True`
- [ ] Rehearsal: Rest Mode wake over hotspot; arm tap from fully off over SSH; forced reboot with no login still reachable

## Later / optional
- [ ] Camera snapshot at press and after park (pull over SSH); live stream only if needed
- [x] SSH drop mid-tap can't interrupt the run (detached launcher, see above)
- [ ] Hardening: measure press force with a kitchen scale, soft/spring tip, controller cradle, pre-tap camera check
- [ ] Bulletproof alternative: optocoupler across the PS button contacts, driven by the controller PC

## Known limits
- Wrist camera doesn't open through the hub (only 160×120); Claude's shell has no camera permission, so `capture.sh` uses Ghostty.
- A power cut mid-tap drops the arm ~1.5 cm onto the target at the tap angle.
- Contact is detected by position lag, not force; press depth is a calibrated fixed offset.
