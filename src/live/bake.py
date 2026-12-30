"""Bake scene irradiance and elevations from the supplied Blender reconstruction.
Runs in its own background Blender. No mutation of the input file on disk."""

import sys, os, json, math, time
from pathlib import Path
import bpy, numpy as np
from mathutils import Vector, Matrix

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / "src"))
import stage
from core import D, status

S = D.scenes["01 • Бульвар"]
bpy.context.window.scene = S
out = BASE / "work/live/bakes"
out.mkdir(parents=True, exist_ok=True)
stage.device()
S.timeline_markers.clear()
S.render.use_motion_blur = False
S.render.use_compositing = False
S.render.film_transparent = True
S.render.resolution_percentage = 100
S.render.image_settings.file_format = "PNG"
S.render.image_settings.color_mode = "RGBA"
S.render.image_settings.color_depth = "8"
S.render.image_settings.compression = 15
S.render.use_persistent_data = True
S.cycles.max_bounces = 3
S.cycles.diffuse_bounces = 2
S.cycles.glossy_bounces = 2
S.cycles.use_denoising = True
S.cycles.adaptive_threshold = 0.023
S.cycles.device = S.cycles.device
S.view_settings.gamma = 1.0
S.render.dither_intensity = 0.5


# Exact display transform used by the .blend as a 3D LUT. Inputs are log-packed linear.
def lut():
    n = 48
    cols = np.linspace(0.0, 1.0, n, dtype="f")
    cols = (2.0 ** (cols * 10) - 1) / 32.0
    b, g, r = np.meshgrid(cols, cols, cols, indexing="ij")
    arr = np.stack([r, g, b, np.ones_like(b)], axis=-1)
    img = bpy.data.images.new("AgX LUT", width=n * n, height=n, alpha=True, float_buffer=True)
    img.pixels.foreach_set(arr.ravel())
    img.save_render(str(out / "display.png"), scene=S)
    bpy.data.images.remove(img)


lut()
S.view_settings.view_transform = "Standard"
S.view_settings.look = "None"
S.view_settings.exposure = -2.0
cam = D.cameras.new("Transfer")
cam.type = "ORTHO"
cam.clip_start = 0.01
cam.clip_end = 500
obj = D.objects.new("Transfer", cam)
S.collection.objects.link(obj)
S.camera = obj
meshes = [o for o in S.objects if o.type == "MESH"]
floor = next(o for o in meshes if o.name.startswith("Снежный покров"))
floor_material = floor.data.materials[0]


def view(name, center, dx, dz, distance, sx, sz, rx, rz, sp, keep):
    if (out / (name + ".png")).exists() and not os.getenv("REDO"):
        return
    S.cycles.samples = sp
    for o in meshes:
        o.visible_camera = keep(o)
    vx = Vector(dx).normalized()
    vy = Vector(dz).normalized()
    vz = vx.cross(vy)
    obj.matrix_world = Matrix([vx, vy, vz]).transposed().to_4x4()
    obj.location = Vector(center) + vz * distance
    S.render.resolution_x = rx
    S.render.resolution_y = rz
    cam.ortho_scale = max(sx, sz)
    assert abs(sx / rx - sz / rz) < 1e-5
    S.render.filepath = str(out / f"{name}.png")
    status(f"Bake {name}: {rx} x {rz} {sp} @ {S.cycles.device}")
    bpy.ops.render.render(write_still=True)
    selected = [o.name for o in meshes if o.visible_camera]
    json.dump(
        dict(center=center, x=list(vx), y=list(vy), out=list(vz), size=[sx, sz], objects=selected),
        open(out / f"{name}.json", "w"),
        ensure_ascii=False,
    )


def elevation(n, ctr, tangent, w, h, scale, fn, samples=22):
    view(n, ctr, (*tangent, 0), (0, 0, 1), 7, w, h, w * scale, h * scale, samples, fn)


def ground():
    snow = D.materials.new("Albedo")
    snow.use_nodes = True
    bs = next(n for n in snow.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bs.inputs["Base Color"].default_value = (0.8, 0.8, 0.8, 1)
    bs.inputs["Roughness"].default_value = 0.86
    bs.inputs["Specular IOR Level"].default_value = 0.18
    floor.data.materials[0] = snow
    view(
        "irradiance",
        (0, 24, 0),
        (1, 0, 0),
        (0, 1, 0),
        125,
        96,
        144,
        2560,
        3840,
        32,
        lambda o: o == floor,
    )
    floor.data.materials[0] = floor_material


def bays():
    def select(o):
        return o.name.startswith(("Пилоны", "Стилобат", "Карниз •", "Встроенный свет"))

    for k, x, y, vec, w in [
        ("east", -8.7, 25.5, (0, 1), 54),
        ("west", 8.7, 25.5, (0, -1), 54),
        ("entry", 0, 0, (1, 0), 70),
        ("end", 0, 51, (-1, 0), 58),
    ]:
        elevation(k, (x, y, 3), vec, w, 7, 52, select, 32)


def towers():
    def col(which):
        return lambda o: o.users_collection[0].name.startswith(which)

    for k, x, y, side in [
        ("east", -25.12, 33.88, "2Ак1 • восточная"),
        ("west", 25.32, 34.605, "2Ак2 • западная"),
    ]:
        for j, (vec, co) in enumerate(
            [
                ((1, 0), (x, y - 12.85)),
                ((0, 1), (x + 13.1, y)),
                ((-1, 0), (x, y + 12.85)),
                ((0, -1), (x - 13.1, y)),
            ]
        ):
            elevation(k + str(j), (*co, 42), vec, 28, 76, 29, col(side), 16)
    elevation("block", (26, 94.12, 18.5), (1, 0), 102, 41, 24, col("2Ак3"), 18)
    a = (-25.70, -86.25)
    b = (-44.22, -66.48)
    v = np.subtract(b, a)
    t = v / np.linalg.norm(v)
    for j, (p, q) in enumerate([(a, b), (b, (-63.78, -84.77))]):
        elevation(
            "across" + str(j),
            ((p[0] + q[0]) * 0.5, (p[1] + q[1]) * 0.5, 42),
            np.subtract(q, p),
            28,
            86,
            24,
            col("25к5"),
            16,
        )
    elevation("north", (-5, -143.15, 37.5), (-1, 0), 28, 79, 21, col("25к4"), 14)


for key in os.getenv("BAKE", "ground bays towers").split():
    globals()[key]()
status("Completed")
