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
}


def load():
    try:
        return {**DEFAULTS, **json.loads(PATH.read_text())}
    except (OSError, ValueError):  # no file yet or a broken one: defaults
        return dict(DEFAULTS)


def save(cfg):
    PATH.write_text(json.dumps({k: cfg[k] for k in DEFAULTS}, indent=1))
