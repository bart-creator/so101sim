<div align="center">

# so101sim

Teach an SO-101 robot arm by demonstration, in a MuJoCo simulator or on the real arm, from one local web panel.

[![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![LeRobot 0.7](https://img.shields.io/badge/LeRobot-0.7-FFD21E?logo=huggingface&logoColor=black)](https://github.com/huggingface/lerobot)
[![MuJoCo](https://img.shields.io/badge/MuJoCo-3.x-0A7BBB)](https://mujoco.org/)
[![Tested on Windows](https://img.shields.io/badge/tested-Windows-555)](#requirements)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

<img src="docs/hero.png" width="820" alt="The SO-101 model as the panel renders it: leader (blue) and follower (amber)">

</div>

You move a leader arm by hand, the panel records the successful attempts as a
[LeRobot](https://github.com/huggingface/lerobot) dataset, trains an ACT policy on them and then lets the policy drive
the arm on its own. It is for people who have built an SO-101 (or only its leader arm) and want to go from
"the arm moves" to "the arm learned a task" without stitching LeRobot command lines together by hand.

<img src="docs/media/live-training.gif" width="880" alt="Training tab during a run: the GPU limit is lowered from 80% to 50% while training continues, then an earlier run is opened and its KLD loss curve is inspected with the hover tooltip">

<!-- TODO: a 10-20 s clip with real hardware: the leader moving, the follower or the simulated arm following, then the trained policy doing the task alone. -->

## Features

- Two modes. 1 arm: the leader drives a simulated SO-101 in MuJoCo and success is detected automatically.
  2 arms: the leader drives a physical follower, two USB cameras record, and you mark success with a key.
  The mode is one click on the Start or Data tab ([GIF](docs/media/mode-switch.gif)).
- Recording: only successful attempts are saved. Every attempt is logged next to the dataset.
- Training: ACT via `lerobot-train`, with a live loss chart, a GPU limit you can change while it runs,
  save-a-checkpoint-now and finish-early (GIF above).
- Testing: in the simulator on scenes the model has not seen, with a success rate per run; on the real follower
  attempt by attempt.
- Arm screen: both arms rendered from the SO-101 CAD model in their current pose, and per motor: position,
  temperature, voltage, load, current, servo error flags, torque on/off. P/I/D, acceleration and torque limit
  can be changed, joints moved with sliders, and calibration and motor-ID setup started from the panel.
- Tasks: nine built in. Add your own as a Python file in [`tasks/`](tasks/), or from the form on the Data tab:
  a name and an instruction are enough for the real arm; add a scene and a success check to run it in the simulator.
- Settings in the panel: ports (picked from the detected list), arm ids, cameras with a preview, safety step,
  follower PID, English or Polish UI.

Moving a joint from the Arms tab: the model and the motor table follow the arm as it travels (about 60°/s).

<img src="docs/media/arm-control.gif" width="880" alt="Arms tab: dragging the Base and Elbow sliders of the follower; the rendered model and the motor table follow the arm as it moves">

Adding a task from the Data tab: it is written to `tasks/<id>.py` and listed at once.

<img src="docs/media/custom-task.gif" width="880" alt="Data tab: typing an id, a name and an instruction into the New task form; after Add task the new task appears in the list">

Each GIF has an MP4 next to it in [`docs/media/`](docs/media/).

## Screenshots

Start: the mode, the one suggested next step, both arms in their current pose.

<img src="docs/media/start-desktop-light.png" width="880" alt="Start screen: mode choice, the suggested next step (a training at 34%) and both arms rendered in their current pose with joint values">

Training: every run with a sparkline, and for the selected one the loss chart, a verdict and the numbers behind it.

<img src="docs/media/training-desktop-light.png" width="880" alt="Training tab: list of runs with sparklines, run details and the smoothed L1 loss chart with a verdict line">

<details>
<summary>Arms, Data, Test and the built-in tasks</summary>

<br>

<img src="docs/media/arms-desktop-light.png" width="880" alt="Arms tab: follower model and readings of all six motors: position, raw value, temperature, voltage, load, current, torque, P/I/D, errors">

<img src="docs/media/data-desktop-light.png" width="880" alt="Data tab: recording form and a dataset card with episode count, total length, mean episode, share of successful attempts and a bar per episode">

<img src="docs/media/test-desktop-light.png" width="880" alt="Test tab: new test form and three results with success rate, success by object side and one dot per attempt">

<img src="docs/scenarios.png" width="880" alt="The nine built-in tasks seen through the simulator's front camera">

The nine built-in tasks, as the front camera that the policy learns from sees them.

</details>

<sub>The screenshots and GIFs use made-up demo data (datasets, runs, results, motor readings) served by
[`docs/capture/demo.mjs`](docs/capture/demo.mjs); the arm pictures are real renders of the SO-101 model.
The panel has one light theme and is laid out for desktop browsers, so there are no dark or mobile variants.</sub>

## Tech stack

| Part | What |
|---|---|
| Robot | SO-101 leader and follower ([SO-ARM100](https://github.com/TheRobotStudio/SO-ARM100)), Feetech STS3215 servos |
| Learning | [LeRobot](https://github.com/huggingface/lerobot) 0.7: datasets, ACT policy, `lerobot-train` |
| Simulator | [MuJoCo](https://mujoco.org/) 3 with the SO-101 MJCF model from SO-ARM100 (git submodule) |
| Panel | Python standard library HTTP server, one HTML file with plain JavaScript, no build step |
| Servo access | `scservo_sdk` (installed with `lerobot[feetech]`) |

## Quick start

### Requirements

- Python 3.12 (LeRobot 0.7 needs 3.12 or newer) and Git
- for training at a useful speed: an NVIDIA GPU. On an RTX 2060 one training step at batch 16 took about 0.46 s,
  so the default 20,000 steps is roughly 2.5 hours.
- hardware: an SO-101 leader arm for 1-arm mode; leader, follower and two USB cameras for 2-arm mode

Tested on Windows 11. The Linux/macOS start script exists but has not been tested.

### Install

```bash
git clone --recursive https://github.com/bart-creator/so101sim.git
cd so101sim
python -m venv .venv
# Windows: .venv\Scripts\activate      Linux/macOS: source .venv/bin/activate
# with an NVIDIA GPU, install torch with CUDA first: https://pytorch.org/get-started/locally/
pip install -r requirements.txt
```

`--recursive` also fetches the arm model (SO-ARM100). If you cloned without it: `git submodule update --init`.

### Run

- Windows: double-click `panel\start_panel.bat`
- Linux/macOS: `sh panel/start_panel.sh`

The panel opens at http://127.0.0.1:8765 and listens on localhost only. If 8765 is taken it tries the next 9 ports.

### First steps in the panel

1. Settings: pick the mode and the arms' USB ports. To tell the ports apart, unplug one arm and refresh the list.
2. Arms: for a newly built arm, "Set motor numbers" once, then "Calibrate". On Windows both open a console window
   with instructions; on Linux/macOS the panel shows the command to run in a terminal. Calibration is stored by LeRobot in `~/.cache/huggingface/lerobot/calibration/`.
3. 2-arm mode only: set the camera numbers in Settings and check them with "Preview".
4. Start: move the arm; its model should follow.
5. Data, Training, Test. The Start screen suggests the next step. The panel's default recording goal is 50
   successful episodes per task.

Keys while recording:

| | Simulator (3D window) | 2 arms (camera window) |
|---|---|---|
| Start recording | Space | Space |
| Mark success | detected | S |
| Discard the attempt | D | D |
| New random scene | R | rearrange the table |
| Finish and save | close the window | close the window |

Tests in the simulator run unattended (a 3D window only if you tick it) and an attempt fails when it times out
(20 s). On the real follower you press Space before each attempt, then S for success or F for failure; a timeout
also counts as a failure.

## Configuration

There are no environment variables to set. Settings live in `config.json` at the repo root; the panel writes it
(Settings tab), it is git-ignored, and missing fields fall back to the defaults in [`sim/config.py`](sim/config.py).

| Field | Default | Meaning |
|---|---|---|
| `mode` | `sim` | `sim` = 1 arm (simulator), `real` = 2 arms |
| `lang` | `en` | UI language: `en` or `pl` |
| `leader_port`, `follower_port` | `COM3`, `COM4` (Linux/macOS: `/dev/ttyACM0`, `/dev/ttyACM1`) | serial ports of the arms |
| `leader_id`, `follower_id` | `leader`, `follower` | LeRobot calibration file names |
| `cam_front`, `cam_wrist` | `0`, `1` | OpenCV camera indices |
| `cam_width`, `cam_height`, `cam_fps` | `640`, `480`, `30` | camera capture mode; datasets store 320×240 |
| `max_step` | `10` | largest follower move per 1/30 s step, in degrees (gripper: % of its range) |
| `follower_p`, `follower_i`, `follower_d` | `16`, `0`, `32` | follower servo PID, written on every connect |

`PANEL_CONTROL` is set by the panel for the training and test processes it starts (the path of their live-control
file); you never set it yourself.

## Project structure

```
panel/
  server.py        HTTP API and job runner (standard library only)
  index.html       the whole UI
  arms.py          servo access: pose, diagnostics, tuning, slow manual moves
  render.py        renders the SO-101 model in a given pose (MuJoCo)
  lang/en.json     UI translation (source strings are Polish)
sim/
  env.py           MuJoCo scene, cameras, built-in tasks and their success checks
  real_robot.py    physical follower + cameras behind the same interface as the simulator
  record.py        recording into a LeRobot dataset (sim or real)
  train_wrapper.py lerobot-train with live controls (GPU limit, save now, finish)
  evaluate.py      runs a trained policy in sim or on the follower
  scenarios.py     task registry: built-in tasks + tasks/*.py
  config.py        config.json defaults
tasks/             your own tasks, one Python file each (two examples)
docs/
  make_images.py   rebuilds hero.png and scenarios.png (renders, no browser)
  capture/         Playwright scripts for the panel screenshots and GIFs, demo data
  media/           their output: PNG, GIF, MP4
package.json       Node tooling for docs/capture only; the project itself does not need Node
SO-ARM100/         arm model and hardware files (git submodule)
```

Created at run time and git-ignored: `datasets/`, `outputs/` (checkpoints), `results/` (test results),
`panel_runs/` (training logs), `panel/logs/`, `panel/cache/`, `config.json`.

## Architecture

```mermaid
flowchart LR
  UI["Browser<br/>panel/index.html"] -- HTTP, localhost --> S["panel/server.py"]
  S -- "pose, diagnostics, tuning" --> A["arms.py<br/>scservo_sdk"]
  S -- "model picture" --> R["render.py<br/>MuJoCo"]
  S -- "starts one job at a time" --> J{{"record.py<br/>teleop_view.py<br/>train_wrapper.py<br/>evaluate.py"}}
  J -- "1 arm" --> E["env.py<br/>MuJoCo scene"]
  J -- "2 arms" --> F["real_robot.py<br/>follower + USB cameras"]
  J --> D[("datasets/ · outputs/ · results/")]
  T["tasks/*.py"] --> SC["scenarios.py"] --> E
  A & F --> HW["SO-101 leader / follower"]
```

The panel never imports the training code: every job is a separate Python process, and the panel reads its log and
writes a small JSON control file to change it while it runs. Before a job opens the serial ports, the panel closes
its own.

## Commands

The panel runs these for you; they also work from a terminal (from `sim/`):

```bash
cd sim
python teleop_view.py --robot sim --scenario pickplace       # practice, no recording (--robot real: follower)
python record.py --root ../datasets/my_task --scenario pickplace --robot sim --target 50
python evaluate.py --checkpoint ../outputs/<run>/checkpoints/<step>/pretrained_model --dataset-root ../datasets/my_task --episodes 20
```

Training without the panel, on Windows, from the repo root with the venv active:
`powershell -ExecutionPolicy Bypass -File train.ps1 -Dataset my_task -Steps 20000 -Batch 16 -Name my_run`.
Elsewhere, run `lerobot-train` with the arguments in [`train.ps1`](train.ps1).

### Tests

None of these need hardware:

```bash
python sim/env.py               # all built-in tasks: build, random scenes start unsolved, success fires (writes sim/preview.png)
python sim/test_real_robot.py   # 2-arm recording with a fake leader and follower
python sim/test_dataset.py      # writes and reloads a short dataset with the real schema
python panel/arms.py            # servo unit conversion
python panel/render.py          # the model renders from a request thread
python tasks/_check.py          # every task in tasks/
```

There is no CI configuration yet.

### Refreshing the screenshots and GIFs

After a change to the panel's UI. Needs Node.js 18+, plus `ffmpeg` and
[`gifski`](https://gif.ski/) on `PATH` for the GIFs (`cargo install gifski`; without it the script falls back to
ffmpeg's palette, with worse colours). `oxipng` is used for PNGs if it is installed. The scripts start the panel
themselves with the repo's Python (`.venv/` or a venv in the repo root; `PYTHON=...` overrides it) and need no arms.

```bash
npm install
npx playwright install chromium
npm run media:screenshots        # docs/media/*-desktop-light.png, 1160 px wide at 2x, cropped per tab
npm run media:gifs               # docs/media/*.gif (880 px) and *.mp4, from lossless 2x frames
npm run media:gifs -- arm-control   # one flow: arm-control, live-training, custom-task, mode-switch
```

The demo data lives in [`docs/capture/demo.mjs`](docs/capture/demo.mjs). `python docs/make_images.py` rebuilds
`docs/hero.png` and `docs/scenarios.png`.

## Deployment

None: the panel is a local tool. It binds to 127.0.0.1 and talks to hardware on the same machine.

## Contributing

Bug reports, new tasks and results are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). A new task is one
file in `tasks/` ([how](tasks/README.md)); a new UI language is one JSON file in `panel/lang/`.

## License

MIT, see [LICENSE](LICENSE). The arm model in `SO-ARM100/` has its own license (Apache-2.0, TheRobotStudio).
