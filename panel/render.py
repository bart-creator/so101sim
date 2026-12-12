"""Picture of the real SO-101 model (its CAD meshes, via MuJoCo) in a given pose, for the panel's arm views.

An OpenGL context belongs to the thread that made it, and the HTTP server answers each request on its own thread,
so one worker thread owns the renderers and requests wait for it on a queue.
"""
import io
import queue
import sys
import threading
from pathlib import Path

import mujoco
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sim"))
from env import JOINTS, ROBOT, action_to_ctrl  # noqa: E402

# printed-part colours per arm, so the two arms are told apart at a glance; servos keep the model's own black
TINT = {"leader": (0.40, 0.49, 0.62, 1), "follower": (0.93, 0.70, 0.30, 1)}  # steel blue / amber
BG = (0.922, 0.922, 0.902)  # the panel's --sunk2 (#ebebe6): the picture blends into its frame
SIZES = {(480, 384), (960, 768), (1600, 1200)}  # allowed output sizes (each one is a GL framebuffer)


def _build():
    spec = mujoco.MjSpec.from_file(str(ROBOT))
    spec.visual.global_.offwidth, spec.visual.global_.offheight = 1600, 1200
    spec.visual.quality.shadowsize = 4096
    spec.visual.headlight.ambient = [0.42, 0.42, 0.45]
    spec.visual.headlight.diffuse = [0.32, 0.32, 0.32]
    spec.visual.headlight.specular = [0.05, 0.05, 0.05]
    spec.visual.rgba.fog = [*BG, 1]  # the floor fades into the background instead of ending at an edge
    spec.visual.map.fogstart, spec.visual.map.fogend = 0.75, 1.5
    spec.add_texture(name="sky", type=mujoco.mjtTexture.mjTEXTURE_SKYBOX, builtin=mujoco.mjtBuiltin.mjBUILTIN_FLAT,
                     rgb1=list(BG), rgb2=list(BG), width=64, height=64)
    spec.add_texture(name="floor", type=mujoco.mjtTexture.mjTEXTURE_2D, builtin=mujoco.mjtBuiltin.mjBUILTIN_CHECKER,
                     rgb1=[0.935, 0.935, 0.918], rgb2=[0.905, 0.905, 0.886], width=512, height=512)
    spec.add_material(name="floor", textures=["", "floor"], texrepeat=[30, 30], reflectance=0)
    w = spec.worldbody
    w.add_geom(type=mujoco.mjtGeom.mjGEOM_PLANE, size=[3, 3, 0.01], material="floor", contype=0, conaffinity=0)
    w.add_light(pos=[0.4, -0.5, 0.9], dir=[-0.4, 0.5, -0.9], diffuse=[0.42, 0.42, 0.42], castshadow=True)
    w.add_light(pos=[-0.3, 0.6, 0.7], dir=[0.3, -0.6, -0.7], diffuse=[0.2, 0.2, 0.22], castshadow=False)
    m = spec.compile()
    printed = [i for i in range(m.nmat) if not m.material(i).name.startswith(("sts3215", "floor"))]
    return m, printed


class _Worker(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.q = queue.Queue()

    def run(self):
        m, printed = _build()
        d = mujoco.MjData(m)
        qadr = [m.joint(j).qposadr[0] for j in JOINTS]
        base_rgba = m.mat_rgba.copy()
        opt = mujoco.MjvOption()
        opt.geomgroup[:] = [1, 1, 1, 0, 0, 0]  # visual meshes only, not the collision copies
        renderers = {}
        while True:
            args, box = self.q.get()
            try:
                units, az, el, (w, h), role = args
                r = renderers.get((w, h)) or renderers.setdefault((w, h), mujoco.Renderer(m, h, w))
                m.mat_rgba[:] = base_rgba
                m.mat_rgba[printed] = TINT.get(role, TINT["follower"])
                d.qpos[qadr] = action_to_ctrl(units)
                mujoco.mj_forward(m, d)
                cam = mujoco.MjvCamera()
                cam.lookat[:] = [0.16, 0.0, 0.11]
                cam.distance, cam.azimuth, cam.elevation = 0.6, az, el
                r.update_scene(d, camera=cam, scene_option=opt)
                r.scene.flags[mujoco.mjtRndFlag.mjRND_FOG] = 1
                r.scene.flags[mujoco.mjtRndFlag.mjRND_REFLECTION] = 0
                buf = io.BytesIO()
                Image.fromarray(r.render()).save(buf, "JPEG", quality=88)
                box["out"] = buf.getvalue()
            except Exception as e:  # report to the caller, keep the worker alive
                box["err"] = e
            box["done"].set()


_worker = None
_lock = threading.Lock()


def render(units, az=140.0, el=-20.0, size=(480, 384), role="follower"):
    """JPEG bytes of the arm in this pose. units: 6 joint values in LeRobot units (deg x5, gripper 0..100)."""
    global _worker
    if tuple(size) not in SIZES:
        raise ValueError("size")
    units = np.clip(np.asarray(units, float), [-200] * 5 + [0], [200] * 5 + [100])
    with _lock:
        if _worker is None:
            _worker = _Worker()
            _worker.start()
    box = {"done": threading.Event()}
    _worker.q.put(((units, float(az), float(max(-89, min(89, el))), tuple(size), role), box))
    if not box["done"].wait(20):
        raise TimeoutError("render")
    if "err" in box:
        raise box["err"]
    return box["out"]


if __name__ == "__main__":  # self-check: two poses render to different, non-empty pictures from a request thread
    out = {}
    t = threading.Thread(target=lambda: out.update(a=render([0] * 6), b=render([15, -25, 35, 20, 0, 60], role="leader")))
    t.start()
    t.join()
    assert out["a"][:2] == b"\xff\xd8" and out["a"] != out["b"]
    Path(__file__).with_name("render_check.jpg").write_bytes(out["b"])
    print("ok")
