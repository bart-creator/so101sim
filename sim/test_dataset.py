"""Dry run: write 2 short random episodes with the real schema, reload, print what training will see."""
import shutil, sys, tempfile
import numpy as np
from env import PickPlaceEnv
from dataset_io import open_dataset, frame
from lerobot.datasets.lerobot_dataset import LeRobotDataset

root = tempfile.mkdtemp(prefix="so101_ds_") + "/ds"
env = PickPlaceEnv(); ds = open_dataset(root)
rng = np.random.default_rng(0)
for ep in range(2):
    obs = env.reset(seed=ep)
    for _ in range(40):
        a = obs["state"] + rng.normal(0, 2, 6)
        ds.add_frame(frame(obs, a)); env.step(a); obs = env.observe()
    ds.save_episode(parallel_encoding=False)
ds.finalize()
r = LeRobotDataset("local/so101_sim_pickplace", root=root)
item = r[0]
print("episodes", r.num_episodes, "frames", r.num_frames, "fps", r.fps)
for k, v in item.items():
    print(f"  {k}: {tuple(v.shape) if hasattr(v,'shape') else v}")
shutil.rmtree(root, ignore_errors=True)
