"""Builds the README pictures: docs/hero.png (both arms rendered from the real SO-101 model), docs/scenarios.png and panel screenshots.

Usage: python docs/make_images.py [start.jpg ramiona.jpg]   (raw browser screenshots of the panel, 1568 px wide)
The hero needs nothing else: it renders the model with panel/render.py.
"""
import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "panel"))
BG = (243, 244, 249)


def hero():
    import render
    # the same reach, mirrored, seen from either side: leader left, follower right
    a = Image.open(io.BytesIO(render.render([22, -12, 18, 48, 0, 25], 50, -16, (1600, 1200), "leader")))
    b = Image.open(io.BytesIO(render.render([-20, -12, 18, 48, 0, 60], 125, -16, (1600, 1200), "follower")))
    # two tiles with a gap: the floors of two camera angles never line up, so the split is made on purpose
    tiles = [a.crop((180, 140, 1440, 1120)).resize((1060, 824), Image.LANCZOS), b.crop((120, 170, 1400, 1165)).resize((1060, 824), Image.LANCZOS)]
    out = Image.new("RGBA", (2160, 840), (0, 0, 0, 0))
    mask = Image.new("L", (1060, 824), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 1059, 823), 36, fill=255)
    for k, t in enumerate(tiles):
        out.paste(t, (k * 1100, 8), mask)
    out.resize((1600, 622), Image.LANCZOS).save(HERE / "hero.png", optimize=True)  # transparent around the tiles: fits light and dark GitHub


def shot(src, dst, box=(382, 4, 1162, 712)):
    """A tight crop of a panel screenshot with rounded, transparent corners: no fake window chrome."""
    im = Image.open(src).convert("RGB").crop(box)
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width - 1, im.height - 1), 16, fill=255)
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    out.paste(im, (0, 0), mask)
    out.save(dst, optimize=True)


def scenarios():
    """3x3 grid: every scenario through the front camera a dataset is recorded with (look v2), arm in a working pose."""
    sys.path.insert(0, str(HERE.parent / "sim"))
    import mujoco
    from env import PickPlaceEnv
    from scenarios import BUILTIN as SCENARIOS  # the nine built-in tasks; tasks/ examples are not part of the grid
    from PIL import ImageFont
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
    tiles = []
    for k, sc in enumerate(SCENARIOS):
        env = PickPlaceEnv(scenario=sc, look="v2")
        env.reset(seed=7 + k, arm_action=[0, -35, 45, 55, 0, 35])
        r = mujoco.Renderer(env.model, 480, 640)
        r.update_scene(env.data, camera="front")
        t = Image.fromarray(r.render())
        d = ImageDraw.Draw(t)
        label = SCENARIOS[sc]["label"]
        w = d.textlength(label, font=font)
        d.rounded_rectangle((16, 16, 40 + w, 58), 10, fill=(23, 28, 40))
        d.text((28, 20), label, font=font, fill=(250, 250, 252))
        tiles.append(t)
    grid = Image.new("RGBA", (3 * 640 + 2 * 16, 3 * 480 + 2 * 16), (0, 0, 0, 0))
    mask = Image.new("L", (640, 480), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 639, 479), 22, fill=255)
    for k, t in enumerate(tiles):
        grid.paste(t, ((k % 3) * 656, (k // 3) * 496), mask)
    grid.resize((1200, 900), Image.LANCZOS).save(HERE / "scenarios.png", optimize=True)


if __name__ == "__main__":
    hero()
    scenarios()
    if len(sys.argv) == 3:
        shot(sys.argv[1], HERE / "start.png")
        shot(sys.argv[2], HERE / "ramiona.png")
    print("ok")
