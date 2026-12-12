"""Contact sheet of one dataset episode: 5 frames x (front, wrist). Usage: preview.py <dataset_root> <episode> <out.png>"""
import sys

import numpy as np
from PIL import Image

from lerobot.datasets.lerobot_dataset import LeRobotDataset

root, ep, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
ds = LeRobotDataset("local/so101_sim_pickplace", root=root)
df = ds.hf_dataset.to_pandas()
idx = df.index[df.episode_index == ep].to_numpy()
sel = idx[np.linspace(0, len(idx) - 1, 5).astype(int)]
rows = [np.concatenate([(ds[int(i)][f"observation.images.{cam}"].permute(1, 2, 0).numpy() * 255).astype(np.uint8) for i in sel], 1)
        for cam in ("front", "wrist")]
Image.fromarray(np.concatenate(rows, 0)).save(out)
