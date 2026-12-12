"""Press the arm onto a cube (target below what is physically possible) and measure penetration."""
import sys, numpy as np, mujoco, env
from reach_check import ik, e as _e  # noqa  (only for ik)

def trial(solref, dt):
    env.CONTACT_SOLREF = solref
    e = env.PickPlaceEnv(); m, d = e.model, e.data
    if dt: m.opt.timestep = dt; e.substeps = round(1 / 30 / dt)
    e.reset(); a = e.cube_adr[0]
    r = 0.24
    qA, qB = ik(r, 0.10), ik(r, 0.01)
    deg = lambda q: np.rad2deg(np.array([0, *q, 0, 0.0]))  # pan, lift, elbow, flex, roll, grip
    act = lambda q: np.array([0, np.rad2deg(q[0]), np.rad2deg(q[1]), np.rad2deg(q[2]), 0, 30.0])
    e.reset(arm_action=act(qA)); 
    d.qpos[a:a+7] = [r + 0.0, 0.0, 0.0125, 1, 0, 0, 0]
    for _ in range(20): e.step(act(qA))
    worst = 0
    for _ in range(60):
        e.step(act(qB))
        for c in d.contact[:d.ncon]:
            names = (m.body(m.geom_bodyid[c.geom1]).name, m.body(m.geom_bodyid[c.geom2]).name)
            if "cube0" in names and "world" not in names: worst = max(worst, -c.dist)
    return worst * 1000, d.qpos[a + 2]

for sr, dt in [(None, None), ([0.004, 1], None), ([0.004, 1], 0.001), ([0.002, 1], 0.001)]:
    p, z = trial(sr, dt)
    print(f"solref {sr} dt {dt}: worst arm-cube penetration {p:.1f} mm, cube z {z*1000:.1f} mm")
