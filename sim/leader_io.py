"""Physical SO-101 leader -> 6-vector in dataset units (deg x5, gripper 0..100)."""
import time

import numpy as np
from lerobot.teleoperators.so_leader import SO101Leader, SO101LeaderConfig

from env import JOINTS


MAX_STREAK = 15  # consecutive failed reads tolerated (30 Hz)


class Leader:
    def __init__(self, port, id="leader"):
        self.dev = SO101Leader(SO101LeaderConfig(port=port, id=id, num_read_retries=5))
        for attempt in range(5):  # the CH343 link occasionally times out on the first reads
            try:
                self.dev.connect()  # uses the saved calibration
                break
            except (ConnectionError, RuntimeError, OSError) as e:
                if attempt == 4:
                    raise
                print(f"leader connect failed ({e}); retrying...")
                try:
                    self.dev.disconnect()
                except Exception:
                    pass
                time.sleep(0.5)
        self.last, self.errors, self.streak = None, 0, 0

    def read(self):
        # a USB hiccup must not kill a recording session: hold the previous reading
        try:
            a = self.dev.get_action()
            self.last = np.array([a[f"{j}.pos"] for j in JOINTS], dtype=np.float32)
            self.streak = 0
        except (ConnectionError, RuntimeError, OSError) as e:
            self.errors += 1
            self.streak += 1
            if self.last is None or self.streak > MAX_STREAK:  # ~0.5 s of dead link: stop instead of recording frozen frames
                raise
            if self.errors % 50 == 1:
                print(f"leader read failed ({self.errors}x), holding last pose: {e}")
        return self.last

    def close(self):
        self.dev.disconnect()
