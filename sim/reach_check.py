"""Planar IK check: for which radii r can the gripper grasp at table level AND hold a cube above a bin
with a sensible (downward-tilted) gripper pitch, without any arm part going under the table?"""
import numpy as np, mujoco, env

e = env.PickPlaceEnv(); m, d = e.model, e.data
site = m.site("gripperframe").id
J = [m.joint(j).id for j in ["shoulder_lift", "elbow_flex", "wrist_flex"]]
lo, hi = m.jnt_range[J, 0], m.jnt_range[J, 1]
rng = np.random.default_rng(0)

def pose(q, base_x=0.0):
    d.qpos[:] = 0; d.qpos[J] = q; mujoco.mj_kinematics(m, d)
    p = d.site_xpos[site]; ax = d.site_xmat[site].reshape(3, 3)[:, 0]
    return np.array([p[0], p[2], np.degrees(np.arcsin(np.clip(ax[2], -1, 1)))])

def ik(r, z, pitch_lo=-80, pitch_hi=-25):
    for _ in range(60):
        q = rng.uniform(lo, hi)
        for _ in range(80):
            x, zz, pt = pose(q)
            tgt_pt = np.clip(pt, pitch_lo, pitch_hi)       # pitch only needs to be inside the allowed band
            err = np.array([r - x, z - zz, np.radians(tgt_pt - pt) * 0.1])
            if np.linalg.norm(err[:2]) < 0.003 and pitch_lo - 1 <= pt <= pitch_hi + 1:
                mujoco.mj_forward(m, d)
                low = min(d.geom_xpos[g][2] for g in range(m.ngeom) if m.geom_contype[g] == 1 and m.geom_bodyid[g] != 0
                          and m.body(m.geom_bodyid[g]).name in ("lower_arm", "wrist", "gripper", "moving_jaw_so101_v1"))
                if low > -0.002:   # collision-geom centers above the table
                    return q
                break
            Jm = np.zeros((3, 3))
            for i in range(3):
                dq = np.zeros(3); dq[i] = 1e-5
                Jm[:, i] = (np.array([*pose(q + dq)[:2], np.radians(pose(q + dq)[2])]) - np.array([*pose(q)[:2], np.radians(pose(q)[2])])) / 1e-5
            q = np.clip(q + np.linalg.pinv(Jm, rcond=1e-3) @ err * 0.7, lo, hi)
    return None

if __name__ == "__main__":
  print("radius | grasp z=1.5cm | hold cube at z=7.5cm (above bin wall)")
  for r in np.arange(0.10, 0.34, 0.02):
    g, h = ik(r, 0.015) is not None, ik(r, 0.075) is not None
    print(f" {r:.2f}  |   {'ok ' if g else 'NO '}   |   {'ok' if h else 'NO'}")
