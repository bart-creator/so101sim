"""Example custom task that runs in the simulator: push the cube into a marked corner.

Copy this file, rename it (the file name is the task id) and edit. Delete build/reset/step/success to make it a
real-arm-only task: TASK alone is enough to record and train on the physical follower.
"""
import mujoco
import numpy as np

# Shown in the panel. "task" is the instruction saved with every frame of the dataset. "cubes": standard 2.5 cm cubes
# the simulator adds for you (red, green, blue, ...), reachable as cube 0, 1, ... in the functions below.
TASK = {
    "label": "Cube into the corner",
    "task": "Push the cube into the corner marked in orange",
    "goal": "Push the cube into the orange corner mark, without grasping.",
    "cubes": 1,
    "pl": {"label": "Klocek do narożnika", "goal": "Wepchnij klocek w pomarańczowy narożnik, bez chwytania."},
}

ARM = 0.05  # m, length of each arm of the L-shaped mark


def build(spec, world):
    """Add your objects to the scene (called once). world is the MuJoCo spec's world body; see mujoco.MjSpec."""
    corner = world.add_body(name="corner", pos=[0.22, 0.1, 0])
    for name, pos, size in (("a", [ARM / 2, 0, 0.0005], [ARM / 2, 0.004, 0.0005]), ("b", [0, ARM / 2, 0.0005], [0.004, ARM / 2, 0.0005])):
        corner.add_geom(name=f"corner_{name}", type=mujoco.mjtGeom.mjGEOM_BOX, pos=pos, size=size,
                        rgba=[0.9, 0.45, 0.1, 1], contype=0, conaffinity=0)  # a decal: no collisions


def reset(env):
    """Randomise the scene (called before every episode). Use env.rng for randomness, so a seed repeats a scene."""
    env.target = env.sample_xy()
    env.model.body_pos[env.model.body("corner").id] = [*env.target, 0]
    env.put_cube(0, env.sample_apart(env.target, 0.12))


def success(env):
    """True when the task is done. Checked after every step; recording stops shortly after it turns True."""
    x, y, z = env.cube_pos(0)
    inside = np.linalg.norm([x - env.target[0] - 0.02, y - env.target[1] - 0.02]) < 0.02  # cube centre in the corner
    return inside and z < 0.02 and env.cube_speed(0) < 0.03


def solve(env):
    """Optional, for tasks/_check.py: put the scene in a solved state, so the check can confirm success() fires."""
    a = env.cube_adr[0]
    env.data.qpos[a:a + 3] = [env.target[0] + 0.02, env.target[1] + 0.02, 0.0126]
    env.data.qvel[:] = 0
