"""Checks every custom task in this folder: it loads, its scene builds, 50 random resets stay unsolved, and (if the
file has solve()) success() fires on a solved scene. Run: python tasks/_check.py"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sim"))
from env import PickPlaceEnv  # noqa: E402
from scenarios import BROKEN, MODULES, SCENARIOS  # noqa: E402

bad = 0
for f, err in BROKEN.items():
    print(f"FAIL {f}: does not load\n{err}")
    bad += 1
for name, m in MODULES.items():
    if not SCENARIOS[name]["sim"]:
        print(f"ok   {name}: real arm only (no success())")
        continue
    try:
        env = PickPlaceEnv(seed=0, scenario=name)
        for seed in range(50):
            env.reset(seed=seed)
            env.step(np.zeros(6))
            assert not env.success(), f"solved right after reset (seed {seed})"
        if hasattr(m, "solve"):
            m.solve(env)
            env.step(env.state())
            assert env.success(), "success() is False on the scene solve() made"
        print(f"ok   {name}: sim{' + solve()' if hasattr(m, 'solve') else ''}")
    except Exception as e:
        print(f"FAIL {name}: {e}")
        bad += 1
sys.exit(1 if bad else 0)
