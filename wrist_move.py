"""Move only ID 4 (wrist flex) by a small relative amount, then return and release.

usage: python wrist_move.py DELTA [HOLD_S]
  DELTA in ticks, |DELTA| <= 300. Negative = up (in the measured pose).
Always ends with torque off on ID 4, even on error / Ctrl-C.
"""
import sys, time
from sts import Bus

ID = 4
LO, HI = 842, 3145          # configured limits, plus margin below
MARGIN = 60
TORQUE_LIMIT = 250          # of 1000
ACCEL = 10
SPEED = 300                 # ticks/s

delta = int(sys.argv[1])
hold = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
assert abs(delta) <= 300, "delta too large"

b = Bus(allow_write=True)
log = []
try:
    start = b.read(ID, "pos")
    target = start + delta
    assert LO + MARGIN <= target <= HI - MARGIN, f"target {target} near limits"
    assert b.read(ID, "torque") == 0
    print(f"start {start} -> target {target}")

    b.write(ID, "torque_limit", TORQUE_LIMIT)
    b.write(ID, "accel", ACCEL)
    b.write(ID, "goal_speed", SPEED)
    b.write(ID, "goal", start)          # hold exactly where it is
    b.write(ID, "torque", 1)
    time.sleep(0.3)
    p = b.read(ID, "pos"); print("held at", p)
    assert abs(p - start) <= 15, "unexpected motion on enable"

    def go(goal, t_max=2.0):
        b.write(ID, "goal", goal)
        end = time.time() + t_max
        while time.time() < end:
            p, l = b.read(ID, "pos"), b.read(ID, "load")
            log.append((round(time.time(), 2), goal, p, l))
            if abs(p - goal) <= 8:
                break
            time.sleep(0.03)
        print(f"goal {goal}: pos {p} load {l}")
        return p

    go(target)
    time.sleep(hold)
    go(start)
finally:
    try:
        b.write(ID, "torque", 0)
        print("torque off; final pos", b.read(ID, "pos"), "temp", b.read(ID, "temp"))
    finally:
        b.close()
    if log:
        print("max |load|", max(abs(x[3]) for x in log))
