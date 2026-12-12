"""SO-101 control panel: a small local web UI over the same scripts you would run in a terminal.
Stdlib only. Run it with the python of the environment where lerobot is installed: python panel/server.py
(or double-click start_panel.bat). Listens on 127.0.0.1 only. One job (record / train / evaluate / practice) runs at a time.
Hardware settings (ports, ids, cameras, 1- or 2-arm mode) live in config.json and are edited in the Setup tab."""
import datetime
import glob
import json
import re
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PY = Path(sys.executable)  # the scripts run in the same environment as the panel
SIM = ROOT / "sim"
sys.path.insert(0, str(SIM))
import config  # noqa: E402  (plain data modules)
from arms import Arms  # noqa: E402
import scenarios as tasks  # noqa: E402
from scenarios import DEFAULT, SCENARIOS  # noqa: E402
DATASETS, OUTPUTS, RESULTS = ROOT / "datasets", ROOT / "outputs", ROOT / "results"
PANEL_RUNS = ROOT / "panel_runs"  # per-run metadata + log; lerobot-train refuses an output dir that already exists
LOGS, CACHE = HERE / "logs", HERE / "cache"
PORT = 8765
NAME_RE = re.compile(r"^[A-Za-z0-9_\-]{1,40}$")
LOCK = threading.Lock()
JOB = {"proc": None, "kind": None, "params": None, "log": None, "started": None}
ENV = {**__import__("os").environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"}


class Bad(Exception):
    pass


def name(s, what="nazwa"):
    if not isinstance(s, str) or not NAME_RE.match(s):
        raise Bad(f"Nieprawidłowa {what} (litery, cyfry, _ i - , max 40 znaków)")
    return s


def scenario(s):
    s = s or DEFAULT
    if s not in SCENARIOS:
        raise Bad("Nieznany scenariusz.")
    return s


def num(v, lo, hi, what):
    try:
        v = int(v)
    except (TypeError, ValueError):
        raise Bad(f"{what}: podaj liczbę")
    if not lo <= v <= hi:
        raise Bad(f"{what}: wartość od {lo} do {hi}")
    return v


# ---------- status ----------
_gpu_cache = (0, None)


def gpu():
    global _gpu_cache
    if time.time() - _gpu_cache[0] < 2:
        return _gpu_cache[1]
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.used,memory.total,utilization.gpu",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=4).stdout.strip().split(", ")
        g = {"name": o[0], "mem_used": int(o[1]), "mem_total": int(o[2]), "util": int(o[3])}
    except Exception:
        g = None
    _gpu_cache = (time.time(), g)
    return g


ARMS = Arms()
SETUP = {"proc": None}  # the calibration / motor-setup console: the panel keeps off the ports while it is open


def arms_in_use():
    busy = running() and (JOB["kind"] in ("record", "teleop") or (JOB["params"] or {}).get("robot") == "real")
    return busy or (SETUP["proc"] is not None and SETUP["proc"].poll() is None)


def release_arms():
    ARMS.close_all()


JOINTS_EN = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]


def arm_state(role, cfg=None):
    """Live state of one physical arm: there / answering / calibrated, joint values."""
    from serial.tools import list_ports
    cfg = cfg or config.load()
    port = cfg[role + "_port"]
    if port not in [p.device for p in list_ports.comports()]:
        return {"state": "missing", "detail": f"Port {port} nie jest widoczny. Podłącz USB i zasilanie albo wybierz port w Konfiguracji."}
    if arms_in_use():
        return {"state": "busy", "detail": "Ramię jest używane przez bieżące zadanie lub okno kalibracji."}
    try:
        v = ARMS.get(role, cfg).pose()
    except Exception as e:
        release_arms()
        if "PermissionError" in str(e) or "Odmowa" in str(e) or "Access" in str(e) or "zajęty" in str(e):
            return {"state": "busy", "detail": "Port jest zajęty przez inny program (np. skrypt uruchomiony w terminalu)."}
        return {"state": "error", "detail": str(e)[:160]}
    ok = sum(r is not None for r in v["raw"])
    out = {**v, "pos": v["raw"]}
    if ok < 6:
        out.update(state="error", detail=f"Odpowiada {ok}/6 serw. Sprawdź zasilanie serw i kabel między nimi.")
    elif not v["calibrated"]:
        out.update(state="ok", detail=f"Połączone ({port}), ale nieskalibrowane. Kalibracja: zakładka Ramiona.")
    else:
        out.update(state="ok", detail=f"Połączone, {port}, wszystkie 6 serw odpowiada.")
    return out


def arm_write(body):
    if arms_in_use():
        raise Bad("Ramiona są używane przez bieżące zadanie.")
    role = body.get("arm")
    if role not in ("leader", "follower"):
        raise Bad("Nieznane ramię.")
    a = ARMS.get(role, config.load())
    try:
        if body.get("move") is not None:
            mv = body["move"]
            if not isinstance(mv, dict) or not all(k in JOINTS_EN and isinstance(v, (int, float)) for k, v in mv.items()):
                raise Bad("Nieprawidłowa pozycja.")
            a.move_to(mv)
            return
        reg, val = body.get("reg"), body.get("val")
        lim = {"torque": (0, 1), "p": (0, 254), "i": (0, 254), "d": (0, 254), "accel": (0, 254), "torque_limit": (0, 1000)}
        if reg not in lim:
            raise Bad("Tego rejestru nie można zmieniać z panelu.")
        val = num(val, *lim[reg], reg)
        ids = [num(body["id"], 1, 6, "Silnik")] if body.get("id") else range(1, 7)
        bad = a.write(reg, val, ids)
        if bad:
            raise Bad(f"Silniki {bad} nie przyjęły zapisu.")
    except (ValueError, OSError) as e:
        raise Bad(str(e))


def arm_diag(role):
    if role not in ("leader", "follower"):
        raise Bad("Nieznane ramię.")
    if arms_in_use():
        raise Bad("Ramiona są używane przez bieżące zadanie.")
    from serial.tools import list_ports
    cfg = config.load()
    if cfg[role + "_port"] not in [p.device for p in list_ports.comports()]:
        raise Bad(f"Port {cfg[role + '_port']} nie jest widoczny. Podłącz USB i zasilanie albo wybierz port w Konfiguracji.")
    try:
        return {"motors": ARMS.get(role, cfg).diag()}
    except OSError as e:
        release_arms()
        raise Bad(str(e))


# ---------- jobs ----------
def running():
    p = JOB["proc"]
    return p is not None and p.poll() is None


def tail(path, n=70):
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 60000))
            txt = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    lines = [l.strip()[:260] for l in txt.replace("\r", "\n").split("\n") if l.strip()]
    lines = [l for l in lines if not l.startswith(("Svt", "[mp4", "INFO") ) or "step:" in l]
    out, last_tqdm = [], None
    for l in lines:  # progress bars repeat; keep only the newest one
        if l.startswith("Training:") or "it/s]" in l or "step/s]" in l:
            last_tqdm = l
            continue
        if last_tqdm:
            out.append(last_tqdm)
            last_tqdm = None
        out.append(l)
    if last_tqdm:
        out.append(last_tqdm)
    return out[-n:]


def progress(kind, log):
    if kind == "eval":
        text = Path(log).read_text("utf-8", "replace") if Path(log).exists() else ""
        done = re.findall(r"episode\s+(\d+): (SUCCESS|fail).*?\(running (\d+)/(\d+)\)", text)
        return {"done": len(done), "total": JOB["params"].get("episodes", 0), "wins": int(done[-1][2]) if done else 0}
    if kind != "train":
        return None
    m = re.findall(r"\|\s*(\d+)/(\d+)\s*\[", "\n".join(tail(log, 6)))
    return {"done": int(m[-1][0]), "total": int(m[-1][1])} if m else None


def job_info():
    p = JOB["proc"]
    if p is None:
        return {"state": "idle"}
    rc = p.poll()
    ctl = control_file()
    control = json.loads(ctl.read_text()) if ctl is not None and ctl.exists() else None
    return {"control": control,
            "state": "running" if rc is None else ("done" if rc == 0 else "failed"), "kind": JOB["kind"], "params": JOB["params"],
            "returncode": rc, "elapsed": int(time.time() - JOB["started"]), "progress": progress(JOB["kind"], JOB["log"]),
            "log": tail(JOB["log"])}


def robot(r):
    if r not in ("sim", "real"):
        raise Bad("Nieznany tryb (sim / real).")
    return r


def dataset_robot(root):
    f = root / "robot.txt"
    return f.read_text().strip() if f.exists() else "sim"


def sim_ok(sc, rb):
    if rb == "sim" and not SCENARIOS[sc]["sim"]:
        raise Bad("To zadanie nie ma kodu symulatora (success() w pliku): użyj go w trybie 2 ramion.")


def build(kind, p):
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    if kind == "teleop":
        sc, rb = scenario(p.get("scenario")), robot(p.get("robot") or config.load()["mode"])
        sim_ok(sc, rb)
        return [str(PY), "-u", str(SIM / "teleop_view.py"), "--scenario", sc, "--robot", rb], {"scenario": sc, "robot": rb}
    if kind == "record":
        ds = name(p.get("dataset"), "nazwa datasetu")
        sc = scenario(p.get("scenario"))  # only used for a NEW dataset; record.py refuses a mismatch with an existing one
        rb = dataset_robot(DATASETS / ds) if (DATASETS / ds / "meta" / "info.json").exists() else robot(p.get("robot") or "sim")
        sim_ok(sc, rb)
        return [str(PY), "-u", str(SIM / "record.py"), "--root", str(DATASETS / ds), "--scenario", sc, "--robot", rb,
                "--target", str(num(p.get("target"), 1, 1_000_000, "Liczba epizodów"))], {"dataset": ds, "scenario": sc, "robot": rb}
    if kind == "train":
        ds = name(p.get("dataset"), "nazwa datasetu")
        if not (DATASETS / ds / "meta" / "info.json").exists():
            raise Bad("Taki dataset nie istnieje.")
        run = name(p.get("name") or f"act_{stamp}", "nazwa treningu")
        out = OUTPUTS / run
        if out.exists() or (PANEL_RUNS / run).exists():
            run, out = f"{run}_{stamp}", OUTPUTS / f"{run}_{stamp}"
        steps, batch = num(p.get("steps"), 1, 100_000_000, "Kroki"), num(p.get("batch"), 1, 4096, "Batch")
        gpu_pct = num(p.get("gpu_pct", 100), 10, 100, "Limit GPU (%)")
        device = p.get("device", "cuda")
        if device not in ("cuda", "cpu"):
            raise Bad("Nieznane urządzenie.")
        # train_wrapper.py = lerobot-train + live gpu_pct limit and "finish early" (see its docstring)
        cmd = [str(PY), "-u", str(SIM / "train_wrapper.py"), "--dataset.repo_id=local/so101_sim_pickplace",
               f"--dataset.root={DATASETS / ds}", "--dataset.video_backend=pyav", "--policy.type=act", f"--policy.device={device}",
               "--policy.push_to_hub=false", f"--batch_size={batch}", f"--steps={steps}", "--save_freq=2000", "--log_freq=20",
               "--num_workers=0", f"--output_dir={out}", f"--job_name={run}"]
        return cmd, {"run": run, "dataset": ds, "steps": steps, "batch": batch, "gpu_pct": gpu_pct}
    if kind == "eval":
        run, step = name(p.get("run"), "trening"), name(p.get("step"), "checkpoint")
        ck = OUTPUTS / run / "checkpoints" / step / "pretrained_model"
        if not ck.is_dir():
            raise Bad("Nie ma takiego checkpointu.")
        ds = name(p.get("dataset") or "so101_pickplace", "nazwa datasetu")
        RESULTS.mkdir(exist_ok=True)
        n_ep = num(p.get("episodes"), 1, 1_000_000, "Liczba prób")
        cmd = [str(PY), "-u", str(SIM / "evaluate.py"), "--checkpoint", str(ck), "--episodes",
               str(n_ep), "--dataset-root", str(DATASETS / ds),
               "--json", str(RESULTS / f"{stamp}_{run}_{step}.json")]
        if p.get("view"):
            cmd.append("--view")
        return cmd, {"run": run, "step": step, "episodes": n_ep, "robot": dataset_robot(DATASETS / ds)}
    raise Bad("Nieznany typ zadania.")


def control_file():
    """The JSON file a running job reads for live changes: per training for train, one shared file for eval."""
    if JOB["proc"] is None or JOB["kind"] not in ("train", "eval"):
        return None
    return PANEL_RUNS / JOB["params"]["run"] / "control.json" if JOB["kind"] == "train" else PANEL_RUNS / "_eval_control.json"


def start_job(kind, p):
    with LOCK:
        if running():
            raise Bad("Inne zadanie jeszcze trwa. Zatrzymaj je lub poczekaj.")
        cmd, params = build(kind, p)
        release_arms()  # the job opens the ports itself
        LOGS.mkdir(exist_ok=True)
        log = LOGS / f"{datetime.datetime.now():%Y%m%d_%H%M%S}_{kind}.log"
        run_dir = PANEL_RUNS / params["run"] if kind == "train" else None
        if run_dir:  # keep the training log so the loss chart survives panel restarts
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / "panel_run.json").write_text(json.dumps(params))
            log = run_dir / "panel.log"
        env = ENV
        if kind == "train":
            ctl = run_dir / "control.json"
            ctl.write_text(json.dumps({"gpu_pct": params["gpu_pct"], "finish": False, "save_req": 0}))
            env = {**ENV, "PANEL_CONTROL": str(ctl)}
        elif kind == "eval":
            ctl = PANEL_RUNS / "_eval_control.json"
            PANEL_RUNS.mkdir(exist_ok=True)
            ctl.write_text(json.dumps({"finish": False}))
            env = {**ENV, "PANEL_CONTROL": str(ctl)}
        f = open(log, "wb")
        JOB.update(proc=subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=str(ROOT), env=env), kind=kind,
                   params=params, log=str(log), started=time.time())


def delete_run(body):
    """Delete a whole training (outputs + panel log) or one checkpoint of it. Refuses while it is training."""
    n = name(body.get("name"), "nazwa treningu")
    _idle(n)
    if body.get("checkpoint"):
        ck = name(body["checkpoint"], "punkt kontrolny")
        target = OUTPUTS / n / "checkpoints" / ck
    else:
        target = None
    for d in ([target] if target else [OUTPUTS / n, PANEL_RUNS / n]):
        if d.exists():
            if d.parent not in (OUTPUTS, PANEL_RUNS, OUTPUTS / n / "checkpoints"):
                raise Bad("Nieprawidłowa ścieżka.")
            shutil.rmtree(d)


def _idle(n):
    log = PANEL_RUNS / n / "panel.log"
    if (running() and JOB["kind"] == "train" and JOB["params"].get("run") == n) or (log.exists() and time.time() - log.stat().st_mtime < 120):
        raise Bad("Ten trening właśnie trwa.")


def delete_result(body):
    f = body.get("file")
    if not isinstance(f, str) or not re.fullmatch(r"[\w.-]+\.json", f) or not (RESULTS / f).is_file():
        raise Bad("Nie ma takiego wyniku.")
    (RESULTS / f).unlink()


def delete_dataset(body):
    """Delete a whole dataset folder. Refused while any job runs or any training log is fresh (a training reads the dataset all along)."""
    n = name(body.get("dataset"), "dataset")
    d = DATASETS / n
    if not d.is_dir() or d.parent != DATASETS:
        raise Bad("Nie ma takiego datasetu.")
    if running() or any(time.time() - f.stat().st_mtime < 120 for f in PANEL_RUNS.glob("*/panel.log")):
        raise Bad("Trwa zadanie (nagrywanie, trening lub test) — poczekaj, aż się skończy.")
    shutil.rmtree(d)


TASK_ID = re.compile(r"^[a-z][a-z0-9_]{1,40}$")


def create_task(body):
    """Write tasks/<id>.py: TASK only (real arm), or a copy of the simulator example with this TASK, to edit."""
    tid = body.get("id")
    if not isinstance(tid, str) or not TASK_ID.match(tid):
        raise Bad("Id zadania: małe litery, cyfry i _, na początku litera (2-41 znaków).")
    if tid in tasks.BUILTIN or (tasks.TASKS_DIR / f"{tid}.py").exists():
        raise Bad("Zadanie o takim id już istnieje.")
    meta = {}
    for k in ("label", "task", "goal"):
        v = body.get(k, "")
        if not isinstance(v, str) or len(v) > 300 or (k != "goal" and not v.strip()):
            raise Bad(f"Pole {k}: do 300 znaków" + ("" if k == "goal" else ", wymagane") + ".")
        meta[k] = v.strip() or meta.get("task", "")
    lines = ["TASK = {"] + [f"    {k!r}: {v!r}," for k, v in meta.items()]  # repr(): the text cannot break out of the string
    if body.get("sim"):
        src = (tasks.TASKS_DIR / "example_corner.py").read_text(encoding="utf-8")
        a, b = src.index("TASK = {"), src.index("}\n", src.index("TASK = {")) + 2
        lines += ['    "cubes": 1,', "}"]
        text = '"""Made in the panel from the simulator example: edit build/reset/success below."""\n' + src[src.index("import mujoco"):a] + "\n".join(lines) + "\n" + src[b:]
    else:
        text = '"""Made in the panel: a real-arm-only task (2-arm mode)."""\n\n' + "\n".join(lines + ["}"]) + "\n"
    tasks.TASKS_DIR.mkdir(exist_ok=True)
    (tasks.TASKS_DIR / f"{tid}.py").write_text(text, encoding="utf-8")
    tasks.load()
    if f"{tid}.py" in tasks.BROKEN:
        (tasks.TASKS_DIR / f"{tid}.py").unlink()  # never leave a broken file behind
        tasks.load()
        raise Bad("Plik zadania nie wczytuje się: " + tasks.BROKEN[f"{tid}.py"][-200:])


def open_folder(body):
    """Show a dataset folder, the tasks folder or the results folder in the file manager."""
    d = tasks.TASKS_DIR if body.get("tasks") else DATASETS / name(body["dataset"], "dataset") if body.get("dataset") else RESULTS
    if not d.exists():
        raise Bad("Nie ma takiego folderu.")
    subprocess.Popen(["explorer", str(d)])


def rename_run(body):
    old, new = name(body.get("name"), "nazwa treningu"), name(body.get("new"), "nowa nazwa")
    _idle(old)
    if (OUTPUTS / new).exists() or (PANEL_RUNS / new).exists():
        raise Bad("Trening o takiej nazwie już istnieje.")
    for base in (OUTPUTS, PANEL_RUNS):
        if (base / old).exists():
            (base / old).rename(base / new)
    meta = PANEL_RUNS / new / "panel_run.json"
    if meta.exists():
        m = json.loads(meta.read_text())
        m["run"] = new
        meta.write_text(json.dumps(m))


def open_run(body):
    """Show the run (or one checkpoint) in Windows Explorer."""
    n = name(body.get("name"), "nazwa treningu")
    d = OUTPUTS / n / "checkpoints" / name(body["checkpoint"], "punkt kontrolny") if body.get("checkpoint") else OUTPUTS / n
    if not d.exists():
        raise Bad("Nie ma takiego folderu.")
    subprocess.Popen(["explorer", str(d)])


def set_control(body):
    """Change a running training live: gpu_pct (10..100) and/or finish=true (save a checkpoint now and stop)."""
    ctl = control_file() if running() else None
    if ctl is None or not ctl.exists():
        raise Bad("Żadne zadanie z regulacją nie jest uruchomione.")
    cur = json.loads(ctl.read_text())
    if "gpu_pct" in body and JOB["kind"] == "train":
        cur["gpu_pct"] = num(body["gpu_pct"], 10, 100, "Limit GPU (%)")
    if body.get("save") and JOB["kind"] == "train":
        cur["save_req"] = cur.get("save_req", 0) + 1
    if body.get("finish"):
        cur["finish"] = True
    tmp = ctl.with_suffix(".tmp")
    tmp.write_text(json.dumps(cur))
    tmp.replace(ctl)  # atomic: the trainer never reads a half-written file


def set_config(body):
    cfg = config.load()
    for k in ("leader_port", "follower_port"):
        if k in body:
            if not isinstance(body[k], str) or not re.fullmatch(r"[\w./\\:-]{1,80}", body[k]):
                raise Bad("Nieprawidłowy port.")
            cfg[k] = body[k]
    for k in ("leader_id", "follower_id"):
        if k in body:
            cfg[k] = name(body[k], "nazwa ramienia")
    for k, lo, hi, what in (("cam_front", 0, 20, "Numer kamery"), ("cam_wrist", 0, 20, "Numer kamery"), ("cam_width", 160, 3840, "Szerokość obrazu"),
                            ("cam_height", 120, 2160, "Wysokość obrazu"), ("cam_fps", 5, 120, "Klatki/s"), ("follower_p", 0, 254, "P"),
                            ("follower_i", 0, 254, "I"), ("follower_d", 0, 254, "D")):
        if k in body:
            cfg[k] = num(body[k], lo, hi, what)
    if "max_step" in body:
        try:
            cfg["max_step"] = float(body["max_step"])
        except (TypeError, ValueError):
            raise Bad("Maks. krok: podaj liczbę")
        if not 0.5 <= cfg["max_step"] <= 180:
            raise Bad("Maks. krok: od 0.5 do 180")
    if "mode" in body:
        cfg["mode"] = robot(body["mode"])
    if "lang" in body:
        if not (isinstance(body["lang"], str) and re.fullmatch(r"[a-z]{2}", body["lang"]) and (body["lang"] == "pl" or (HERE / "lang" / f"{body['lang']}.json").exists())):
            raise Bad("Nieznany język.")
        cfg["lang"] = body["lang"]
    config.save(cfg)


def ports():
    from serial.tools import list_ports
    return [{"device": p.device, "desc": p.description} for p in sorted(list_ports.comports(), key=lambda p: p.device)]


def setup_arm(body):
    """Calibration / motor-id setup are interactive (press Enter, move the joints): they get their own console window."""
    what, which = body.get("what"), body.get("arm")
    if what not in ("calibrate", "setup_motors") or which not in ("leader", "follower"):
        raise Bad("Nieznana operacja.")
    if arms_in_use():
        raise Bad("Ramiona są używane przez bieżące zadanie. Zatrzymaj je najpierw.")
    cfg, kind = config.load(), "teleop" if which == "leader" else "robot"
    t = "so101_leader" if which == "leader" else "so101_follower"
    script = "lerobot_calibrate" if what == "calibrate" else "lerobot_setup_motors"
    cmd = [str(PY), "-m", f"lerobot.scripts.{script}", f"--{kind}.type={t}", f"--{kind}.port={cfg[which + '_port']}", f"--{kind}.id={cfg[which + '_id']}"]
    if sys.platform != "win32":  # no portable way to open a terminal: show the command to paste into one
        raise Bad("Uruchom w terminalu: " + " ".join(cmd))
    release_arms()
    # cmd /k keeps the window open after the script ends, so its last message can be read; until it is closed the panel stays off the ports
    SETUP["proc"] = subprocess.Popen(["cmd", "/k", subprocess.list2cmdline(cmd)], cwd=str(ROOT), env=ENV,
                                     creationflags=subprocess.CREATE_NEW_CONSOLE)


def camera_jpeg(i):
    """One frame from OpenCV camera i, to check which index is which camera."""
    import cv2
    i = num(i, 0, 20, "Numer kamery")
    if running() and (JOB["kind"] in ("record", "teleop") or (JOB["params"] or {}).get("robot") == "real"):
        raise Bad("Kamery są używane przez bieżące zadanie.")
    cap = cv2.VideoCapture(i, cv2.CAP_DSHOW) if sys.platform == "win32" else cv2.VideoCapture(i)
    try:
        ok, img = False, None
        for _ in range(5):  # the first frames of a webcam are often black
            ok, img = cap.read()
    finally:
        cap.release()
    if not ok:
        raise Bad(f"Kamera {i} nie odpowiada.")
    return cv2.imencode(".jpg", cv2.resize(img, (320, 240)))[1].tobytes()


def stop_job():
    p = JOB["proc"]
    if p is not None and p.poll() is None:  # the venv launcher spawns a child interpreter: kill the whole tree
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)


# ---------- data ----------
def datasets():
    import pandas as pd
    out = []
    for d in sorted(DATASETS.glob("*/meta/info.json")):
        root = d.parent.parent
        info = json.loads(d.read_text())
        lens = []
        parts = []
        for f in glob.glob(str(root / "meta/episodes/*/*.parquet")):
            try:
                parts.append(pd.read_parquet(f, columns=["episode_index", "length"]))
            except Exception:  # the file a running recording is still writing has no footer yet
                pass
        if parts:
            lens = [int(x) for x in pd.concat(parts).sort_values("episode_index")["length"]]
        att = {"ok": 0, "discarded": 0, "timeout": 0}
        af = DATASETS / f"{root.name}_attempts.jsonl"
        if af.exists():
            for l in af.read_text().splitlines():
                try:
                    r = json.loads(l)
                    att["ok" if r["success"] else ("timeout" if r.get("reason") == "timeout" else "discarded")] += 1
                except Exception:
                    pass
        out.append({"name": root.name, "episodes": info["total_episodes"], "frames": info["total_frames"], "fps": info["fps"],
                    "lengths": lens, "attempts": att, "path": str(root), "robot": dataset_robot(root),
                    "scenario": (root / "scenario.txt").read_text().strip() if (root / "scenario.txt").exists() else DEFAULT})
    return out


def runs():
    out = []
    names = {p.name for p in OUTPUTS.glob("*") if p.is_dir()} | {p.name for p in PANEL_RUNS.glob("*") if p.is_dir()}
    for n in names:
        o, pr = OUTPUTS / n, PANEL_RUNS / n
        cks = sorted(c.parent.name for c in o.glob("checkpoints/*/pretrained_model"))
        if not cks and not pr.exists():
            continue  # empty leftover directory
        meta = json.loads((pr / "panel_run.json").read_text()) if (pr / "panel_run.json").exists() else {}
        log = pr / "panel.log"
        text = log.read_text("utf-8", "replace").replace("\r", "\n") if log.exists() else ""
        # per-log-line metrics; LeRobot prints steps as 1K, 2.5K..., so the step is the line number x the first (exact) interval
        F = ["loss", "l1_loss", "kld_loss", "grdn", "lr", "step_s", "smp/s", "mem_gb", "epch"]
        rows = []
        for ln in text.split("\n"):
            if "l1_loss:" in ln:
                v = {k: re.search(r"\b" + re.escape(k) + r":([\d.eE+-]+)", ln) for k in F}
                if all(v.values()):
                    rows.append([float(v[k].group(1)) for k in F])
        first = re.search(r"step:(\d+) ", text)
        every = int(first.group(1)) if first else 100
        loss = [[(i + 1) * every, r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8]] for i, r in enumerate(rows)]
        if len(loss) > 400:
            loss = loss[::len(loss) // 400 + 1]
        g = lambda pat: (re.search(pat, text) or [None, None])[1]
        info = {"params": g(r"num_learnable_params=\d+ \((\w+)\)"), "frames": g(r"num_frames=(\d+)"), "episodes": g(r"num_episodes=(\d+)"),
                "backbone": g(r"'vision_backbone': '(\w+)'"), "chunk": g(r"'chunk_size': (\d+)"), "n_steps": g(r"'n_action_steps': (\d+)"), "dim": g(r"'dim_model': (\d+)"),
                "last_step": loss[-1][0] if loss else 0}
        # also "active" when another panel instance (or a terminal) is training: its log was written in the last 2 minutes
        fresh = log.exists() and time.time() - log.stat().st_mtime < 120
        active = (running() and JOB["kind"] == "train" and JOB["params"].get("run") == n) or (fresh and (JOB.get("params") or {}).get("run") != n)
        failed = not active and not cks and "Traceback" in text
        out.append({"name": n, "checkpoints": cks, "meta": meta, "loss": loss, "info": info, "active": active, "failed": failed,
                    "mtime": (pr if pr.exists() else o).stat().st_mtime, "path": str(o)})
    return sorted(out, key=lambda r: r["mtime"], reverse=True)


def results():
    out = []
    for f in sorted(RESULTS.glob("*.json"), reverse=True):
        try:
            out.append({**json.loads(f.read_text()), "file": f.name})
        except Exception:
            pass
    return out


def preview(ds, ep):
    ds = name(ds)
    ep = num(ep, 0, 100000, "Epizod")
    root = DATASETS / ds
    if not (root / "meta" / "info.json").exists():
        raise Bad("Brak datasetu")
    CACHE.mkdir(exist_ok=True)
    stamp = int((root / "meta" / "info.json").stat().st_mtime)
    png = CACHE / f"{ds}_{ep}_{stamp}.png"
    if not png.exists():
        r = subprocess.run([str(PY), str(HERE / "tools" / "preview.py"), str(root), str(ep), str(png)], capture_output=True,
                           text=True, cwd=str(ROOT), env=ENV, timeout=180)
        if r.returncode or not png.exists():
            raise Bad("Nie udało się zrobić podglądu: " + (r.stderr or r.stdout)[-200:])
    return png


# ---------- http ----------
ThreadingHTTPServer.allow_reuse_address = False  # on Windows reuse lets a 2nd instance share the port and the OLD one keeps serving


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path in ("/", "/index.html"):
                return self.send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
            cfg = config.load()
            routes = {"/api/status": lambda: {"v": 5, "gpu": gpu(), "job": job_info(), "mode": cfg["mode"]},
                      "/api/arms": lambda: {r: arm_state(r, cfg) for r in ("leader", "follower")},
                      "/api/arm/diag": lambda: arm_diag(q.get("arm")),
                      "/api/config": lambda: {"config": cfg, "ports": ports()},
                      "/api/scenarios": lambda: (tasks.load(), {"tasks": SCENARIOS, "broken": tasks.BROKEN, "dir": str(tasks.TASKS_DIR)})[1], "/api/datasets": datasets, "/api/runs": runs, "/api/results": results}
            if u.path in routes:
                return self.send(200, routes[u.path]())
            if re.fullmatch(r"/lang/[a-z]{2}\.json", u.path) and (HERE / u.path.lstrip("/")).is_file():
                return self.send(200, (HERE / u.path.lstrip("/")).read_bytes(), "application/json; charset=utf-8")
            if u.path == "/api/render":  # the real SO-101 model in a pose, as a JPEG (panel/render.py)
                import render
                try:
                    units = [float(x) for x in q.get("units", "").split(",")]
                    assert len(units) == 6
                    size = tuple(int(x) for x in q.get("size", "480x384").split("x"))
                    img = render.render(units, float(q.get("az", 140)), float(q.get("el", -20)), size, q.get("role", "follower"))
                except (ValueError, AssertionError):
                    raise Bad("Nieprawidłowe parametry podglądu.")
                return self.send(200, img, "image/jpeg")
            if u.path == "/api/camera":
                return self.send(200, camera_jpeg(q.get("i")), "image/jpeg")
            if u.path == "/api/preview":
                return self.send(200, preview(q.get("dataset"), q.get("episode")).read_bytes(), "image/png")
            self.send(404, {"error": "not found"})
        except Bad as e:
            self.send(400, {"error": str(e)})
        except Exception as e:
            self.send(500, {"error": f"{type(e).__name__}: {e}"})

    def do_POST(self):
        # reject cross-site requests: a custom header cannot be sent by other web pages without a CORS preflight
        if self.headers.get("X-Panel") != "1":
            return self.send(403, {"error": "forbidden"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
            if self.path == "/api/job/start":
                start_job(body.get("kind"), body.get("params") or {})
            elif self.path == "/api/job/stop":
                stop_job()
            elif self.path == "/api/result/delete":
                delete_result(body)
            elif self.path == "/api/dataset/delete":
                delete_dataset(body)
            elif self.path == "/api/open":
                open_folder(body)
            elif self.path == "/api/run/rename":
                rename_run(body)
            elif self.path == "/api/run/open":
                open_run(body)
            elif self.path == "/api/run/delete":
                delete_run(body)
            elif self.path == "/api/train/control":
                set_control(body)
            elif self.path == "/api/config":
                set_config(body)
            elif self.path == "/api/setup":
                setup_arm(body)
            elif self.path == "/api/task/create":
                create_task(body)
            elif self.path == "/api/arm":
                arm_write(body)
            else:
                return self.send(404, {"error": "not found"})
            self.send(200, {"ok": True})
        except Bad as e:
            self.send(400, {"error": str(e)})
        except Exception as e:
            self.send(500, {"error": f"{type(e).__name__}: {e}"})


if __name__ == "__main__":
    srv = None
    for port in range(PORT, PORT + 10):  # 8765 may still be held by an earlier panel instance
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", port), H)
            break
        except OSError:
            continue
    if srv is None:
        sys.exit(f"No free port in {PORT}-{PORT + 9}. Close the other panel window first.")
    url = f"http://127.0.0.1:{port}"
    print(f"SO-101 panel: {url}   (Ctrl+C to stop)", flush=True)
    if "--no-browser" not in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
