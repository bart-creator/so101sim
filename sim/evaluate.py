"""Stage 5: run a trained policy in the sim. It sees only the two camera images + joint state (same keys as the dataset).

python evaluate.py --checkpoint ..\\outputs\\<run>\\checkpoints\\<step>\\pretrained_model --episodes 20
Add --view to watch in the MuJoCo window. Success = the scenario's goal reached within --max-seconds.
A dataset recorded with 2 arms (robot.txt = real) runs the policy on the PHYSICAL follower instead: before each episode
set up the table and press SPACE in the camera window, then S = success / F = fail (timeout = fail).
"""
import argparse
import json
import os
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import torch

import config
from i18n import tr
from dataset_io import FEATURES, dataset_look, dataset_robot, dataset_scenario
from env import PickPlaceEnv
from lerobot.policies.act.modeling_act import ACTPolicy
from lerobot.policies.factory import make_pre_post_processors

ROOT = Path(__file__).resolve().parents[1]


def start_pose(dataset_root):
    """Mean first-frame joint state of the demos: the policy starts where demonstrations started.
    Reads the parquet files directly and skips unreadable ones (a running recording leaves one unfinished)."""
    import glob
    import pandas as pd
    parts = []
    for f in glob.glob(str(Path(dataset_root) / "data" / "*" / "*.parquet")):
        try:
            parts.append(pd.read_parquet(f, columns=["frame_index", "observation.state"]))
        except Exception:
            pass
    df = pd.concat(parts)
    return np.stack(df[df.frame_index == 0]["observation.state"]).mean(0)


def to_batch(obs, device):
    b = {"observation.state": torch.from_numpy(obs["state"]).float()[None]}
    for cam, img in obs["images"].items():  # HWC uint8 -> 1xCxHxW float in [0,1], like the dataset loader
        b[f"observation.images.{cam}"] = torch.from_numpy(img).permute(2, 0, 1).float()[None] / 255.0
    return {k: v.to(device) for k, v in b.items()}


_ctl = {"t": 0.0, "v": False}


def finish_requested():
    """The web panel asks for an early finish through the JSON file in env PANEL_CONTROL (read at most once a second)."""
    path = os.environ.get("PANEL_CONTROL")
    if path and time.time() - _ctl["t"] > 1.0:
        _ctl["t"] = time.time()
        try:
            _ctl["v"] = bool(json.loads(Path(path).read_text()).get("finish"))
        except (OSError, ValueError):
            pass
    return _ctl["v"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--checkpoint", required=True, help="path to .../pretrained_model")
    ap.add_argument("--dataset-root", default=str(ROOT / "datasets" / "so101_pickplace"))
    ap.add_argument("--episodes", type=int, default=20)
    ap.add_argument("--max-seconds", type=float, default=20)
    ap.add_argument("--seed", type=int, default=1000, help="scene seeds seed..seed+episodes-1, distinct from training scenes")
    ap.add_argument("--view", action="store_true")
    ap.add_argument("--json", help="write the results to this file (used by the web panel)")
    args = ap.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    policy = ACTPolicy.from_pretrained(args.checkpoint).to(device).eval()
    pre, post = make_pre_post_processors(policy.config, pretrained_path=args.checkpoint)
    # fail early if the policy was trained on different keys than the sim provides
    expect = set(policy.config.input_features)
    assert expect == {k for k in FEATURES if k.startswith("observation.")}, f"policy inputs {expect} != sim observations"
    start = start_pose(args.dataset_root)

    scenario = dataset_scenario(args.dataset_root)  # the scene the policy was trained on
    real = dataset_robot(args.dataset_root) == "real"
    keys = {"start": False, "ok": False, "fail": False}
    viewer = None
    if real:
        from real_robot import RealEnv, RealViewer
        cfg = config.load()
        env = RealEnv(cfg)
        on_key = lambda k: keys.update({32: {"start": True}, ord("S"): {"ok": True}, ord("F"): {"fail": True}}.get(k, {}))
        viewer = RealViewer(env, on_key, tr("Model test on the follower"),
                            tr("SPACE = start attempt   S = success   F = fail   (close window = end)"))
    else:
        env = PickPlaceEnv(scenario=scenario, look=dataset_look(args.dataset_root))
        if args.view:
            import mujoco.viewer
            viewer = mujoco.viewer.launch_passive(env.model, env.data)
    wins, times, per_ep = 0, [], []

    def save():  # also called after every episode, so an early finish or a kill keeps what was measured
        if args.json and per_ep:
            Path(args.json).parent.mkdir(parents=True, exist_ok=True)
            Path(args.json).write_text(json.dumps({
                "date": datetime.now().isoformat(timespec="seconds"), "checkpoint": str(args.checkpoint), "episodes": len(per_ep),
                "total": args.episodes, "scenario": scenario, "partial": len(per_ep) < args.episodes, "successes": wins, "rate": wins / len(per_ep),
                "max_seconds": args.max_seconds, "robot": "real" if real else "sim", "per_episode": per_ep}, indent=1))

    stopped = False
    for ep in range(args.episodes):
        obs = env.reset(seed=args.seed + ep, arm_action=start)
        if real:  # the operator sets up the table, then starts the episode
            keys.update(start=False, ok=False, fail=False)
            viewer.set_status(tr("Attempt {}/{}: set up the scene and press SPACE", ep + 1, args.episodes))
            while not keys["start"] and viewer.is_running() and not finish_requested():
                viewer.sync()
                time.sleep(1 / 30)
            if not viewer.is_running() or finish_requested():
                stopped = True
                break
            viewer.set_status(tr("Attempt {}: the model is driving  (S = success, F = fail)", ep + 1), "red")
            obs = env.observe()
        fxy = env.focus_xy()  # where the object is, to report success per side (unknown on a real table)
        policy.reset(); pre.reset(); post.reset()
        t_end, ok = int(args.max_seconds * 30), False
        for t in range(t_end):
            t0 = time.perf_counter()
            with torch.inference_mode():
                action = post(policy.select_action(pre(to_batch(obs, device))))
            env.step(action.squeeze(0).cpu().numpy())
            obs = env.observe()
            if viewer:
                viewer.sync()
                time.sleep(max(0, 1 / 30 - (time.perf_counter() - t0)))
            if (keys["ok"] if real else env.success()):
                ok = True
                break
            if keys["fail"]:
                break
            if finish_requested() or (real and not viewer.is_running()):
                stopped = True
                break
        if stopped:  # the unfinished episode would count as a failure, so it is dropped
            print("finishing early on request", flush=True)
            break
        wins += ok
        times.append(t / 30)
        per_ep.append({"seed": args.seed + ep, "success": bool(ok), "seconds": round(t / 30, 2),
                       "x": None if fxy is None else round(float(fxy[0]), 3), "y": None if fxy is None else round(float(fxy[1]), 3)})
        print(f"episode {ep + 1:3d}: {'SUCCESS' if ok else 'fail   '} after {t / 30:5.1f} s   (running {wins}/{ep + 1})", flush=True)
        save()
    if real:
        viewer.close() if viewer.is_running() else None
        env.close()
    n = len(per_ep)
    print(f"\nsuccess rate: {wins}/{n} = {100 * wins / max(n, 1):.0f}%  (mean episode {np.mean(times) if times else 0:.1f} s)")


if __name__ == "__main__":
    main()
