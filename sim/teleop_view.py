"""Practice without recording. --robot sim: the leader drives the sim (R = new random scene in the 3D window).
--robot real: the leader drives the physical follower, the camera window shows what a dataset would record.
Same 30 Hz control loop as record.py. --check = headless smoke test, --no-cams = hide camera panel (sim)."""
import argparse
import time
import tkinter as tk

import mujoco.viewer
import numpy as np
from PIL import Image, ImageTk

import config
from env import LOOKS, NEW_LOOK, PickPlaceEnv
from leader_io import Leader
from scenarios import DEFAULT, SCENARIOS


class CamWindow:
    def __init__(self, scale=2):
        self.root = tk.Tk()
        self.root.title("cameras: front | wrist")
        self.scale = scale
        self.label = tk.Label(self.root)
        self.label.pack()
        self.closed = False
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def close(self):  # closing the camera window must not kill the session (the 3D window keeps running)
        self.closed = True
        self.root.destroy()

    def show(self, images):
        if self.closed:
            return
        img = Image.fromarray(np.concatenate([images["front"], images["wrist"]], 1))
        self.photo = ImageTk.PhotoImage(img.resize((img.width * self.scale, img.height * self.scale)))
        self.label.configure(image=self.photo)
        self.root.update()


def main():
    cfg = config.load()
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default=cfg["leader_port"], help="leader port")
    ap.add_argument("--robot", choices=["sim", "real"], default=cfg["mode"])
    ap.add_argument("--scenario", default=DEFAULT, choices=list(SCENARIOS))
    ap.add_argument("--look", default=NEW_LOOK, choices=list(LOOKS), help="camera look; new recordings use the default")
    ap.add_argument("--no-cams", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    leader = Leader(args.port, cfg["leader_id"])
    if args.robot == "real":
        from real_robot import RealEnv, RealViewer
        env = RealEnv(cfg["follower_port"], cfg["follower_id"], cfg["cam_front"], cfg["cam_wrist"])
        try:
            env.reset(arm_action=leader.read())  # walk the follower to the leader's pose before mirroring it
            with RealViewer(env, title="Ćwiczenie: lider -> follower", help="Follower naśladuje lidera. Zamknij okno, aby zakończyć.") as v:
                while v.is_running() and not args.check:
                    t = time.perf_counter()
                    env.step(leader.read())
                    v.sync()
                    time.sleep(max(0, 1 / 30 - (time.perf_counter() - t)))
            print(env.state().round(1))
        finally:
            leader.close()
            env.close()
        return
    env = PickPlaceEnv(scenario=args.scenario, look=args.look)
    env.reset(arm_action=leader.read())
    cams = None if args.no_cams else CamWindow()
    flags = {"reset": False}
    try:
        if args.check:
            for _ in range(30):
                env.step(leader.read())
            print(env.state().round(1))
            return
        with mujoco.viewer.launch_passive(
                env.model, env.data, key_callback=lambda k: flags.update(reset=True) if k in (ord("R"), ord("r")) else None) as v:
            print(f"{SCENARIOS[args.scenario]['label']}: {SCENARIOS[args.scenario]['goal']}  (R = new random scene)")
            last, frame = False, 0
            while v.is_running():
                t = time.perf_counter()
                if flags["reset"]:
                    flags["reset"] = False
                    env.reset(arm_action=leader.read())
                env.step(leader.read())
                frame += 1
                if cams:
                    cams.show(env.images())
                v.sync()
                if env.success() != last:
                    last = env.success()
                    print(f"success={last}")
                time.sleep(max(0, 1 / 30 - (time.perf_counter() - t)))
    finally:
        leader.close()


if __name__ == "__main__":
    main()
