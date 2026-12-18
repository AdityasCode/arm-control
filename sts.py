"""Minimal Feetech STS3215 (protocol 0) helper for the SO-101 follower.

Reads are always allowed. Writes require Bus(..., allow_write=True).
DRY=1 env var prints write packets instead of sending them.
"""
import os, sys, time
import serial

# Follower serial port: $ARM_PORT, else the first line of .arm_port (git-ignored).
_pf = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".arm_port")
PORT = os.environ.get("ARM_PORT") or (open(_pf).read().strip() if os.path.exists(_pf) else None)
BAUD = 1_000_000

# register: (address, length)
REG = {
    "model": (3, 2), "min": (9, 2), "max": (11, 2), "mode": (33, 1),
    "torque": (40, 1), "accel": (41, 1), "goal": (42, 2), "goal_time": (44, 2),
    "goal_speed": (46, 2), "torque_limit": (48, 2), "lock": (55, 1),
    "pos": (56, 2), "speed": (58, 2), "load": (60, 2), "volt": (62, 1),
    "temp": (63, 1), "status": (65, 1), "moving": (66, 1), "current": (69, 2),
}


def _pkt(id_, instr, params):
    body = [id_, len(params) + 2, instr, *params]
    return bytes([0xFF, 0xFF, *body, (~sum(body)) & 0xFF])


def _signed(v, bit=15):
    return -(v & ((1 << bit) - 1)) if v & (1 << bit) else v


class Bus:
    def __init__(self, port=PORT, allow_write=False):
        if not port:
            raise SystemExit("Set ARM_PORT or put the follower's serial port in .arm_port")
        self.allow_write = allow_write
        self.dry = os.environ.get("DRY") == "1"
        self.s = serial.Serial(port, BAUD, timeout=0.05)
        time.sleep(0.1)
        self.s.reset_input_buffer()

    def close(self):
        self.s.close()

    def _xfer(self, pkt, n_reply):
        self.s.reset_input_buffer()
        self.s.write(pkt)
        buf = b""
        end = time.time() + 0.2
        while time.time() < end:
            buf += self.s.read(64)
            i = buf.find(b"\xff\xff" + bytes([pkt[2]]))
            # skip our own echo if present
            while i >= 0 and buf[i:i + len(pkt)] == pkt:
                i = buf.find(b"\xff\xff" + bytes([pkt[2]]), i + len(pkt))
            if i >= 0 and len(buf) >= i + 6 + n_reply:
                fr = buf[i:i + 6 + n_reply]
                if (sum(fr[2:-1]) + fr[-1]) & 0xFF == 0xFF:
                    return fr[4], fr[5:5 + n_reply]
        return None

    def read(self, id_, name):
        addr, n = REG[name]
        for _ in range(2):
            r = self._xfer(_pkt(id_, 0x02, [addr, n]), n)
            if r:
                err, d = r
                v = d[0] | (d[1] << 8 if n == 2 else 0)
                if name in ("pos", "speed", "load"):
                    v = _signed(v, 15 if name != "load" else 10)
                return v
        raise IOError(f"no reply id {id_} {name}")

    def write(self, id_, name, value):
        assert 1 <= id_ <= 6, "no broadcast writes"
        if not self.allow_write:
            raise PermissionError("bus opened read-only")
        addr, n = REG[name]
        data = [value & 0xFF] + ([(value >> 8) & 0xFF] if n == 2 else [])
        pkt = _pkt(id_, 0x03, [addr, *data])
        if self.dry:
            print(f"DRY write id{id_} {name}@{addr}={value} pkt={pkt.hex(' ')}")
            return
        r = self._xfer(pkt, 0)
        if r is None:
            raise IOError(f"no ack id {id_} {name}")
        if r[0]:
            raise IOError(f"servo error {r[0]} id {id_} {name}")

    def snapshot(self, ids=range(1, 7)):
        out = {}
        for i in ids:
            out[i] = {k: self.read(i, k) for k in
                      ("pos", "goal", "torque", "torque_limit", "accel",
                       "goal_speed", "volt", "temp", "load", "status", "moving")}
        return out


if __name__ == "__main__":
    b = Bus()
    try:
        for i, r in b.snapshot().items():
            print(i, r)
    finally:
        b.close()
