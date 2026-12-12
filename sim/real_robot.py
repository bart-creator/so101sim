"""2-arm mode: the physical SO-101 follower + two USB cameras, behind the same interface as the sim (env.PickPlaceEnv):
reset / step / observe / state / images. Recording, training and evaluation then work unchanged on real data.

There is no automatic success check on a real table: the operator marks it with a key in the camera window.
"""
import time
import tkinter as tk

import cv2
import numpy as np
from lerobot.cameras.opencv.configuration_opencv import OpenCVCameraConfig
from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig
from PIL import Image, ImageTk

from env import CAM_H, CAM_W, JOINTS

class RealEnv:
    def __init__(self, cfg):
        """cfg: config.load() — ports, ids, cameras, the max step per tick (a jumping policy cannot slam the arm), PID."""
        cams = {n: OpenCVCameraConfig(index_or_path=cfg["cam_" + n], fps=cfg["cam_fps"], width=cfg["cam_width"], height=cfg["cam_height"])
                for n in ("front", "wrist")}
        self.robot = SO101Follower(SO101FollowerConfig(
            port=cfg["follower_port"], id=cfg["follower_id"], max_relative_target=cfg["max_step"], cameras=cams,
            position_p_coefficient=cfg["follower_p"], position_i_coefficient=cfg["follower_i"], position_d_coefficient=cfg["follower_d"]))
        self.robot.connect()  # uses the saved calibration (asks for one in the console if there is none)
        self.scenario, self._obs = "real", None

    def reset(self, seed=None, arm_action=None):
        """The operator rearranges the table; here the arm only walks to arm_action (capped per step by max_step from config)."""
        if arm_action is not None:
            for _ in range(90):  # <= 3 s; a gripper closed on an object may never get there
                if np.abs(self.state() - arm_action).max() < 2:
                    break
                self.step(arm_action)
                time.sleep(1 / 30)
        return self.observe()

    def step(self, target):
        self.robot.send_action({f"{j}.pos": float(v) for j, v in zip(JOINTS, target)})
        self._obs = None

    def _read(self):
        if self._obs is None:  # one read per control step (cameras: latest frame, non-blocking)
            self._obs = self.robot.get_observation()
        return self._obs

    def state(self):
        o = self._read()
        return np.array([o[f"{j}.pos"] for j in JOINTS], dtype=np.float32)

    def images(self):
        o = self._read()  # cameras run at their own resolution; the dataset/policy use the sim's 320x240
        return {n: cv2.resize(o[n], (CAM_W, CAM_H), interpolation=cv2.INTER_AREA) for n in ("front", "wrist")}

    def observe(self):
        return {"state": self.state(), "images": self.images()}

    def focus_xy(self):
        return None  # unknown on a real table

    def close(self):
        self.robot.disconnect()  # torque off: the arm goes limp, support it


class RealViewer:
    """Camera window that replaces the MuJoCo viewer in 2-arm mode: is_running() / sync(), keys as upper-case codes."""

    def __init__(self, env, key_callback=None, title="SO-101", help=""):
        self.env, self.running = env, True
        self.root = tk.Tk()
        self.root.title(title)
        tk.Label(self.root, text=help, font=("Segoe UI", 11), justify="left").pack(anchor="w", padx=8, pady=4)
        self.status = tk.Label(self.root, text="", font=("Segoe UI", 13, "bold"))
        self.status.pack(anchor="w", padx=8)
        self.label = tk.Label(self.root)
        self.label.pack()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        if key_callback:
            self.root.bind("<Key>", lambda e: key_callback(32 if e.keysym == "space" else ord(e.char.upper()) if e.char else 0))

    def set_status(self, text, color="black"):
        if self.running:
            self.status.configure(text=text, fg=color)

    def is_running(self):
        return self.running

    def sync(self):
        if not self.running:
            return
        im = self.env.images()
        img = Image.fromarray(np.concatenate([im["front"], im["wrist"]], 1))
        self.photo = ImageTk.PhotoImage(img.resize((img.width * 2, img.height * 2)))
        self.label.configure(image=self.photo)
        self.root.update()

    def close(self):
        self.running = False
        self.root.destroy()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        if self.running:
            self.close()
