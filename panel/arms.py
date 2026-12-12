"""Direct, light access to the two SO-101 arms for the panel: fast live pose, motor diagnostics, tuning and slow
manual moves. Talks to the Feetech STS3215 servos with scservo_sdk (comes with lerobot[feetech]).

The serial port stays open between requests (opening it per read made the live pose slow); close_all() hands the
ports to a job (recording, practice, calibration) that needs them.
"""
import json
import threading
import time
from pathlib import Path

JOINTS = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]
IDS = range(1, 7)
BAUD = 1_000_000
CALIB = Path.home() / ".cache" / "huggingface" / "lerobot" / "calibration"
CALIB_DIR = {"leader": CALIB / "teleoperators" / "so_leader", "follower": CALIB / "robots" / "so_follower"}
# STS3215 registers (address, size), checked against rustypot's sts3215 definition
R = {"p": (21, 1), "d": (22, 1), "i": (23, 1), "torque": (40, 1), "accel": (41, 1), "goal": (42, 2), "torque_limit": (48, 2),
     "lock": (55, 1), "pos": (56, 2)}
EEPROM = ("p", "d", "i")  # need Lock=0 to be written
WRITABLE = ("p", "d", "i", "torque", "accel", "torque_limit")
STATUS_BITS = {0: "napięcie", 1: "czujnik kąta", 2: "temperatura", 3: "prąd", 5: "przeciążenie"}
MOVE_STEP = 2.0  # deg per 30 Hz tick for manual moves (~60 deg/s): slow enough to stop by hand


def _sm(v, sign_bit):  # Feetech sign-magnitude -> int
    return -(v & ~(1 << sign_bit)) if v & (1 << sign_bit) else v


class Arm:
    def __init__(self, role, port, id):
        self.role, self.port_name, self.id = role, port, id
        self.port = self.ph = None
        self.lock = threading.Lock()
        self.cache = (0.0, None)
        self.target = None  # manual-move target in raw steps per motor id, walked to by the mover thread
        self.calib = self._load_calib()

    def _load_calib(self):
        f = CALIB_DIR[self.role] / f"{self.id}.json"
        try:
            return json.loads(f.read_text())
        except (OSError, ValueError):
            return None

    # ---- port
    def _open(self):
        if self.port is None:
            from scservo_sdk import PacketHandler, PortHandler
            p = PortHandler(self.port_name)
            if not (p.openPort() and p.setBaudRate(BAUD)):
                try:
                    p.closePort()
                except Exception:
                    pass
                raise OSError("Nie można otworzyć portu (zajęty przez inny program?).")
            self.port, self.ph = p, PacketHandler(0)

    def close(self):
        with self.lock:
            self.target = None
            if self.port is not None:
                try:
                    self.port.closePort()
                except Exception:
                    pass
            self.port = self.ph = None

    def _read(self, mid, addr, n):
        data, res, _ = self.ph.readTxRx(self.port, mid, addr, n)
        return data if res == 0 and len(data) == n else None

    def _write(self, mid, reg, val):
        addr, n = R[reg]
        f = self.ph.write1ByteTxRx if n == 1 else self.ph.write2ByteTxRx
        res, _ = f(self.port, mid, addr, int(val))
        return res == 0

    # ---- units (same as LeRobot: degrees around the middle of the calibrated range, gripper 0..100)
    def to_units(self, j, raw):
        c = self.calib and self.calib.get(j)
        if raw is None or not c:
            return None
        lo, hi = c["range_min"], c["range_max"]
        v = (raw - lo) / (hi - lo) * 100 if j == "gripper" else (raw - (lo + hi) / 2) * 360 / 4095
        return -v if c.get("drive_mode") else v

    def to_raw(self, j, v):
        c = self.calib[j]
        lo, hi = c["range_min"], c["range_max"]
        v = -v if c.get("drive_mode") else v
        raw = lo + v / 100 * (hi - lo) if j == "gripper" else (lo + hi) / 2 + v * 4095 / 360
        return int(round(min(max(raw, lo), hi)))  # never outside the calibrated range

    # ---- reads
    def pose(self, max_age=0.08):
        """Raw positions + LeRobot units of the 6 joints, cached briefly so several viewers share one bus read."""
        t, v = self.cache
        if time.time() - t < max_age and v is not None:
            return v
        with self.lock:
            self._open()
            raw = []
            for mid in IDS:
                d = self._read(mid, *R["pos"])
                raw.append(_sm(d[0] | d[1] << 8, 15) if d else None)
        v = {"raw": raw, "units": [self.to_units(j, r) for j, r in zip(JOINTS, raw)], "calibrated": self.calib is not None}
        self.cache = (time.time(), v)
        return v

    def diag(self):
        """Everything worth knowing per motor, read in two block reads each."""
        out = []
        with self.lock:
            self._open()
            for mid, j in zip(IDS, JOINTS):
                a, b = self._read(mid, 21, 3), self._read(mid, 40, 31)  # 21..23 PID, 40..70 runtime block
                if not (a and b):
                    out.append({"id": mid, "joint": j, "ok": False})
                    continue
                w = lambda addr: b[addr - 40] | b[addr - 39] << 8
                raw, status = _sm(w(56), 15), b[65 - 40]
                out.append({"id": mid, "joint": j, "ok": True, "raw": raw, "units": self.to_units(j, raw),
                            "speed": _sm(w(58), 15), "load": _sm(w(60), 10) / 10, "volt": b[62 - 40] / 10, "temp": b[63 - 40],
                            "current_ma": round(w(69) * 6.5), "moving": bool(b[66 - 40]), "torque": bool(b[0]), "accel": b[1],
                            "torque_limit": w(48) / 10, "p": a[0], "d": a[1], "i": a[2],
                            "errors": [n for bit, n in STATUS_BITS.items() if status >> bit & 1]})
        return out

    # ---- writes
    def write(self, reg, val, ids=IDS):
        if reg not in WRITABLE:
            raise ValueError(reg)
        with self.lock:
            self._open()
            bad = []
            for mid in ids:
                if reg in EEPROM:
                    self._write(mid, "lock", 0)
                ok = self._write(mid, reg, val)
                if reg in EEPROM:
                    self._write(mid, "lock", 1)
                if not ok:
                    bad.append(mid)
        if reg == "torque" and not val:
            self.target = None
        return bad

    def move_to(self, units):
        """Walk the joints to these LeRobot units at MOVE_STEP per tick (torque is switched on). units: {joint: value}."""
        if not self.calib:
            raise ValueError("Ramię nie jest skalibrowane.")
        cur = self.pose(0)["raw"]
        if None in cur:
            raise ValueError("Nie wszystkie serwa odpowiadają.")
        tgt = dict(zip(IDS, cur))
        for j, v in units.items():
            tgt[JOINTS.index(j) + 1] = self.to_raw(j, float(v))
        with self.lock:
            for mid, r in zip(IDS, cur):  # goal = present first, so enabling torque does not jump
                self._write(mid, "goal", r)
                self._write(mid, "torque", 1)
            self.goal = dict(zip(IDS, cur))
            self.target = tgt
        if not getattr(self, "_mover", None) or not self._mover.is_alive():
            self._mover = threading.Thread(target=self._run_mover, daemon=True)
            self._mover.start()

    def _run_mover(self):
        step = MOVE_STEP * 4095 / 360
        while self.target is not None:
            with self.lock:
                if self.target is None or self.port is None:
                    break
                done = True
                for mid, t in self.target.items():
                    g = self.goal[mid]
                    if g != t:
                        done = False
                        self.goal[mid] = g + max(-step, min(step, t - g))
                        self._write(mid, "goal", round(self.goal[mid]))
                if done:
                    self.target = None
            time.sleep(1 / 30)


class Arms:
    """The leader and follower of the current config; rebuilt when the config changes."""

    def __init__(self):
        self.arms, self.key = {}, None

    def get(self, role, cfg):
        key = (cfg["leader_port"], cfg["leader_id"], cfg["follower_port"], cfg["follower_id"])
        if key != self.key:
            self.close_all()
            self.key = key
        if role not in self.arms:
            self.arms[role] = Arm(role, cfg[f"{role}_port"], cfg[f"{role}_id"])
        return self.arms[role]

    def close_all(self):
        for a in self.arms.values():
            a.close()
        self.arms = {}


if __name__ == "__main__":  # self-check of the unit conversion (no hardware)
    a = Arm("leader", "X", "none")
    a.calib = {j: {"range_min": 1000, "range_max": 3000, "drive_mode": 0} for j in JOINTS}
    assert a.to_units("shoulder_pan", 2000) == 0 and abs(a.to_units("shoulder_pan", 3000) - 87.9) < 0.1
    assert a.to_units("gripper", 1500) == 25 and a.to_raw("gripper", 25) == 1500
    assert a.to_raw("elbow_flex", 30) == 2341 and a.to_raw("elbow_flex", 500) == 3000  # clamped to the range
    assert _sm(0x8005, 15) == -5 and _sm(5, 15) == 5
    print("ok")
