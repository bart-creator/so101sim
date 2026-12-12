"""Tasks ("scenarios"): the nine built in below, plus any number of your own, one Python file each in tasks/.

Each task is its own dataset and its own policy: ACT is not conditioned on the task text.
A task file needs only TASK = {...} to be recorded on the real arm; add build/reset/success to run it in the simulator
(see tasks/README.md and tasks/example_corner.py). Plain data here: the web panel imports this module.
"""
import importlib.util
import traceback
from pathlib import Path

DEFAULT = "pickplace"
TASKS_DIR = Path(__file__).resolve().parents[1] / "tasks"

# label / goal in English; "pl" holds the Polish UI text. "task" is the instruction stored in the dataset.
BUILTIN = {
    "pickplace": {"label": "Cube into the bin", "task": "Pick up the cube and put it in the bin", "cubes": 1,
                  "goal": "Pick up the cube and drop it into the bin.",
                  "pl": {"label": "Klocek do pojemnika", "goal": "Podnieś klocek i wrzuć go do pojemnika."}},
    "stack": {"label": "Cube on cube", "task": "Pick up the red cube and stack it on the green cube", "cubes": 2,
              "goal": "Put the red cube on top of the green one.",
              "pl": {"label": "Klocek na klocku", "goal": "Postaw czerwony klocek na zielonym."}},
    "push": {"label": "Push onto the square", "task": "Push the cube onto the green target square", "cubes": 1,
             "goal": "Without grasping: push the cube onto the green square.",
             "pl": {"label": "Przepchnij na pole", "goal": "Bez chwytania: przesuń klocek na zielone pole."}},
    "button": {"label": "Press the button", "task": "Press the red button", "cubes": 0,
               "goal": "Press the red button (it turns green while pressed).",
               "pl": {"label": "Naciśnij przycisk", "goal": "Naciśnij czerwony przycisk (po naciśnięciu robi się zielony)."}},
    "place": {"label": "Place on the square", "task": "Pick up the cube and place it on the green square", "cubes": 1,
              "goal": "Pick up the cube and set it down (not push) on the green square.",
              "pl": {"label": "Postaw na polu", "goal": "Podnieś klocek i postaw go (nie pchaj) na zielonym polu."}},
    "two": {"label": "Two cubes into the bin", "task": "Put both cubes in the bin", "cubes": 2,
            "goal": "Drop both cubes into the bin.",
            "pl": {"label": "Dwa klocki do pojemnika", "goal": "Wrzuć oba klocki do pojemnika."}},
    "tower": {"label": "Tower of three", "task": "Stack the three cubes into a tower", "cubes": 3,
              "goal": "Build a tower: red on green on blue.",
              "pl": {"label": "Wieża z trzech", "goal": "Ułóż wieżę: czerwony na zielonym na niebieskim."}},
    "knock": {"label": "Knock it over", "task": "Knock the tall block over", "cubes": 1,
              "goal": "Knock the standing tall block over (no grasping).",
              "pl": {"label": "Przewróć klocek", "goal": "Przewróć stojący wysoki klocek (bez chwytania)."}},
    "lift": {"label": "Lift and hold", "task": "Pick up the cube and hold it in the air", "cubes": 1,
             "goal": "Lift the cube above 8 cm and hold it for a second.",
             "pl": {"label": "Podnieś i potrzymaj", "goal": "Podnieś klocek ponad 8 cm i trzymaj go przez sekundę."}},
}
for v in BUILTIN.values():
    v["sim"] = True

SCENARIOS = {}  # name -> metadata (JSON-safe: the panel serves it as is)
MODULES = {}  # name -> the loaded task module of a custom task
BROKEN = {}  # file name -> error text of a task file that failed to load


def load():
    """(Re)read tasks/*.py. A broken task file is reported in BROKEN instead of breaking everything else."""
    SCENARIOS.clear(), MODULES.clear(), BROKEN.clear()
    SCENARIOS.update(BUILTIN)
    for f in sorted(TASKS_DIR.glob("*.py")) if TASKS_DIR.is_dir() else []:
        if f.name.startswith("_"):
            continue
        try:
            if f.stem in BUILTIN:
                raise ValueError(f"'{f.stem}' is a built-in task name; rename the file")
            spec = importlib.util.spec_from_file_location(f"task_{f.stem}", f)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            meta = dict(getattr(m, "TASK"))
            for k in ("label", "task"):
                if not isinstance(meta.get(k), str) or not meta[k].strip():
                    raise ValueError(f"TASK needs a non-empty '{k}'")
            meta.setdefault("goal", meta["task"])
            meta["cubes"] = int(meta.get("cubes", 0))
            meta["sim"] = callable(getattr(m, "success", None))  # without a success check the task is real-arm only
            meta["custom"], meta["file"] = True, str(f)
            SCENARIOS[f.stem], MODULES[f.stem] = meta, m
        except Exception:
            BROKEN[f.name] = traceback.format_exc(limit=2)[-600:]


def text(name, key, lang="en"):
    """label/goal of a task in the UI language (custom tasks may give a "pl" dict too)."""
    s = SCENARIOS[name]
    return s.get(lang, {}).get(key) or s[key] if lang != "en" else s[key]


load()
