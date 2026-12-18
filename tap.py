"""One PS tap, start and end in the PARK pose (base turned aside, elbow folded = rests on mat beside target).

usage: python tap.py [--park-only] [--snap f.png] [--depth N]
  --park-only: just move from wherever it is to PARK and release (no tap).
  STOP file: creating STOP next to this script acts like Ctrl+C (used when run detached
             on Windows, where the SSH session can't deliver Ctrl+C; see surface-tap.sh).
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
import os, sys, time, subprocess, signal
from sts import Bus

PAN_TARGET, PAN_PARK = 2221, 1080   # park ~100 deg away, gripper off the mat
HOVER, CONTACT, FOLD = 2900, 2966, 3060
TRAVEL = 2700   # elbow height for all base swings (well above the target)
DEPTH_MAX = 30   # relative to a --find contact, which is already ~20 ticks into the press
IDS = (1, 2, 3, 4, 5)
TLIM = {1: 300, 2: 500, 3: 400, 4: 150, 5: 250}
PRESS_TLIM = 180
SPEED, ACCEL, LOAD_ABORT = 120, 5, 350

STOP_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "STOP")
recovering = False   # once True, a STOP request is ignored (recovery must not be interrupted)
if os.path.exists(STOP_FILE):
    os.remove(STOP_FILE)   # stale request from an earlier run

a = sys.argv[1:]
park_only = "--park-only" in a
snap = a[a.index("--snap") + 1] if "--snap" in a else None
depth = int(a[a.index("--depth") + 1]) if "--depth" in a else 4   # safe default; pass --depth explicitly
assert 0 <= depth <= DEPTH_MAX
contact = int(a[a.index("--contact") + 1]) if "--contact" in a else CONTACT
assert HOVER < contact < FOLD

b = Bus(allow_write=True)
cur = {i: b.read(i, "pos") for i in IDS}
goal = dict(cur)


spd = {i: SPEED for i in IDS}


def set_speed(i, v):
    spd[i] = v
    b.write(i, "goal_speed", v)


def go(i, v, t_max=None, tol=12):
    """Move one joint; time limit scales with distance and current speed unless given."""
    goal[i] = v
    start_p = b.read(i, "pos")
    b.write(i, "goal", v)
    if t_max is None:
        t_max = abs(v - start_p) / spd[i] * 1.6 + 2.0
    end = time.time() + t_max
    while time.time() < end:
        if not recovering and os.path.exists(STOP_FILE):
            raise KeyboardInterrupt   # remote stop request: same path as Ctrl+C
        p = b.read(i, "pos")
        loads = {j: b.read(j, "load") for j in IDS}
        if any(abs(l) > LOAD_ABORT for l in loads.values()):
            raise RuntimeError(f"load abort {loads}")
        if abs(p - v) <= tol:
            break
        time.sleep(0.02)
    print(f"ID{i} -> {v}: {p}  load {loads[i]}")
    return p


def stop_pushing():
    """Ctrl+C: immediately aim the elbow 40 ticks up from where it is (stops pressing), slowly."""
    p = b.read(3, "pos")
    set_speed(3, 40)
    go(3, max(TRAVEL, p - 40))


def to_park(slow=False):
    if slow:
        for i in IDS:
            set_speed(i, 60)
    b.write(3, "torque_limit", TLIM[3])
    go(3, TRAVEL)
    go(1, PAN_PARK)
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
        go(1, PAN_TARGET, tol=6)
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
        set_speed(3, 60)                      # slow final approach: softer impact
        p = go(3, contact + depth, t_max=3.0, tol=3)
        set_speed(3, SPEED)
        if snap:
            subprocess.run(["./capture.sh", snap])
        time.sleep(0.3)
        print(f"PRESS goal {contact + depth} reached {p}")
    to_park()
except BaseException as e:
    recovering = True
    signal.signal(signal.SIGINT, signal.SIG_IGN)   # recovery must not be interrupted
    stopped = isinstance(e, KeyboardInterrupt)
    if stopped:
        print("\nSTOP: lifting off and returning slowly to rest. (Ctrl+C now ignored;"
              " unplugging the 12V supply is the hard stop, but the arm then drops where it is.)")
    elif isinstance(e, SystemExit):
        print(e)
    else:
        print("ERROR:", e)
    if enabled:
        try:
            if stopped:
                stop_pushing()
            to_park(slow=stopped)
        except Exception as e2:
            print("park failed:", e2)
finally:
    if os.path.exists(STOP_FILE):
        os.remove(STOP_FILE)
    for i in IDS:
        try:
            b.write(i, "torque", 0)
        except Exception as e:
            print("torque off failed", i, e)
    time.sleep(0.5)
    print("released; end", {i: b.read(i, "pos") for i in IDS},
          "temps", {i: b.read(i, "temp") for i in IDS})
    b.close()
