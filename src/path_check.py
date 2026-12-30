"""Check the camera positions against the evaluated surfaces along the path."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from core import *
from mathutils.bvhtree import BVHTree

s = D.scenes["04 • Прогулка"]
bpy.context.window.scene = s
cam = s.camera
a = []
for j in range(s.frame_start, s.frame_end + 1):
    s.frame_set(j)
    a.append([*cam.location, *cam.rotation_euler])
a = np.array(a)
xyz = a[:, :3]
print("camera path", xyz.min(0), xyz.max(0), flush=True)
s.frame_set(1)
deps = bpy.context.evaluated_depsgraph_get()
deps.update()
low = xyz.min(0) - 2.8
high = xyz.max(0) + 2.8
dist = np.full(len(xyz), np.inf)
names = [""] * len(xyz)
candidate = 0
for obj in s.objects:
    if obj.type != "MESH" or obj.hide_render or obj.name.startswith("Снежный покров"):
        continue
    box = np.array([obj.matrix_world @ V(pt) for pt in obj.bound_box])
    lo = box.min(0)
    hi = box.max(0)
    if (lo > high).any() or (hi < low).any():
        continue
    test = np.linalg.norm(np.maximum(np.maximum(lo - xyz, xyz - hi), 0), axis=1)
    idx = np.nonzero(test < np.minimum(dist, 2.8))[0]
    if not len(idx):
        continue
    candidate += 1
    ob = obj.evaluated_get(deps)
    mesh = ob.to_mesh()
    coords = np.empty(len(mesh.vertices) * 3, "f")
    mesh.vertices.foreach_get("co", coords)
    coords = coords.reshape(-1, 3)
    mat = np.array(ob.matrix_world)
    coords = (coords @ mat[:3, :3].T) + mat[:3, 3]
    tree = BVHTree.FromPolygons(coords, [tuple(p.vertices) for p in mesh.polygons])
    for k in idx:
        _, _, _, d = tree.find_nearest(xyz[k])
        if d is not None and d < dist[k]:
            dist[k] = d
            names[k] = obj.name
    ob.to_mesh_clear()
p = int(np.argmin(dist))
print(
    "bounding box candidates",
    candidate,
    "minimum distance",
    round(dist[p], 4),
    "frame",
    p + 1,
    "object",
    names[p],
)
assert dist.min() > 0.55 and np.isfinite(dist.min())
output = ROOT / "assets" / "walk_path.csv"
np.savetxt(
    output,
    np.column_stack([np.arange(1, len(a) + 1), a[:, :3], np.degrees(a[:, 3:])]),
    fmt=["%d", "%.5f", "%.5f", "%.5f", "%.3f", "%.3f", "%.3f"],
    header="frame,x_m,y_m,z_m,euler_x_deg,euler_y_deg,euler_z_deg",
    delimiter=",",
    comments="",
)
