"""LeRobot dataset schema for the sim task. Used by recording (stage 3); training (stage 4) and policy
evaluation (stage 5) rely on exactly these key names."""
from pathlib import Path

import numpy as np
from lerobot.datasets.lerobot_dataset import LeRobotDataset

from env import CAM_H, CAM_W, CAMERAS, DEFAULT_LOOK, JOINTS
from scenarios import DEFAULT, SCENARIOS

FPS = 30
TASK = "Pick up the cube and put it in the bin"
NAMES = [f"{j}.pos" for j in JOINTS]
FEATURES = {
    "observation.state": {"dtype": "float32", "shape": (6,), "names": NAMES},
    "action": {"dtype": "float32", "shape": (6,), "names": NAMES},
    **{f"observation.images.{c}": {"dtype": "video", "shape": (CAM_H, CAM_W, 3), "names": ["height", "width", "channels"]}
       for c in CAMERAS},
}


def open_dataset(root, repo_id="local/so101_sim_pickplace", robot_type="so101_sim"):
    """Create the dataset, or resume it if it already exists (info.json present)."""
    root = Path(root)
    if (root / "meta" / "info.json").exists():
        return LeRobotDataset.resume(repo_id, root=root, image_writer_threads=4)
    return LeRobotDataset.create(repo_id, FPS, FEATURES, root=root, robot_type=robot_type, use_videos=True,
                                 image_writer_threads=4)


def dataset_scenario(root):
    """Scenario a dataset was recorded in (scenario.txt next to it); datasets from before scenarios are pick-and-place."""
    f = Path(root) / "scenario.txt"
    return f.read_text().strip() if f.exists() else DEFAULT


def set_scenario(root, scenario):
    (Path(root) / "scenario.txt").write_text(scenario)


def dataset_look(root):
    """Camera/lighting look a dataset was recorded with (look.txt); datasets from before looks were recorded with v1."""
    f = Path(root) / "look.txt"
    return f.read_text().strip() if f.exists() else DEFAULT_LOOK


def set_look(root, look):
    (Path(root) / "look.txt").write_text(look)


def dataset_robot(root):
    """'sim' (1 arm: leader + simulator) or 'real' (2 arms: leader + physical follower); older datasets are sim."""
    f = Path(root) / "robot.txt"
    return f.read_text().strip() if f.exists() else "sim"


def set_robot(root, robot):
    (Path(root) / "robot.txt").write_text(robot)


def frame(obs, action, task=TASK):
    f = {"observation.state": obs["state"].astype(np.float32), "action": np.asarray(action, np.float32), "task": task}
    for c, img in obs["images"].items():
        f[f"observation.images.{c}"] = img
    return f
