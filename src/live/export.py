"""Dump the reconstruction meshes before bevel modifiers. Only local intermediate data."""

from pathlib import Path
import bpy, numpy as np, json, os
from mathutils import Vector
from collections import Counter

BASE = Path(__file__).resolve().parents[2]
folder = BASE / "work/live"
folder.mkdir(exist_ok=True, parents=True)
s = bpy.data.scenes["01 • Бульвар"]


def vec(col, key, n, dtype="f"):
    arr = np.empty(len(col) * n, dtype=dtype)
    col.foreach_get(key, arr)
    return arr.reshape(len(col), n)


def material(m):
    bs = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    image = next((n for n in m.node_tree.nodes if n.type == "TEX_IMAGE"), None)
    values = [i for i in m.diffuse_color[:3]] + [m.roughness, m.metallic]
    if bs:
        values += [bs.inputs["Emission Strength"].default_value]
        values += list(bs.inputs["Emission Color"].default_value[:3])
    else:
        values += [0, 0, 0, 0]
    return dict(vals=values, file=Path(image.image.filepath).name if image else "")


mats = {m.name: material(m) for m in bpy.data.materials if m.node_tree}
geom = {}
lights = []
instances = []
lookup = {}
meta = []
for ob in s.objects:
    c = ob.users_collection[0].name
    n = ob.name
    if ob.type == "LIGHT":
        q = ob.data
        lights.append([n, *ob.location, *q.color, q.energy, q.type])
        continue
    if ob.type != "MESH" or c.startswith(("01 •", "11 •")) or ob.hide_render:
        continue
    m = ob.data
    if m.name not in lookup:
        id = len(lookup)
        lookup[m.name] = id
        m.calc_loop_triangles()
        f = m.loop_triangles
        el = vec(f, "vertices", 3, "i")
        vi = vec(m.vertices, "co", 3)
        matids = vec(f, "material_index", 1, "i")
        # keep loop UV seams and use vertex normals for curved materials
        loops = vec(f, "loops", 3, "i")
        uv = (
            vec(m.uv_layers[0].uv, "vector", 2)[loops] if m.uv_layers else np.zeros((*el.shape, 2), "f")
        )
        pn = vec(f, "normal", 3)
        vn = vec(m.vertices, "normal", 3)
        sm = vec(f, "use_smooth", 1, np.bool_)
        for a, arr in zip("vemupns", [vi, el, matids, uv, pn, vn, sm]):
            geom[f"{id}{a}"] = arr
        meta.append([m.name, [q.name for q in m.materials]])
    instances.append([n, c, lookup[m.name], np.array(ob.matrix_world).tolist()])
print("instances", len(instances), "meshes", len(meta), "lights", len(lights), "mats", len(mats))
print("categories", Counter(n.split(".")[0] for n, _, _, _ in instances).most_common(30))
json.dump(
    dict(objects=instances, mesh=meta, materials=mats, lights=lights),
    open(folder / "raw.json", "w"),
    ensure_ascii=False,
)
np.savez(folder / "raw.npz", **geom)
