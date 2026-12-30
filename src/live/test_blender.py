"""Acceptance checks from a fresh process with script execution disabled."""

from pathlib import Path
import sys, os, math, time, json
import bpy, numpy as np

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "src"))
import stage

d = bpy.data
s = d.scenes["05 • Живой бульвар"]
bpy.context.window.scene = s
src = d.scenes["01 • Бульвар"]
print("Scenes", [(q.name, len(q.objects)) for q in d.scenes])
print("camera", s.camera.name)
snow = next(o for o in s.objects if o.name.startswith("01 • Снегопад"))
sprigs = [o for o in s.objects if o.name.startswith("Ветер • ")]
cars = [o for o in s.objects if o.name.startswith("Проезд • ")]
tree = max(sprigs, key=lambda o: o.dimensions.z)
emitter = next(o for o in s.objects if o.name.startswith("Освещение • огни"))
assert len(sprigs) == 253 and len(cars) == 4
for o in [snow, *sprigs]:
    assert o.name not in src.objects
    m = o.modifiers[-1]
    assert m.node_group and all(edge.is_valid for edge in m.node_group.links)
    assert not len(m.node_warnings), (o.name, list(m.node_warnings))
for o in [tree, snow]:
    m = o.modifiers[-1]
    print(
        o.name,
        [
            (x.name, getattr(m.properties.inputs, x.identifier).value)
            for x in m.node_group.interface.items_tree
            if x.in_out == "INPUT" and x.name != "Geometry"
        ],
    )


def stem():
    ob = tree.evaluated_get(bpy.context.evaluated_depsgraph_get())
    v = ob.data.vertices
    arr = np.empty(3 * len(v), np.float32)
    v.foreach_get("co", arr)
    return arr.reshape(-1, 3)


def power():
    return [
        next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        .inputs["Emission Strength"]
        .default_value
        for m in emitter.data.materials
    ]


shots = []
treeframes = []
energy = []
carx = []
t0 = time.perf_counter()
for k in [1, 25, 73, 96, 193, 307]:
    s.frame_set(k)
    bpy.context.view_layer.update()
    treeframes.append(stem())
    energy.append(power())
    carx.append(cars[0].location.x)
    print(
        "frame",
        k,
        "led",
        np.round(energy[-1], 2),
        "vehicle",
        round(carx[-1], 3),
        "delta",
        round(np.linalg.norm(treeframes[-1] - treeframes[0], axis=1).max().item(), 3),
    )
print("apply seconds", time.perf_counter() - t0)
assert np.ptp(energy, axis=0).min() > 0.05 and np.ptp(carx) > 9
assert np.max(abs(treeframes[-1] - treeframes[0])) > 0.013
assert (
    np.max(abs(treeframes[-1][treeframes[-1][:, 2] < 0.13] - treeframes[0][treeframes[0][:, 2] < 0.13]))
    < 0.00001
)
s.frame_set(1)
print(
    "geom",
    [(k) for k in dir(snow.evaluated_get(bpy.context.evaluated_depsgraph_get())) if "geometry" in k],
    flush=True,
)
geodata = snow.evaluated_get(bpy.context.evaluated_depsgraph_get()).evaluated_geometry()
ps = geodata.pointcloud
print("Point cloud", len(ps.points), [q.name for q in ps.attributes], flush=True)
assert len(ps.points) > 70000


def particles(k):
    s.frame_set(k)
    geometry = snow.evaluated_get(bpy.context.evaluated_depsgraph_get()).evaluated_geometry()
    pts = geometry.pointcloud
    loc = np.empty(len(pts.points) * 3, dtype="f")
    pts.attributes["position"].data.foreach_get("vector", loc)
    phase = np.empty(len(pts.points), dtype="f")
    pts.attributes["Выбор"].data.foreach_get("value", phase)
    order = phase.argsort()
    return phase[order], loc.reshape(-1, 3)[order]


seed0, xy0 = particles(1)
seed1, xy1 = particles(25)
_, ix, iy = np.intersect1d(seed0, seed1, return_indices=True)
delta = xy1[iy] - xy0[ix]
dz = np.median(delta, axis=0)
print("Median displacement over 1 second", len(delta), "matched,", dz)
assert dz[0] > 0.55 and dz[2] < -0.45
s.frame_set(1)
print("n meshes", len(d.meshes), "packed", sum(1 for i in d.images if i.packed_file))
if os.environ.get("RENDER"):
    stage.device()
    s.cycles.device = os.getenv("DEV", stage.S.cycles.device)
    s.render.resolution_x = int(os.getenv("W", 1248))
    s.render.resolution_y = int(s.render.resolution_x * 0.625)
    s.render.resolution_percentage = 100
    s.cycles.samples = int(os.getenv("SPP", "16"))
    for n in [1, 46]:
        s.frame_set(n)
        s.render.filepath = str(root / "work/live" / ("weather%03d.png" % n))
        bpy.ops.render.render(scene=s.name, write_still=True)
