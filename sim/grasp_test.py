"""Scripted check: close the gripper on a cube, print jaw/cube penetration and whether the cube is carried."""
import sys, mujoco, numpy as np
from env import PickPlaceEnv

def run():
    e = PickPlaceEnv(); m, d = e.model, e.data; e.reset(); a = e.cube_adr[0]
    for i, ad in enumerate(e.cube_adr[1:]): d.qpos[ad:ad+7] = [0.3, 0.3 + 0.05*i, 0.5, 1, 0, 0, 0]
    tgt = np.zeros(6); tgt[5] = 1.2
    for _ in range(30): e.step(tgt)
    sp = d.site("gripperframe").xpos.copy()
    d.qpos[a:a+7] = [sp[0]-0.03, sp[1], sp[2]+0.014, 1, 0, 0, 0]; d.qvel[:] = 0
    for _ in range(15): e.step(tgt)
    tgt[5] = -0.17
    for _ in range(40): e.step(tgt)
    pen = max([-c.dist for c in d.contact[:d.ncon] if "cube0" in (m.body(m.geom_bodyid[c.geom1]).name, m.body(m.geom_bodyid[c.geom2]).name)] or [0])
    z0 = d.qpos[a+2]; tgt[2] = -0.5
    for _ in range(60): e.step(tgt)
    print(f"max penetration {pen*1000:.1f} mm, cube carried up {(d.qpos[a+2]-z0)*100:.1f} cm")
run()
