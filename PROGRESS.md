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

## Next
- [ ] Real DualSense in a fixed holder, PS button under base 2221, thumbsticks below travel arc
- [ ] `tap.py --find` on the PS button, then depth 4 → up until it clicks (user watching)
- [ ] Full test: PS5 off → robot tap → console boots → Remote Play over hotspot → clean shutdown

## Later
- [ ] Run the same scripts on the Windows controller PC (COM port instead of `/dev/cu.*`)
- [ ] Remote trigger via authenticated remote desktop; one tap per trigger, no motion on startup/reconnect
- [ ] Rehearsal: controller PC sleep/restart, power-loss behavior, USB reconnect leaves arm still

## Known limits
- Wrist camera doesn't open through the hub (only 160×120); Claude's shell has no camera permission, so `capture.sh` uses Ghostty.
- A power cut mid-tap drops the arm ~1.5 cm onto the target at the tap angle.
- Contact is detected by position lag, not force; press depth is a calibrated fixed offset.
