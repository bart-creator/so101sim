# Your own tasks

Every `.py` file in this folder is a task. The file name is the task id. Files starting with `_` are skipped.
The panel picks up new files when you reload it.

## Real arm only (2-arm mode)

`TASK` is all you need. You arrange the objects on your table and mark each attempt with a key.

```python
TASK = {
    "label": "Cup onto the coaster",                       # shown in the panel
    "task": "Pick up the cup and put it on the coaster",   # instruction saved in the dataset
    "goal": "Pick up the cup and set it down on the coaster.",
    "pl": {"label": "Kubek na podstawkę", "goal": "..."},  # optional Polish UI text
}
```

The panel's "New task" form (Data tab) writes such a file for you.

## Simulator too

Add the functions below and the task also runs in MuJoCo, with automatic success detection. Then it can be recorded
with the leader alone and tested on random scenes. [`example_corner.py`](example_corner.py) is a complete example.

| Function | Called | Must |
|---|---|---|
| `build(spec, world)` | once, when the scene is built | add your objects to `world` (a `mujoco.MjsBody`) |
| `reset(env)` | before every episode | place objects at random; use `env.rng` |
| `step(env)` | after every 30 Hz step, optional | update per-step state (timers, colours) |
| `success(env)` | after every step | return True when the task is done |
| `focus_xy(env)` | optional | where the task happens on the table, for per-side results |
| `solve(env)` | optional, checks only | put the scene in a solved state |

`TASK["cubes"] = n` adds n standard 2.5 cm cubes (red, green, blue, ...) as cube 0..n-1. Helpers on `env`:
`sample_xy()` (a random reachable spot), `sample_apart(xy, min_dist)`, `put_cube(i, xy)`, `cube_pos(i)`,
`cube_speed(i)`, `touches_robot(i)`, plus `env.model`, `env.data` and `env.rng`. Objects must stay inside the reachable
sector that `sample_xy()` draws from.

## Check your task

```bash
python tasks/_check.py
```

It loads every task, builds its scene, makes sure 50 random scenes do not start solved and, if the file has `solve()`,
that `success()` fires on a solved scene. A task that fails to load is listed in the panel with its error.

## Share it

A task is one file, so sharing one is a pull request with that file. See [CONTRIBUTING.md](../CONTRIBUTING.md).
