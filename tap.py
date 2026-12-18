"""One PS tap, start and end in the PARK pose (base turned aside, elbow folded = rests on mat beside target).

usage: python tap.py [--park-only] [--snap f.png] [--depth N]
  --park-only: just move from wherever it is to PARK and release (no tap).
Sequence: hold all at present -> elbow HOVER -> pan TARGET -> elbow CONTACT+DEPTH (weak)
          -> elbow HOVER -> pan PARK -> elbow FOLD -> torque off.
Never releases in a raised pose unless a move fails.

Rest rules:
 1. Rest = fully folded at PAN_PARK, away from the controller. Torque off only there.
 2. Return order is always: lift to TRAVEL -> swing base -> fold. Never swing low, never fold over the controller.
 3. Fold gently (PRESS_TLIM); if blocked, report PARK BLOCKED instead of pushing.
 4. Any error -> same return order. Only if that fails is torque cut where it is.
 5. Keep the controller outside the folded footprint at PAN_PARK and below the TRAVEL arc.
 6. Move only on an explicit trigger. Refuse to tap unless starting from rest.
"""
import sys, time, subprocess
from sts import Bus

PAN_TARGET, PAN_PARK = 2221, 1080   # park ~100 deg away, gripper off the mat
HOVER, CONTACT, FOLD = 2900, 2966, 3060
TRAVEL = 2700   # elbow height for all base swings (well above the target)
DEPTH_MAX = 15
IDS = (1, 2, 3, 4, 5)
TLIM = {1: 300, 2: 500, 3: 400, 4: 150, 5: 250}
PRESS_TLIM = 180
SPEED, ACCEL, LOAD_ABORT = 120, 5, 350

a = sys.argv[1:]
park_only = "--park-only" in a
snap = a[a.index("--snap") + 1] if "--snap" in a else None
depth = int(a[a.index("--depth") + 1]) if "--depth" in a else 10
assert 0 <= depth <= DEPTH_MAX

b = Bus(allow_write=True)
cur = {i: b.read(i, "pos") for i in IDS}
goal = dict(cur)


def go(i, v, t_max=4.0, tol=12):
    goal[i] = v
    b.write(i, "goal", v)
    end = time.time() + t_max
    while time.time() < end:
        p = b.read(i, "pos")
        loads = {j: b.read(j, "load") for j in IDS}
        if any(abs(l) > LOAD_ABORT for l in loads.values()):
            raise RuntimeError(f"load abort {loads}")
        if abs(p - v) <= tol:
            break
        time.sleep(0.02)
    print(f"ID{i} -> {v}: {p}  load {loads[i]}")
    return p


def to_park():
    b.write(3, "torque_limit", TLIM[3])
    go(3, TRAVEL)
    go(1, PAN_PARK, t_max=12.0)
    b.write(3, "torque_limit", PRESS_TLIM)   # gentle fold: gravity does the work
    p = go(3, FOLD)
    if FOLD - p > 25:
        print(f"PARK BLOCKED: elbow stopped at {p}, something under the park spot")


enabled = False
try:
    print("start", cur)
    for i in IDS:
        assert b.read(i, "torque") == 0
        b.write(i, "torque_limit", TLIM[i]); b.write(i, "accel", ACCEL)
        b.write(i, "goal_speed", SPEED); b.write(i, "goal", cur[i])
    for i in IDS:
        b.write(i, "torque", 1)
    enabled = True
    time.sleep(0.4)
    assert all(abs(b.read(i, "pos") - cur[i]) <= 20 for i in IDS), "unexpected motion on enable"

    if not park_only:
        if abs(cur[1] - PAN_PARK) > 30 or cur[3] < FOLD - 40:
            raise SystemExit("not starting from PARK; run with --park-only first")
        go(3, TRAVEL)
        go(1, PAN_TARGET, t_max=12.0, tol=6)
        go(3, HOVER)
        b.write(3, "torque_limit", PRESS_TLIM)
        if "--find" in a:   # slow search for the touch point; never deeper than FOLD
            g = HOVER
            while g + 4 <= FOLD:
                g += 4
                p = go(3, g, t_max=1.0, tol=2)
                if g - p > 20:
                    print(f"TOUCH at goal {g} pos {p}")
                    break
            else:
                print("no touch before FOLD")
            if snap:
                subprocess.run(["./capture.sh", snap])
            raise SystemExit("find done")
        b.write(3, "goal_speed", 60)          # slow final approach: softer impact
        p = go(3, CONTACT + depth, t_max=3.0, tol=3)
        b.write(3, "goal_speed", SPEED)
        if snap:
            subprocess.run(["./capture.sh", snap])
        time.sleep(0.3)
        print(f"PRESS goal {CONTACT + depth} reached {p}")
    to_park()
except BaseException as e:
    print("ERROR:", e)
    if enabled:
        try:
            to_park()
        except Exception as e2:
            print("park failed:", e2)
finally:
    for i in IDS:
        try:
            b.write(i, "torque", 0)
        except Exception as e:
            print("torque off failed", i, e)
    time.sleep(0.5)
    print("released; end", {i: b.read(i, "pos") for i in IDS},
          "temps", {i: b.read(i, "temp") for i in IDS})
    b.close()
