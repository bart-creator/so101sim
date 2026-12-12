"""Stage 3: record teleoperated demos into a LeRobot dataset.

--robot sim  (1 arm): the leader drives the simulated arm; success is detected automatically.
--robot real (2 arms): the leader drives the physical follower, two USB cameras record; YOU mark success with S.

Keys (3D window / camera window):  SPACE = start recording   S = success, save (real only)   D = discard attempt
R = new random scene (sim, when idle). Closing the window ends the session (dataset is finalized). Only SUCCESSFUL
attempts are saved; every attempt is logged in attempts.jsonl next to it. Re-running appends to the existing dataset.
Ports, arm ids and camera indices come from config.json (edit them in the panel).
"""
import argparse
import json
import time
from pathlib import Path

import mujoco.viewer

import config
from i18n import task_text, tr
from dataset_io import dataset_look, dataset_robot, dataset_scenario, frame, open_dataset, set_look, set_robot, set_scenario
from env import NEW_LOOK, PickPlaceEnv
from leader_io import Leader
from scenarios import DEFAULT, SCENARIOS

SETTLE_FRAMES = 15  # keep recording 0.5 s after success so the end state is in the data


def main():
    cfg = config.load()
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1] / "datasets" / "so101_pickplace"))
    ap.add_argument("--port", default=cfg["leader_port"], help="leader port")
    ap.add_argument("--robot", choices=["sim", "real"], help="for a NEW dataset; an existing one keeps its own")
    ap.add_argument("--max-seconds", type=float, default=40)
    ap.add_argument("--scenario", choices=list(SCENARIOS), help="task for a NEW dataset; an existing one keeps its own")
    ap.add_argument("--target", type=int, default=30, help="stop after this many saved episodes in total")
    args = ap.parse_args()
    root = Path(args.root)
    root.parent.mkdir(parents=True, exist_ok=True)

    existing = (root / "meta" / "info.json").exists()
    scenario = dataset_scenario(root) if existing else (args.scenario or DEFAULT)
    if existing and args.scenario and args.scenario != scenario:
        raise SystemExit(tr("Dataset {} is task '{}', not '{}'. Pick another dataset.", root.name, scenario, args.scenario))
    robot = dataset_robot(root) if existing else (args.robot or "sim")
    if existing and args.robot and args.robot != robot:
        raise SystemExit(tr("Dataset {} was recorded in mode '{}', not '{}'. Pick another dataset.", root.name, robot, args.robot))
    real = robot == "real"
    task = SCENARIOS[scenario]["task"]
    look = dataset_look(root) if existing else NEW_LOOK  # an existing dataset keeps the cameras it was recorded with
    leader = Leader(args.port, cfg["leader_id"])
    if real:
        from real_robot import RealEnv
        env = RealEnv(cfg)
    else:
        env = PickPlaceEnv(scenario=scenario, look=look)
    ds = open_dataset(root, robot_type="so101_follower" if real else "so101_sim")
    set_scenario(root, scenario)
    set_robot(root, robot)
    if not real:
        set_look(root, look)
    log = open(root.parent / (root.name + "_attempts.jsonl"), "a")
    keys = {"start": False, "discard": False, "reset": False, "ok": False}

    def on_key(k):
        if k == 32:
            keys["start"] = True
        elif k in (ord("D"), ord("d")):
            keys["discard"] = True
        elif k in (ord("R"), ord("r")):
            keys["reset"] = True
        elif k in (ord("S"), ord("s")):
            keys["ok"] = True

    env.reset(arm_action=leader.read())
    recording, n_frames, settle, t_start = False, 0, None, 0
    print(f"Dataset: {root}  ({ds.num_episodes} episodes so far, target {args.target})")
    print(f"Scenario: {SCENARIOS[scenario]['label']}: {SCENARIOS[scenario]['goal']}")
    help = (tr("SPACE = start   S = success, save   D = discard   (close window = end)") if real
            else "SPACE = start, D = discard, R = new scene. Move the leader like in practice; the arm follows it.")
    print(help)
    if real:
        from real_robot import RealViewer
        viewer = RealViewer(env, on_key, tr("Recording: {}", task_text(SCENARIOS[scenario], "label")),
                            task_text(SCENARIOS[scenario], "goal") + "\n" + help)
        status = viewer.set_status
    else:
        viewer, status = mujoco.viewer.launch_passive(env.model, env.data, key_callback=on_key), lambda *a: None
    status(tr("Ready. SPACE = start recording"))
    try:
        with viewer as v:
            while v.is_running() and ds.num_episodes < args.target:
                t0 = time.perf_counter()
                a = leader.read()
                if not recording:
                    if keys["reset"]:
                        env.reset(arm_action=a)
                    if keys["start"]:
                        recording, n_frames, settle, t_start = True, 0, None, time.perf_counter()
                        print("● recording...")
                        status(tr("● RECORDING  (S = success, D = discard)"), "red")
                    keys.update(start=False, reset=False, discard=False, ok=False)
                    env.step(a)
                else:
                    ds.add_frame(frame(env.observe(), a, task))  # observation BEFORE the action, as in a real robot
                    env.step(a)
                    n_frames += 1
                    if settle is None and (keys["ok"] if real else env.success()):
                        settle = SETTLE_FRAMES
                    if settle is not None:
                        settle -= 1
                    timeout = n_frames >= args.max_seconds * 30
                    if keys["discard"] or timeout or (settle is not None and settle <= 0):
                        ok = settle is not None and not keys["discard"]
                        secs = n_frames / 30
                        if ok:
                            ds.save_episode(parallel_encoding=False)
                        else:
                            ds.clear_episode_buffer()
                        log.write(json.dumps({"success": ok, "frames": n_frames, "saved_episode": ds.num_episodes - 1 if ok else None,
                                              "reason": "ok" if ok else ("discarded" if keys["discard"] else "timeout")}) + "\n")
                        log.flush()
                        print(f"{'✔ saved' if ok else '✘ discarded'}: {secs:.1f} s -> {ds.num_episodes} episodes in dataset")
                        recording = False
                        keys.update(start=False, reset=False, discard=False, ok=False)
                        env.reset(arm_action=a)
                        print("New scene. SPACE to record the next one.")
                        status(tr("{} · {} episodes. Set up the scene, SPACE = next", tr("✔ saved") if ok else tr("✘ discarded"), ds.num_episodes),
                               "green" if ok else "black")
                v.sync()
                time.sleep(max(0, 1 / 30 - (time.perf_counter() - t0)))
    finally:
        if recording:
            ds.clear_episode_buffer()
        ds.finalize()
        for dev in (leader, env if real else None):
            try:
                dev and dev.close()
            except Exception:  # link already dead
                pass
        log.close()
        print(f"Dataset finalized: {ds.num_episodes} episodes at {root}")


if __name__ == "__main__":
    main()
