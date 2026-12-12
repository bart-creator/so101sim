"""Self-check of the 2-arm mode without hardware: a fake follower + fake leader, then a scripted recording session
(SPACE, S) must leave a 1-episode dataset marked robot=real. Run: python test_real_robot.py"""
import sys
import tempfile
from pathlib import Path

import numpy as np

import leader_io
import real_robot
from dataset_io import dataset_robot
from env import JOINTS


class FakeFollower:
    def __init__(self, cfg):
        self.cfg, self.q = cfg, np.zeros(6)

    def connect(self):
        pass

    def disconnect(self):
        pass

    def get_observation(self):
        o = {f"{j}.pos": float(v) for j, v in zip(JOINTS, self.q)}
        o.update(front=np.zeros((480, 640, 3), np.uint8), wrist=np.full((480, 640, 3), 200, np.uint8))
        return o

    def send_action(self, a):  # like lerobot's max_relative_target
        t = np.array([a[f"{j}.pos"] for j in JOINTS])
        self.q += np.clip(t - self.q, -self.cfg.max_relative_target, self.cfg.max_relative_target)


class FakeLeader:
    def __init__(self, *a):
        pass

    def read(self):
        return np.array([45, -30, 20, 0, 0, 50.0], np.float32)

    def close(self):
        pass


real_robot.SO101Follower = FakeFollower
leader_io.Leader = FakeLeader

# 1) the follower walks to a target in capped steps, images come out at the dataset size
import config  # noqa: E402

env = real_robot.RealEnv(config.DEFAULTS)
obs = env.reset(arm_action=FakeLeader().read())
assert np.abs(obs["state"] - FakeLeader().read()).max() < 2, obs["state"]
assert obs["images"]["front"].shape == (240, 320, 3)


# 2) scripted recording: SPACE at frame 3, S (success) at frame 20, close the window once saved
class ScriptedViewer(real_robot.RealViewer):
    def __init__(self, env, key_callback=None, *a, **k):
        super().__init__(env, key_callback, *a, **k)
        self.n, self.cb = 0, key_callback

    def sync(self):
        self.n += 1
        {3: lambda: self.cb(32), 20: lambda: self.cb(ord("S")), 60: self.close}.get(self.n, lambda: None)()
        super().sync()


real_robot.RealViewer = ScriptedViewer
import record  # noqa: E402  (after the fakes are in place)

record.Leader = FakeLeader
root = Path(tempfile.mkdtemp()) / "real_test"
sys.argv = ["record.py", "--root", str(root), "--robot", "real", "--target", "5"]
record.main()
from lerobot.datasets.lerobot_dataset import LeRobotDataset  # noqa: E402

ds = LeRobotDataset("local/x", root=root)
assert ds.num_episodes == 1 and dataset_robot(root) == "real", (ds.num_episodes, dataset_robot(root))
assert ds[0]["observation.images.front"].shape == (3, 240, 320)
print("ok: 2-arm recording works,", ds.num_frames, "frames")
