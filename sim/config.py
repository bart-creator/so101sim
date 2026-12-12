"""Hardware settings of THIS machine (ports, arm ids, camera indices), kept in config.json at the repo root.
The web panel edits it; scripts use it as defaults for their command-line flags. Plain data, no heavy imports."""
import json
import sys
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "config.json"
WIN = sys.platform == "win32"
DEFAULTS = {
    "mode": "sim",  # sim = 1 arm (leader drives the simulator), real = 2 arms (leader drives a physical follower)
    "leader_port": "COM3" if WIN else "/dev/ttyACM0", "leader_id": "leader",
    "follower_port": "COM4" if WIN else "/dev/ttyACM1", "follower_id": "follower",
    "cam_front": 0, "cam_wrist": 1,  # OpenCV camera indices of the real cameras
    "cam_width": 640, "cam_height": 480, "cam_fps": 30,  # what the cameras capture (images are stored at 320x240)
    "max_step": 10.0,  # follower safety: max move per 30 Hz step, deg (gripper: % of range)
    "follower_p": 16, "follower_i": 0, "follower_d": 32,  # servo position PID written at connect (LeRobot defaults)
    "lang": "en",  # UI language: en | pl
}


def load():
    try:
        return {**DEFAULTS, **json.loads(PATH.read_text())}
    except (OSError, ValueError):  # no file yet or a broken one: defaults
        return dict(DEFAULTS)


def save(cfg):
    PATH.write_text(json.dumps({k: cfg[k] for k in DEFAULTS}, indent=1))
