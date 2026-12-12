"""Stage 2: SO-101 pick-and-place scene in MuJoCo (table, cubes, bin, top + wrist cameras).

Single source of truth for scene + camera parameters: recording (stage 3) and policy
evaluation (stage 5) must both import this module so cameras are identical.
"""
from pathlib import Path

import mujoco
import numpy as np

from scenarios import BUILTIN, DEFAULT, MODULES, SCENARIOS

ROBOT = Path(__file__).resolve().parents[1] / "SO-ARM100/Simulation/SO101/so101_new_calib_camera.xml"
JOINTS = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]
CAM_W, CAM_H = 320, 240  # identical for recording and evaluation
CAMERAS = {"front": 55.0, "wrist": 80.0}  # name -> fovy (deg)

WRIST_FORWARD = 0.03  # m, camera offset along its view direction
FRONT_CAM_POS = (0.55, 0.0, 0.40)
FRONT_CAM_TARGET = (0.17, 0.0, 0.03)
# A "look" = front camera pose + lighting. v1 is what the first dataset was recorded with and must never change; a dataset
# remembers its look (dataset_io), so a better one can be added without breaking recorded data.
LOOKS = {"v1": {"pos": FRONT_CAM_POS, "target": FRONT_CAM_TARGET, "fovy": 55.0, "shadow_fill": True, "gripper_damping": 0.05},
         # v2 (measured, camtest): higher and a bit wider so a bin at the sector edge is never cut off, no one-sided shadow
         "v2": {"pos": (0.50, 0.0, 0.55), "target": (0.19, 0.0, 0.0), "fovy": 48.0, "shadow_fill": False, "gripper_damping": 0.16}}  # v2 also damps the gripper: it rang (+-6 deg, 6 swings) at 0.05
DEFAULT_LOOK = "v1"  # what a dataset without look.txt was recorded with
NEW_LOOK = "v2"  # what a newly created dataset gets
N_CUBES = 1
SUCCESS_CUBES = 1
CUBE_HALF = 0.0125
GRIPPER_FORCE = 0.3  # Nm clamp on the gripper actuator: stops jaws crushing into cubes
CUBE_SOLREF = [0.004, 1]
GRIPPER_KV = 0.1
CONTACT_SOLREF = [0.002, 1]  # stiff contacts on every collision geom: arm pressed into a cube/table penetrates ~1.5 mm, not ~3+
TIMESTEP = 1 / 960  # 32 substeps per 30 Hz control step; needed for the stiff contacts above (solref >= 2 * timestep)
# cube and bin both appear at random inside ONE limited sector in front of the robot. Chosen with reach_check.py:
# the arm reaches table level and bin height there, and the bin stays well clear of the robot's base.
R_RANGE = (0.20, 0.29)  # m from the base
THETA_RANGE = (-0.6, 0.6)  # rad (~ +-34 deg), 0 = straight ahead
CUBE_BIN_MIN_DIST = 0.16  # m between cube and bin centers (bin outer half-size is 0.075)
BIN_HALF = 0.055  # inner half-size
BIN_WALL_H = 0.035
PAD_HALF = 0.05  # push/place scenarios: half-size of the green target square
BLOCK_HALF = (0.015, 0.015, 0.04)  # knock scenario: the tall block
KNOCK_TILT = 0.3  # block counts as knocked over when its up axis has z-component below this (~72 deg)
BIN_SCENARIOS = {"pickplace": 1, "two": 2}  # scenarios with a bin -> cubes needed in it
PAD_SCENARIOS = ("push", "place")
PUSH_MIN_DIST, PLACE_MIN_DIST, STACK_MIN_DIST = 0.12, 0.14, 0.09
TWO_BIN_MIN_DIST = 0.11  # 'two' scenario: cube-to-bin distance (0.16 as in pickplace leaves no room for two cubes in the small sector)  # m between the objects' centers at spawn
BUTTON_TRAVEL, BUTTON_PRESSED = 0.006, 0.004  # m: cap stroke / displacement that counts as pressed
BUTTON_OFF, BUTTON_ON = [0.85, 0.15, 0.15, 1], [0.15, 0.8, 0.25, 1]
LIFT_Z, LIFT_HOLD = 0.08, 30  # lift scenario: cube above LIFT_Z for LIFT_HOLD control steps (1 s)
REST_SPEED = 0.03  # m/s: a cube counts as placed only when (nearly) at rest
CUBE_COLORS = [(0.9, 0.15, 0.15, 1), (0.15, 0.7, 0.2, 1), (0.2, 0.3, 0.9, 1)]
# Units shared by the leader, the dataset and the policy: joints in degrees, gripper 0..100 (LeRobot SO-101 convention).
# SIGN: flip a joint to -1 if it moves the wrong way (leader degrees <-> sim radians).
SIGN = np.array([1, 1, 1, 1, 1, 1.0])
GRIPPER_RAD = (-0.17453297762778586, 1.7453291995659765)


def action_to_ctrl(a):
    """6 values (deg x5, gripper 0..100) -> MuJoCo joint targets (rad)."""
    a = np.asarray(a, dtype=float)
    q = np.deg2rad(a) * SIGN
    q[5] = GRIPPER_RAD[0] + a[5] / 100.0 * (GRIPPER_RAD[1] - GRIPPER_RAD[0])
    return q


def qpos_to_state(q):
    """Inverse of action_to_ctrl: sim joint angles (rad) -> dataset units."""
    q = np.asarray(q, dtype=float)
    a = np.rad2deg(q * SIGN)
    a[5] = (q[5] - GRIPPER_RAD[0]) / (GRIPPER_RAD[1] - GRIPPER_RAD[0]) * 100.0
    return a


def _look(R_body, cam_pos, target, up=(0, 0, 1)):
    """Quaternion (in the body frame) of a camera at cam_pos looking at target (world coords)."""
    z = -(np.asarray(target) - cam_pos)
    z /= np.linalg.norm(z)
    x = np.cross(up, z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    q = np.zeros(4)
    mujoco.mju_mat2Quat(q, (R_body.T @ np.stack([x, y, z], 1)).ravel())
    return q


def build_model(scenario=DEFAULT, look=DEFAULT_LOOK):
    spec = mujoco.MjSpec.from_file(str(ROBOT))
    spec.option.timestep = TIMESTEP
    # wrist camera aimed at the gripper tips, computed from the zero pose
    m0 = spec.compile()
    d0 = mujoco.MjData(m0)
    mujoco.mj_forward(m0, d0)
    cam_pos = d0.body("wrist_camera").xpos.copy()
    R = d0.body("wrist_camera").xmat.reshape(3, 3).copy()
    target = d0.site("gripperframe").xpos + np.array([0.0, 0.0, 0.0])
    fwd = (target - cam_pos) / np.linalg.norm(target - cam_pos)
    cam_pos = cam_pos + WRIST_FORWARD * fwd  # move out of the camera module so its own lens is not in view
    spec.body("wrist_camera").add_camera(
        name="wrist", pos=R.T @ (WRIST_FORWARD * fwd), quat=_look(R, cam_pos, target), fovy=CAMERAS["wrist"])

    # The fixed finger's convex hull fills the grasp gap, so cubes get pushed instead of gripped.
    # Replace it with two boxes (finger + palm), defined in the gripperframe site axes at the zero pose.
    Rs = d0.site("gripperframe").xmat.reshape(3, 3).copy()
    sp = d0.site("gripperframe").xpos.copy()
    Rb, pb = d0.body("gripper").xmat.reshape(3, 3).copy(), d0.body("gripper").xpos.copy()
    grip = spec.body("gripper")
    for g in grip.geoms:
        if g.meshname == "wrist_roll_follower_so101_v1" and g.contype == 1:
            g.contype = g.conaffinity = 0
    for g in spec.body("moving_jaw_so101_v1").geoms:
        if g.contype == 1:
            g.friction = [2, 0.01, 0.001]
    for name, c, h in [("finger", (-0.026, 0, -0.010), (0.034, 0.008, 0.010)),
                       ("palm", (-0.080, 0, -0.006), (0.020, 0.024, 0.021))]:
        q = np.zeros(4)
        mujoco.mju_mat2Quat(q, (Rb.T @ Rs).ravel())
        grip.add_geom(name=f"fixed_{name}", type=mujoco.mjtGeom.mjGEOM_BOX, pos=Rb.T @ (sp + Rs @ np.array(c) - pb),
                      quat=q, size=h, rgba=[1, 0, 0, 0], group=3, friction=[2, 0.01, 0.001], condim=4)

    gact = spec.actuator("gripper")
    gact.forcerange = [-GRIPPER_FORCE, GRIPPER_FORCE]
    gact.biasprm[2] = -GRIPPER_KV  # default velocity feedback (2.7) + damping capped closing speed at ~0.1 rad/s under the force clamp
    spec.joint("gripper").damping = [LOOKS[look]["gripper_damping"], 0, 0]

    w = spec.worldbody
    spec.add_texture(name="sky", type=mujoco.mjtTexture.mjTEXTURE_SKYBOX, builtin=mujoco.mjtBuiltin.mjBUILTIN_GRADIENT,
                     rgb1=[0.6, 0.75, 0.9], rgb2=[0.15, 0.15, 0.2], width=512, height=512)
    w.add_light(pos=[0.2, 0, 1.5], dir=[0, 0, -1], diffuse=[0.45, 0.45, 0.45])
    L = LOOKS[look]
    # the v1 fill light comes from one side and throws the arm's shadow over one half of the table
    w.add_light(pos=[0.5, 0.5, 1.0], dir=[-0.4, -0.4, -1], diffuse=[0.3, 0.3, 0.3], castshadow=L["shadow_fill"])
    # table: top surface at z=0, robot base clamped to it
    w.add_geom(name="table", type=mujoco.mjtGeom.mjGEOM_BOX, pos=[0.2, 0, -0.02], size=[0.5, 0.5, 0.02],
               rgba=[0.75, 0.6, 0.42, 1], friction=[1, 0.005, 0.0001])
    # front camera: ~45 deg elevation, in front of the workspace looking back at the arm, cubes and bin
    front_pos = np.array(L["pos"])
    w.add_camera(name="front", pos=front_pos, quat=_look(np.eye(3), front_pos, L["target"]), fovy=L["fovy"])
    if scenario in BIN_SCENARIOS:  # bin: floor + 4 walls
        bin_body = w.add_body(name="bin", pos=[0.2, 0.2, 0])
        t = 0.01
        rgba = [0.25, 0.25, 0.3, 1]
        bin_body.add_geom(name="bin_floor", type=mujoco.mjtGeom.mjGEOM_BOX, pos=[0, 0, 0.0025],
                   size=[BIN_HALF + t, BIN_HALF + t, 0.0025], rgba=rgba)
        for i, (dx, dy, sx, sy) in enumerate([(BIN_HALF + t, 0, t, BIN_HALF + 2 * t), (-BIN_HALF - t, 0, t, BIN_HALF + 2 * t),
                                              (0, BIN_HALF + t, BIN_HALF + 2 * t, t), (0, -BIN_HALF - t, BIN_HALF + 2 * t, t)]):
            bin_body.add_geom(name=f"bin_wall{i}", type=mujoco.mjtGeom.mjGEOM_BOX, pos=[dx, dy, 0.005 + BIN_WALL_H / 2],
                       size=[sx, sy, BIN_WALL_H / 2], rgba=rgba)
    if scenario in PAD_SCENARIOS:  # flat decal (no collision): the cube has to end up on it
        pad = w.add_body(name="target", pos=[0.2, 0.2, 0])
        pad.add_geom(type=mujoco.mjtGeom.mjGEOM_BOX, pos=[0, 0, 0.0005], size=[PAD_HALF, PAD_HALF, 0.0005],
                     rgba=[0.15, 0.75, 0.3, 1], contype=0, conaffinity=0)
    if scenario == "button":  # the cap slides down on a spring; the base is visual only so the cap can sink into it
        btn = w.add_body(name="button", pos=[0.2, 0, 0])
        btn.add_geom(type=mujoco.mjtGeom.mjGEOM_CYLINDER, pos=[0, 0, 0.003], size=[0.032, 0.003], rgba=[0.2, 0.2, 0.25, 1],
                     contype=0, conaffinity=0)
        cap = btn.add_body(name="button_cap", pos=[0, 0, 0.012])
        cap.add_joint(name="button_slide", type=mujoco.mjtJoint.mjJNT_SLIDE, axis=[0, 0, 1], range=[-BUTTON_TRAVEL, 0],
                      limited=True, stiffness=300, damping=3)
        cap.add_geom(name="button_cap", type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[0.022, 0.006], mass=0.02, rgba=BUTTON_OFF)
    if scenario in MODULES and hasattr(MODULES[scenario], "build"):  # a custom task adds its own objects (tasks/*.py)
        MODULES[scenario].build(spec, w)
    for i in range(SCENARIOS[scenario]["cubes"]):
        b = w.add_body(name=f"cube{i}", pos=[0.2, 0.0, CUBE_HALF + 0.001 * i])
        b.add_freejoint()
        b.add_geom(type=mujoco.mjtGeom.mjGEOM_BOX, size=BLOCK_HALF if scenario == "knock" else [CUBE_HALF] * 3, mass=0.01, rgba=CUBE_COLORS[i % 3],
                   friction=[1.5, 0.01, 0.001], condim=4, solref=CUBE_SOLREF, solimp=[0.95, 0.99, 0.001, 0.5, 2])
    if CONTACT_SOLREF is not None:
        for g in spec.geoms:
            if g.contype == 1 and g.name != "":
                g.solref = CONTACT_SOLREF
            elif g.contype == 1:
                g.solref = CONTACT_SOLREF
    return spec.compile()


class PickPlaceEnv:
    def __init__(self, seed=None, scenario=DEFAULT, look=DEFAULT_LOOK):
        if not SCENARIOS[scenario]["sim"]:
            raise ValueError(f"Task '{scenario}' has no success() in its file, so it runs on the real arm only.")
        self.scenario, self.look = scenario, look
        self.task = MODULES.get(scenario)  # custom task module, or None for a built-in one
        self.model = build_model(scenario, look)
        self.cz = BLOCK_HALF[2] if scenario == "knock" else CUBE_HALF  # resting height of an object's centre
        self.data = mujoco.MjData(self.model)
        self.rng = np.random.default_rng(seed)
        self.renderers = {n: mujoco.Renderer(self.model, CAM_H, CAM_W) for n in CAMERAS}
        self.act_ids = [self.model.actuator(j).id for j in JOINTS]
        self.qadr = [self.model.joint(j).qposadr[0] for j in JOINTS]
        n = SCENARIOS[scenario]["cubes"]
        jn = [self.model.joint(self.model.body(f"cube{i}").jntadr[0]) for i in range(n)]
        self.cube_adr = [j.qposadr[0] for j in jn]
        self.cube_dof = [j.dofadr[0] for j in jn]
        self.robot_root = self.model.body_rootid[self.model.body("gripper").id]  # every body of the arm shares this root
        if scenario == "button":
            self.button_adr = self.model.joint("button_slide").qposadr[0]
            self.cap_geom = self.model.geom("button_cap").id
        self.substeps = max(1, round(1 / 30 / self.model.opt.timestep))  # control at 30 Hz
        self._hold = 0

    def _sample_xy(self):
        r = self.rng.uniform(*R_RANGE)
        th = self.rng.uniform(*THETA_RANGE)
        return np.array([r * np.cos(th), r * np.sin(th)])

    def _sample_apart(self, other, min_dist):
        while True:
            p = self._sample_xy()
            if np.linalg.norm(p - other) >= min_dist:
                return p

    def _put_cube(self, i, xy, z=None):
        z = self.cz + 0.0005 if z is None else z
        yaw = self.rng.uniform(0, np.pi / 2)  # random rotation about z
        a = self.cube_adr[i]
        self.data.qpos[a:a + 7] = [xy[0], xy[1], z, np.cos(yaw / 2), 0, 0, np.sin(yaw / 2)]

    def reset(self, seed=None, arm_action=None):
        """Randomize the scene (all objects inside the one reachable sector). arm_action (dataset units) puts the arm at
        that pose, else the zero pose."""
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        mujoco.mj_resetData(self.model, self.data)
        self._hold = 0
        sc = self.scenario
        if sc in ("two", "tower"):
            while True:  # greedy placement can corner itself in the small sector: after 200 misses start over
                far = []  # "two": the bin goes first, then the cubes keep clear of it
                if sc == "two":
                    self.bin_center = self._sample_xy()
                    far = [self.bin_center]
                pts, tries = [], 0
                while len(pts) < SCENARIOS[sc]["cubes"] and tries < 200:
                    tries += 1
                    p = self._sample_xy()
                    if all(np.linalg.norm(p - q) >= STACK_MIN_DIST for q in pts) and all(np.linalg.norm(p - q) >= TWO_BIN_MIN_DIST for q in far):
                        pts.append(p)
                if len(pts) == SCENARIOS[sc]["cubes"]:
                    break
            if sc == "two":
                self.model.body_pos[self.model.body("bin").id] = [*self.bin_center, 0]
            for i, p in enumerate(pts):
                self._put_cube(i, p)
        elif sc == "pickplace":
            while True:  # unchanged from the single-task version: same seed -> same scene
                cube, self.bin_center = self._sample_xy(), self._sample_xy()
                if np.linalg.norm(cube - self.bin_center) >= CUBE_BIN_MIN_DIST:
                    break
            self.model.body_pos[self.model.body("bin").id] = [*self.bin_center, 0]
            self._put_cube(0, cube)
        elif sc == "stack":
            a = self._sample_xy()
            self._put_cube(0, a)
            self._put_cube(1, self._sample_apart(a, STACK_MIN_DIST))
        elif sc in PAD_SCENARIOS:
            cube = self._sample_xy()
            self.target_center = self._sample_apart(cube, PUSH_MIN_DIST if sc == "push" else PLACE_MIN_DIST)
            self.model.body_pos[self.model.body("target").id] = [*self.target_center, 0]
            self._put_cube(0, cube)
        elif sc == "button":
            self.button_center = self._sample_xy()
            self.model.body_pos[self.model.body("button").id] = [*self.button_center, 0]
            self.model.geom_rgba[self.cap_geom] = BUTTON_OFF
        elif sc in ("lift", "knock"):
            self._put_cube(0, self._sample_xy())
        elif self.task is not None:
            if hasattr(self.task, "reset"):
                self.task.reset(self)
            else:  # default: the task's cubes anywhere in the sector, apart from each other
                pts = []
                while len(pts) < len(self.cube_adr):
                    p = self._sample_xy()
                    if all(np.linalg.norm(p - q) >= STACK_MIN_DIST for q in pts):
                        pts.append(p)
                for i, p in enumerate(pts):
                    self._put_cube(i, p)
        if arm_action is not None:
            q = action_to_ctrl(arm_action)
            self.data.qpos[self.qadr] = q
            self.data.ctrl[self.act_ids] = q
        mujoco.mj_forward(self.model, self.data)
        return self.observe()

    def step(self, target):
        """Advance one 30 Hz control step. target: dataset units (deg x5, gripper 0..100). Call observe() for images."""
        self.data.ctrl[self.act_ids] = action_to_ctrl(target)
        for _ in range(self.substeps):
            mujoco.mj_step(self.model, self.data)
        if self.scenario == "lift":
            self._hold = self._hold + 1 if self.data.qpos[self.cube_adr[0] + 2] > LIFT_Z else 0
        elif self.scenario == "button":  # the cap turns green while pressed: visible feedback in the camera images
            self.model.geom_rgba[self.cap_geom] = BUTTON_ON if self._pressed() else BUTTON_OFF
        elif self.task is not None and hasattr(self.task, "step"):  # per-step state of a custom task (timers, colours)
            self.task.step(self)

    def state(self):
        return qpos_to_state(self.data.qpos[self.qadr])

    def images(self):
        out = {}
        for n, r in self.renderers.items():
            r.update_scene(self.data, camera=n)
            out[n] = r.render().copy()
        return out

    def observe(self):
        return {"state": self.state(), "images": self.images()}

    def cubes_in_bin(self):
        if self.scenario not in BIN_SCENARIOS:
            return 0
        n = 0
        for a in self.cube_adr:
            x, y, z = self.data.qpos[a:a + 3]
            n += abs(x - self.bin_center[0]) < BIN_HALF and abs(y - self.bin_center[1]) < BIN_HALF and z < BIN_WALL_H
        return n

    def focus_xy(self):
        """Table position of the thing the task is about (first cube, or the button): used to report results per side."""
        if self.task is not None and hasattr(self.task, "focus_xy"):
            return np.asarray(self.task.focus_xy(self))
        if self.scenario == "button":
            return self.button_center
        return self.data.qpos[self.cube_adr[0]:self.cube_adr[0] + 2].copy() if self.cube_adr else np.zeros(2)

    def _cube_pos(self, i):
        a = self.cube_adr[i]
        return self.data.qpos[a:a + 3]

    def _cube_speed(self, i):
        d = self.cube_dof[i]
        return float(np.linalg.norm(self.data.qvel[d:d + 3]))

    def _touches_robot(self, i):
        """True while cube i is in contact with any part of the arm (so a cube still held does not count as placed)."""
        body = self.model.body(f"cube{i}").id
        for c in self.data.contact[:self.data.ncon]:
            b1, b2 = self.model.geom_bodyid[c.geom1], self.model.geom_bodyid[c.geom2]
            if body in (b1, b2) and self.robot_root in (self.model.body_rootid[b1], self.model.body_rootid[b2]):
                return True
        return False

    def _pressed(self):
        return self.data.qpos[self.button_adr] < -BUTTON_PRESSED

    # public names for task files (tasks/*.py): sample a spot, place a cube, read a cube's state
    sample_xy, sample_apart, put_cube = _sample_xy, _sample_apart, _put_cube
    cube_pos, cube_speed, touches_robot = _cube_pos, _cube_speed, _touches_robot

    def success(self):
        sc = self.scenario
        if self.task is not None:
            return bool(self.task.success(self))
        if sc in BIN_SCENARIOS:
            return self.cubes_in_bin() >= BIN_SCENARIOS[sc]
        if sc == "stack":  # red cube resting on the green one, hand off it, green one still on the table
            a, b = self._cube_pos(0), self._cube_pos(1)
            return (np.linalg.norm(a[:2] - b[:2]) < 0.014 and abs(a[2] - 3 * CUBE_HALF) < 0.004 and b[2] < 0.02
                    and self._cube_speed(0) < REST_SPEED and not self._touches_robot(0))
        if sc in PAD_SCENARIOS:  # "place" also needs the hand off the cube (released), "push" does not
            c = self._cube_pos(0)
            return (np.linalg.norm(c[:2] - self.target_center) < 0.02 and c[2] < 0.02 and self._cube_speed(0) < REST_SPEED
                    and (sc == "push" or not self._touches_robot(0)))
        if sc == "tower":  # red on green on blue, hand off, bottom cube still on the table
            a, b, c = (self._cube_pos(i) for i in range(3))
            return (np.linalg.norm(a[:2] - b[:2]) < 0.014 and np.linalg.norm(b[:2] - c[:2]) < 0.014
                    and abs(a[2] - 5 * CUBE_HALF) < 0.005 and abs(b[2] - 3 * CUBE_HALF) < 0.005 and c[2] < 0.02
                    and self._cube_speed(0) < REST_SPEED and not self._touches_robot(0) and not self._touches_robot(1))
        if sc == "knock":
            q = self.data.qpos[self.cube_adr[0] + 3:self.cube_adr[0] + 7]
            return 1 - 2 * (q[1] ** 2 + q[2] ** 2) < KNOCK_TILT and self._cube_pos(0)[2] < 0.03 and self._cube_speed(0) < REST_SPEED
        if sc == "button":
            return bool(self._pressed())
        if sc == "lift":
            return self._hold >= LIFT_HOLD
        raise ValueError(sc)


if __name__ == "__main__":  # self-check + preview images (one row per scenario: front | wrist)
    from PIL import Image
    rows = []
    for sc in BUILTIN:  # custom tasks have their own checks (tasks/test_tasks.py)
        env = PickPlaceEnv(seed=0, scenario=sc)
        obs = env.reset()
        assert obs["images"]["front"].shape == (CAM_H, CAM_W, 3) and not env.success(), sc
        for _ in range(30):
            env.step(np.zeros(6))
        assert not env.success(), sc  # nothing is solved by the arm just standing there
        rows.append(np.concatenate([obs["images"]["front"], env.images()["wrist"]], 1))
        # the success condition fires on a hand-made solved state
        if sc == "pickplace":
            env.data.qpos[env.cube_adr[0]:env.cube_adr[0] + 3] = [*env.bin_center, 0.02]
        elif sc == "stack":
            b = env._cube_pos(1).copy()
            env.data.qpos[env.cube_adr[0]:env.cube_adr[0] + 3] = [b[0], b[1], 3 * CUBE_HALF]
            env.data.qvel[:] = 0
            mujoco.mj_forward(env.model, env.data)
        elif sc in PAD_SCENARIOS:
            env.data.qpos[env.cube_adr[0]:env.cube_adr[0] + 3] = [*env.target_center, CUBE_HALF]
            env.data.qvel[:] = 0
        elif sc == "button":
            env.data.qpos[env.button_adr] = -BUTTON_TRAVEL
        elif sc == "lift":
            env.data.qpos[env.cube_adr[0] + 2] = 0.1
            env._hold = LIFT_HOLD
        elif sc == "two":
            for a in env.cube_adr:
                env.data.qpos[a:a + 3] = [*env.bin_center, 0.02]
        elif sc == "tower":
            c = env._cube_pos(2).copy()
            for i, k in ((1, 3), (0, 5)):
                env.data.qpos[env.cube_adr[i]:env.cube_adr[i] + 3] = [c[0], c[1], k * CUBE_HALF]
            env.data.qvel[:] = 0
            mujoco.mj_forward(env.model, env.data)
        elif sc == "knock":
            a = env.cube_adr[0]
            env.data.qpos[a + 2] = BLOCK_HALF[0]
            env.data.qpos[a + 3:a + 7] = [np.cos(np.pi / 4), np.sin(np.pi / 4), 0, 0]  # lying on its side
            env.data.qvel[:] = 0
        assert env.success(), sc
        for sd in range(200):  # spawn constraints, every object inside the sector
            env.reset(seed=sd)
            assert not env.success(), (sc, sd)
            for i in range(len(env.cube_adr)):
                x, y = env._cube_pos(i)[:2]
                assert R_RANGE[0] - 1e-6 <= np.hypot(x, y) <= R_RANGE[1] + 1e-6 and abs(np.arctan2(y, x)) <= THETA_RANGE[1] + 1e-6, (sc, sd)
        print("ok", sc)
    Image.fromarray(np.concatenate(rows, 0)).save(Path(__file__).with_name("preview.png"))
    a = np.array([10.0, -20, 30, 5, 0, 40])
    assert np.allclose(qpos_to_state(action_to_ctrl(a)), a)  # unit conversion round-trips
