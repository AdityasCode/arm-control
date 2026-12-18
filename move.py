"""Hold IDs 1-5 at their present pose, apply relative moves, hold, return, release.

usage: python move.py "3:-60 4:+20" [HOLD_S] [--snap file.png]
  ID 6 (gripper) is never powered. |delta| <= 300 per joint.
  --probe N: after the move, step ID 4 by N ticks repeatedly until load jumps (contact), then lift.
Ends by returning to the start pose, then torque off on all.
"""
import sys, time, subprocess
from sts import Bus

LIMITS = {1: (813, 3512), 2: (839, 3222), 3: (868, 3089), 4: (842, 3145), 5: (0, 4095)}
TLIM = {1: 300, 2: 500, 3: 400, 4: 150, 5: 250}   # wrist is the presser: kept weak
MARGIN, SPEED, ACCEL = 20, 120, 5
LOAD_ABORT = 350          # of 1000, any joint: abort + return

args = sys.argv[1:]
snap = args[args.index("--snap") + 1] if "--snap" in args else None
probe = int(args[args.index("--probe") + 1]) if "--probe" in args else 0
PID = int(args[args.index("--pid") + 1]) if "--pid" in args else 4      # joint to probe with
PRANGE = int(args[args.index("--prange") + 1]) if "--prange" in args else 300
assert PID in (3, 4) and PRANGE <= 500
LAG = int(args[args.index("--lag") + 1]) if "--lag" in args else 60
TAP = int(args[args.index("--tap") + 1]) if "--tap" in args else 0      # calibrated contact pos of ID 3
DEPTH = int(args[args.index("--depth") + 1]) if "--depth" in args else 0
assert 0 <= DEPTH <= 15
toks = args[0].split() if args and not args[0].startswith("--") else []
deltas = {int(t.split(":")[0]): int(t.split(":")[1]) for t in toks if ":" in t}
absol = {int(t.split("=")[0]): int(t.split("=")[1]) for t in toks if "=" in t}
hold = float(args[1]) if len(args) > 1 and not args[1].startswith("--") else 1.0
assert all(i in LIMITS and abs(d) <= 300 for i, d in deltas.items())

b = Bus(allow_write=True)
ids = list(LIMITS)
start = {i: b.read(i, "pos") for i in ids}
target = {i: absol.get(i, start[i] + deltas.get(i, 0)) for i in ids}
for i in set(deltas) | set(absol):
    lo, hi = LIMITS[i]
    assert lo + MARGIN <= target[i] <= hi - MARGIN, f"ID{i} target {target[i]} near limit"


def go(goal, t_max=3.0, tol=12):
    for i in ids:
        b.write(i, "goal", goal[i])
    end = time.time() + t_max
    while time.time() < end:
        pos = {i: b.read(i, "pos") for i in ids}
        load = {i: b.read(i, "load") for i in ids}
        bad = [i for i in ids if abs(load[i]) > LOAD_ABORT]
        if bad:
            raise RuntimeError(f"load abort {bad} {load}")
        if all(abs(pos[i] - goal[i]) <= tol for i in ids):
            break
        time.sleep(0.02)
    print("goal", goal, "\n pos", pos, "\n load", load)
    return pos, load


enabled = False
try:
    print("start", start)
    for i in ids:
        assert b.read(i, "torque") == 0
        b.write(i, "torque_limit", TLIM[i]); b.write(i, "accel", ACCEL)
        b.write(i, "goal_speed", SPEED); b.write(i, "goal", start[i])
    for i in ids:
        b.write(i, "torque", 1)
    enabled = True
    time.sleep(0.4)
    now = {i: b.read(i, "pos") for i in ids}
    print("held", now)
    assert all(abs(now[i] - start[i]) <= 20 for i in ids), "unexpected motion on enable"

    go(target)
    if snap and probe:
        subprocess.run(["./capture.sh", snap.replace('.png','_pre.png')])
    if TAP:
        b.write(3, "torque_limit", 180)
        g = dict(target); g[3] = TAP + DEPTH
        lo, hi = LIMITS[3]; assert lo + MARGIN <= g[3] <= hi - MARGIN
        pos, load = go(g, 2.0, tol=3)
        print(f"TAP goal {g[3]} reached {pos[3]} load {load[3]}")
        if snap:
            subprocess.run(["./capture.sh", snap])
        time.sleep(hold)
        go(target)
    if probe:
        P = PID
        b.write(P, "torque_limit", 180)   # presser joint kept weak during the probe
        prev = b.read(P, "load")
        g = dict(target)
        for _ in range(int(PRANGE / abs(probe))):
            g[P] += probe
            lo, hi = LIMITS[P]
            if not lo + MARGIN <= g[P] <= hi - MARGIN:
                print("probe hit limit"); break
            pos, load = go(g, 1.0, tol=4)
            if abs(load[P] - prev) > 80 or abs(pos[P] - g[P]) > LAG:
                print(f"CONTACT ID{P} at goal {g[P]} pos {pos[P]} load {load[P]} (prev {prev})")
                break
            prev = load[P]
        else:
            print("probe: no contact")
        if snap:
            subprocess.run(["./capture.sh", snap])
        time.sleep(hold)
        go(target)
    else:
        if snap:
            subprocess.run(["./capture.sh", snap])
        time.sleep(hold)
finally:
    if enabled:
        try:
            go(start)
        except Exception as e:
            print("return failed:", e)
    for i in ids:
        try:
            b.write(i, "torque", 0)
        except Exception as e:
            print("torque off failed", i, e)
    print("released; end", {i: b.read(i, "pos") for i in ids},
          "temps", {i: b.read(i, "temp") for i in ids})
    b.close()
