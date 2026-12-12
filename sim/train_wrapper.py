"""lerobot-train with two live controls, driven by a small JSON file (env PANEL_CONTROL), used by the web panel:

  {"gpu_pct": 60}      slow training down so it uses roughly that share of its full speed (10..100), changeable any time
  {"finish": true}     stop early: save a checkpoint at the current step and exit cleanly
  {"save_req": N}      raise N by one to save a checkpoint now and keep training

Usage: python train_wrapper.py <the same arguments as lerobot-train>

Limits: gpu_pct is a duty-cycle throttle (sleep after each optimizer step), not a hard GPU cap: if training is
data-loading-bound the GPU was not at 100% anyway. Batch size cannot be changed inside a running training.
"""
import json
import os
import sys
import time
from pathlib import Path

import lerobot.scripts.lerobot_train as T
from torch.optim import optimizer as torch_optimizer

CONTROL = Path(os.environ["PANEL_CONTROL"]) if os.environ.get("PANEL_CONTROL") else None
_cache = {"t": 0.0, "v": {}}


class FinishEarly(Exception):
    pass


def control():
    """Read the control file at most once per second; a missing or half-written file means 'no limits'."""
    if CONTROL is not None and time.time() - _cache["t"] > 1.0:
        _cache["t"] = time.time()
        try:
            _cache["v"] = json.loads(CONTROL.read_text())
        except (OSError, ValueError):
            pass
    return _cache["v"]


# 1) throttle: after every optimizer step sleep so that busy_time / (busy_time + sleep) ~= gpu_pct
_last = [time.perf_counter()]


def _throttle(optimizer, args, kwargs):
    now = time.perf_counter()
    pct = min(100, max(10, float(control().get("gpu_pct", 100))))
    if pct < 100:
        time.sleep((now - _last[0]) * (100 / pct - 1))
    _last[0] = time.perf_counter()


torch_optimizer.register_optimizer_step_post_hook(_throttle)

# 2) save on request / finish early: force a checkpoint at the next step boundary (finish also leaves right after it was written)
_orig_should_save, _orig_update_last = T.should_save_checkpoint, T.update_last_checkpoint
_saved = {"req": 0}  # last save_req that a checkpoint has covered
T.should_save_checkpoint = lambda step, freq, total: (_orig_should_save(step, freq, total) or bool(control().get("finish"))
                                                      or control().get("save_req", 0) > _saved["req"])


def _update_last(checkpoint_dir):
    _orig_update_last(checkpoint_dir)
    _saved["req"] = control().get("save_req", 0)
    if control().get("finish"):
        print(f"FINISH_EARLY: checkpoint saved at {checkpoint_dir}", flush=True)
        raise FinishEarly


T.update_last_checkpoint = _update_last

if __name__ == "__main__":
    try:
        T.main()
    except FinishEarly:
        sys.exit(0)
