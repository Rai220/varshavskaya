"""One continuous, editable camera move through the reconstructed space."""

import sys, os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.resolve()))
from core import *
import optics, stage

FPS = 24
FRAMES = 432


def spline(keys, t):
    times = [k[0] for k in keys]
    i = max(0, min(len(keys) - 2, int(np.searchsorted(times, t, side="right") - 1)))
    a, b = keys[i], keys[i + 1]
    dt = b[0] - a[0]
    w = max(0, min(1, (t - a[0]) / dt))

    def vel(j):
        if j < 1 or j >= len(keys) - 1:
            return 0.0
        k, l, r = keys[j - 1], keys[j], keys[j + 1]
        if (r[1] - l[1]) * (l[1] - k[1]) < 0:
            return 0.0
        return (r[1] - k[1]) / (r[0] - k[0])

    return (
        a[1] * (2 * w**3 - 3 * w**2 + 1)
        + b[1] * (-2 * w**3 + 3 * w**2)
        + dt * (vel(i) * w * (w - 1) ** 2 + vel(i + 1) * w**2 * (w - 1))
    )


def position(frame):
    t = (frame - 1) * 18 / (FRAMES - 1)
    y = -15.38 + 1.392 * t - 1.04 * math.sin(t * math.pi * 2 / 18)
    x = spline(
        [
            (0, 5.16),
            (3.7, 4.86),
            (7.4, 3.29),
            (9.4, 3.46),
            (11.2, 4.89),
            (13.8, 5.86),
            (16.4, 6.07),
            (18, 5.97),
        ],
        t,
    )
    z = 1.606 + 0.022 * cos(0.94 * t) + 0.014 * sin(t * 1.24)
    yaw = spline(
        [
            (0, -14.1),
            (3.45, -16.7),
            (6.75, -20.9),
            (8.87, -27.3),
            (12.96, 8.2),
            (14.49, 8.4),
            (18, -7.7),
        ],
        t,
    )
    pitch = spline(
        [
            (0, 16.4),
            (3.51, 9.51),
            (6.57, 11.67),
            (8.97, 14.33),
            (11.84, 6.15),
            (15.14, 4.97),
            (18, 6.64),
        ],
        t,
    )
    return (x, y, z), (pi / 2 + radians(pitch), 0, -radians(yaw))


def build():
    stage.device()
    s = D.scenes.new("04 • Прогулка")
    for c in S.collection.children:
        if not c.name.startswith("11 •"):
            s.collection.children.link(c)
    s.world = S.world
    s.render.engine = "CYCLES"
    s.unit_settings.system = "METRIC"
    s.view_settings.view_transform = S.view_settings.view_transform
    s.view_settings.look = S.view_settings.look
    s.view_settings.exposure = S.view_settings.exposure
    for key in (
        "max_bounces",
        "diffuse_bounces",
        "glossy_bounces",
        "transmission_bounces",
        "transparent_max_bounces",
        "use_preview_denoising",
        "preview_samples",
        "use_light_tree",
        "sample_clamp_indirect",
        "adaptive_threshold",
        "device",
    ):
        setattr(s.cycles, key, getattr(S.cycles, key))
    optics.compose(s)
    route = D.collections.new("12 • Камера прогулки")
    s.collection.children.link(route)
    c = D.cameras.new("Проход • 18,5 мм")
    c.lens = 18.5
    c.sensor_width = 36
    c.clip_start = 0.055
    c.clip_end = 970
    o = addobj("Проход • от площади к витринам", c, route)
    for i in list(range(1, FRAMES, 6)) + [FRAMES]:
        o.location, o.rotation_euler = position(i)
        o.keyframe_insert(data_path="location", frame=i, group="Прогулка")
        o.keyframe_insert(data_path="rotation_euler", frame=i, group="Взгляд")
    s.frame_start = 1
    s.frame_end = FRAMES
    s.render.resolution_x = 1600
    s.render.resolution_y = 900
    s.render.resolution_percentage = 100
    s.render.use_persistent_data = True
    s.cycles.use_denoising = True
    s.render.use_motion_blur = True
    s.render.motion_blur_shutter = 0.39
    s.cycles.samples = 22
    s.cycles.max_bounces = 4
    s.cycles.diffuse_bounces = 2
    s.cycles.seed = 356
    s.cycles.use_animated_seed = False
    s.cycles.adaptive_threshold = 0.034
    s.camera = o
    s.render.fps = FPS
    s.render.filepath = "//views/walk/"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    s.render.image_settings.color_depth = "8"
    s.render.image_settings.compression = 12
    s.frame_set(1)
    return s


def samples(s, steps):
    bpy.context.window.scene = s
    s.render.resolution_x = int(os.getenv("W", 768))
    s.render.resolution_y = round(s.render.resolution_x * 0.5625)
    s.cycles.samples = int(os.getenv("SPP", 8))
    for i in steps:
        s.frame_set(i)
        status("shot %03d • %s" % (i, tuple(round(v, 2) for v in s.camera.location)))
        s.render.filepath = str(ROOT / "work" / (os.getenv("TAG", "walk") + f"{i:03d}.png"))
        bpy.ops.render.render(scene=s.name, write_still=True)


if __name__ == "__main__":
    s = build()
    steps = map(int, os.getenv("STEPS", "1,76,149,187,226,255,278,306,333,364,406,432").split(","))
    samples(s, steps)
