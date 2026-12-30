"""Shared metric mesh, lighting and material utilities. Blender 5.3. No add-on required."""

import bpy, bmesh, sys, os, json, random, math, time
import numpy as np
from math import sin, cos, pi, tau, radians, degrees, hypot, sqrt, atan2
from mathutils import Vector as V, Matrix, Euler
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AS = ROOT / "assets"
S = bpy.context.scene
D = bpy.data
M = {}
C = {}
TX = {}
rng = random.Random(84179)
start = time.perf_counter()


def status(s):
    print("[LIFE +%05.1fs]" % (time.perf_counter() - start), s, flush=True)


def group(name, parent=None):
    if name in C:
        return C[name]
    c = D.collections.new(name)
    if isinstance(parent, str):
        parent = group(parent)
    (parent or S.collection).children.link(c)
    C[name] = c
    return c


def addobj(name, data, col, loc=(0, 0, 0), rot=0):
    o = D.objects.new(name, data)
    (group(col) if isinstance(col, str) else col).objects.link(o)
    o.location = loc
    if isinstance(rot, (int, float)):
        o.rotation_euler.z = rot
    else:
        o.rotation_euler = rot
    return o


def color(h):
    if not isinstance(h, str):
        return tuple(h[:3]) + (1.0,)
    s = h.lstrip("#")
    a = [int(s[j : j + 2], 16) / 255 for j in range(0, 6, 2)]
    return tuple((x / 12.92 if x < 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in a) + (1.0,)


def rgb(h):
    return color(h)[:3]


def cmul(c, u):
    return tuple(max(0, min(k * u, 1.0)) for k in rgb(c))


def val(s, v):
    if hasattr(v, "node"):
        s.id_data.links.new(v, s)
    else:
        s.default_value = v
    return s


def N(t, typ, xy=(0, 0), name=None):
    n = t.nodes.new(typ)
    n.location = xy
    if name:
        n.label = name
    return n


def tex(t, file, xy=(-810, 100), uv=None, data=False):
    path = str(AS / file)
    if (path, data) not in TX:
        im = D.images.load(path, check_existing=False)
        if data:
            im.colorspace_settings.name = "Non-Color"
        TX[(path, data)] = im
    node = N(t, "ShaderNodeTexImage", xy)
    node.image = TX[(path, data)]
    if uv is not None:
        val(node.inputs[0], uv)
    return node.outputs[0]


def mathnode(t, op, a, b=None, xy=(0, 0), clamp=False):
    n = N(t, "ShaderNodeMath", xy)
    n.operation = op
    n.use_clamp = clamp
    val(n.inputs[0], a)
    if b is not None:
        val(n.inputs[1], b)
    return n.outputs[0]


def mix(t, a, b, f, xy, method="MIX"):
    n = N(t, "ShaderNodeMixRGB", xy)
    n.blend_type = method
    for s, v in zip(n.inputs, [f, a, b]):
        val(s, v)
    return n.outputs[0]


def noise(t, vec, scale, xy, det=3, rough=0.57):
    n = N(t, "ShaderNodeTexNoise", xy)
    val(n.inputs[0], vec)
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = det
    n.inputs["Roughness"].default_value = rough
    return n.outputs[0]


def ramp(t, src, steps, xy):
    n = N(t, "ShaderNodeValToRGB", xy)
    val(n.inputs[0], src)
    r = n.color_ramp
    r.elements[0].position = steps[0][0]
    r.elements[0].color = color(steps[0][1])
    r.elements[1].position = steps[-1][0]
    r.elements[1].color = color(steps[-1][1])
    for a, c in steps[1:-1]:
        r.elements.new(a).color = color(c)
    return n.outputs[0]


def bump(t, bs, source, dist, strength=0.32, xy=(-125, -235)):
    b = N(t, "ShaderNodeBump", xy)
    val(b.inputs["Distance"], dist)
    val(b.inputs["Strength"], strength)
    val(b.inputs["Height"], source)
    val(bs.inputs["Normal"], b.outputs[0])


def mat(key, c, rough=0.54, metal=0, lit=0, texnoise=None, depth=None, title=None, emit=None, spec=0.4):
    if key in M:
        return M[key]
    m = D.materials.new(title or key)
    m.diffuse_color = color(c)
    m.roughness = rough
    m.metallic = metal
    m.use_nodes = True
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    b.location = (240, 120)
    out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    out.location = (580, 130)
    for k, v in [
        ("Base Color", color(c)),
        ("Roughness", rough),
        ("Metallic", metal),
        ("Specular IOR Level", spec),
    ]:
        val(b.inputs[k], v)
    if lit:
        val(b.inputs["Emission Color"], color(emit or c))
        val(b.inputs["Emission Strength"], lit)
        if hasattr(m, "cycles"):
            m.cycles.emission_sampling = "NONE"
    if texnoise or depth:
        vec = N(t, "ShaderNodeTexCoord", (-1100, 150)).outputs["Object"]
        if texnoise:
            v = noise(t, vec, texnoise[0], (-820, 160), 4)
            col = mix(
                t, color(cmul(c, 1 - texnoise[1])), color(cmul(c, 1 + texnoise[1])), v, (-350, 200)
            )
            val(b.inputs["Base Color"], col)
        if depth:
            bump(t, b, noise(t, vec, depth[0], (-800, -240), 3), depth[1], depth[2])
    M[key] = m
    return m


def image_mat(
    key, file, base, rough=0.29, reflect=0.14, gain=0.87, bright=0.0, start=0.40, spec=0.48, metal=0.0
):
    if key in M:
        return
    m = mat(key, base, rough, metal=metal, spec=spec)
    t = m.node_tree
    bs = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    p = tex(t, file, (-1160, 180))
    if reflect > 0:
        val(
            bs.inputs["Base Color"],
            mix(t, p, (reflect, reflect, reflect, 1), 1.0, (-300, 200), "MULTIPLY"),
        )
    if gain > 0:
        val(bs.inputs["Emission Color"], p)
        if bright:
            bw = N(t, "ShaderNodeRGBToBW", (-830, -180))
            val(bw.inputs[0], p)
            k = mathnode(t, "SUBTRACT", bw.outputs[0], start, (-610, -180), True)
            v = mathnode(t, "MULTIPLY", k, bright, (-415, -180))
            g = mathnode(t, "ADD", v, gain, (-170, -180))
            val(bs.inputs["Emission Strength"], g)
        else:
            val(bs.inputs["Emission Strength"], gain)
        m.cycles.emission_sampling = "NONE"


def array_geo(name, col, verts, tri, keys, midx=None, uv=None, smooth=None, loc=(0, 0, 0), rot=0.0):
    me = D.meshes.new(name)
    coords = np.ascontiguousarray(verts, dtype=np.float32).reshape(-1, 3)
    me.vertices.add(len(coords))
    me.vertices.foreach_set("co", coords.ravel())
    if isinstance(tri, np.ndarray):
        loops = np.ascontiguousarray(tri, dtype=np.int32).ravel()
        starts = np.arange(0, loops.size, tri.shape[1], dtype=np.int32)
    else:
        counts = np.fromiter(map(len, tri), dtype=np.int32, count=len(tri))
        starts = np.cumsum(counts, dtype=np.int32) - counts
        if len(np.unique(counts)) == 1:
            loops = np.array(tri, dtype=np.int32).ravel()
        else:
            import itertools

            loops = np.fromiter(
                itertools.chain.from_iterable(tri), dtype=np.int32, count=int(counts.sum())
            )
    me.loops.add(len(loops))
    me.loops.foreach_set("vertex_index", loops)
    me.polygons.add(len(starts))
    me.polygons.foreach_set("loop_start", starts)
    for key in keys:
        me.materials.append(M[key] if isinstance(key, str) else key)
    if midx is not None and len(keys) > 1:
        me.polygons.foreach_set("material_index", np.array(midx, dtype=np.int32))
    if smooth is not None:
        s = (
            np.full(len(starts), smooth, dtype=np.bool_)
            if isinstance(smooth, bool)
            else np.asarray(smooth, dtype=np.bool_)
        )
        me.polygons.foreach_set("use_smooth", s)
    if uv is not None and len(uv):
        layer = me.uv_layers.new(name="UVMap", do_init=False)
        if isinstance(uv, dict):
            data = np.zeros((len(loops), 2), dtype="f")
            idx = starts[np.array(list(uv.keys()))]
            data[idx[:, None] + np.arange(4)[None, :]] = np.array(list(uv.values()))
        else:
            data = np.asarray(uv, dtype="f")
        layer.uv.foreach_set("vector", data.ravel())
    me.update(calc_edges=True)
    return addobj(name, me, col, loc, rot)


def bevel(o, w, s=2):
    if w > 0:
        b = o.modifiers.new("Фаски", "BEVEL")
        b.width = w
        b.segments = s
        b.limit_method = "ANGLE"
        b.angle_limit = 0.62
        b.harden_normals = True
        b.use_clamp_overlap = True
        m = o.modifiers.new("Нормали", "WEIGHTED_NORMAL")
        m.keep_sharp = True
    return o


BOX = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))


class G:
    """A batch in a local right-handed system, the viewer stands at negative local Y."""

    def __init__(self, origin=(0, 0, 0), rot=0):
        self.o = origin
        self.r = rot
        self.v = []
        self.p = []
        self.keys = {}
        self.ids = []
        self.s = []
        self.uv = {}

    def world(self, x, y, z):
        return V(
            (
                self.o[0] + cos(self.r) * x - sin(self.r) * y,
                self.o[1] + sin(self.r) * x + cos(self.r) * y,
                self.o[2] + z,
            )
        )

    def f(self, face, m, sm=False, uv=None):
        if uv is not None:
            self.uv[len(self.p)] = uv
        self.p.append(face)
        self.ids.append(self.keys.setdefault(m, len(self.keys)))
        self.s.append(sm)

    def poly(self, vs, m, sm=False, uv=None):
        n = len(self.v)
        self.v.extend(vs)
        self.f(tuple(range(n, n + len(vs))), m, sm, uv)

    def bound(self, x1, x2, y1, y2, z1, z2, m):
        l = len(self.v)
        self.v.extend(
            (
                (x1, y1, z1),
                (x2, y1, z1),
                (x2, y2, z1),
                (x1, y2, z1),
                (x1, y1, z2),
                (x2, y1, z2),
                (x2, y2, z2),
                (x1, y2, z2),
            )
        )
        for a, b, c, d in BOX:
            self.f((l + a, l + b, l + c, l + d), m)

    def box(self, x, y, z, dx, dy, dz, m, rz=0, tilt=0):
        a = dx * 0.5
        b = dy * 0.5
        c = dz * 0.5
        if not rz and not tilt:
            self.bound(x - a, x + a, y - b, y + b, z - c, z + c, m)
            return
        start = len(self.v)
        co = cos(rz)
        si = sin(rz)
        ct = cos(tilt)
        st = sin(tilt)
        for du, dv, dw in (
            (-a, -b, -c),
            (a, -b, -c),
            (a, b, -c),
            (-a, b, -c),
            (-a, -b, c),
            (a, -b, c),
            (a, b, c),
            (-a, b, c),
        ):
            v = dv * ct - dw * st
            self.v.append((x + du * co - v * si, y + du * si + v * co, z + dv * st + dw * ct))
        for face in BOX:
            self.f(tuple(i + start for i in face), m)

    def sheet(self, l, r, y, b, t, m, uv=(0, 0, 1, 1)):
        u0, v0, u1, v1 = uv[:4]
        self.poly(
            [(l, y, b), (r, y, b), (r, y, t), (l, y, t)],
            m,
            False,
            [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
        )

    def tube(self, pts, radii, m, n=7, cap=False, smooth=True):
        ps = [V(p) for p in pts]
        if isinstance(radii, (int, float)):
            radii = [radii] * len(ps)
        start = len(self.v)
        u = None
        for k, (p, r) in enumerate(zip(ps, radii)):
            d = (ps[min(len(ps) - 1, k + 1)] - ps[max(k - 1, 0)]).normalized()
            if u is None:
                u = d.orthogonal().normalized()
            v = d.cross(u).normalized()
            u = v.cross(d).normalized()
            base = len(self.v)
            for i in range(n):
                xx = cos(i * tau / n) * r
                yy = sin(i * tau / n) * r
                self.v.append(
                    (p.x + u.x * xx + v.x * yy, p.y + u.y * xx + v.y * yy, p.z + u.z * xx + v.z * yy)
                )
            if k:
                for i in range(n):
                    a = base + i
                    b = base + (i + 1) % n
                    self.f((a - n, b - n, b, a), m, smooth)
        if cap:
            self.f(tuple(range(start + n - 1, start - 1, -1)), m)
            self.f(tuple(range(base, base + n)), m)

    def rod(self, a, b, r, m, n=8, r2=None, cap=True, sm=True):
        self.tube([a, b], [r, r if r2 is None else r2], m, n, cap, sm)

    def cyl(self, x, y, z0, z1, r, m, n=12, r2=None, sm=True):
        self.rod((x, y, z0), (x, y, z1), r, m, n, r2, True, sm)

    def orb(self, x, y, z, rad, m, n=12, rings=7):
        rx, ry, rz = rad if isinstance(rad, (list, tuple, V)) else (rad, rad, rad)
        start = len(self.v)
        self.v.append((x, y, z - rz))
        for j in range(1, rings):
            a = pi * j / rings
            s = sin(a)
            c = cos(a)
            k = len(self.v)
            self.v.extend((x + rx * co * s, y + ry * si * s, z - rz * c) for co, si in circle(n))
            for i in range(n):
                a = k + i
                b = k + (i + 1) % n
                self.f((start, b, a) if j == 1 else (a - n, b - n, b, a), m, True)
        end = len(self.v)
        self.v.append((x, y, z + rz))
        for i in range(n):
            self.f((k + i, k + (i + 1) % n, end), m, True)

    def mesh(self, name, col, edge=0, segments=2):
        if not self.p:
            return
        o = array_geo(name, col, self.v, self.p, self.keys, self.ids, self.uv, self.s, self.o, self.r)
        if edge:
            bevel(o, edge, segments)
        return o


from functools import lru_cache


@lru_cache
def circle(n):
    return [(cos(tau * i / n), sin(tau * i / n)) for i in range(n)]


def light(
    col,
    name,
    kind,
    co,
    energy,
    c="fff7eb",
    size=0.1,
    direction=(0, 0, -1),
    cone=60,
    blend=0.65,
    spread=150,
):
    data = D.lights.new(name, kind)
    data.energy = energy
    data.color = rgb(c)
    if kind == "AREA":
        if isinstance(size, tuple):
            data.shape = "RECTANGLE"
            data.size, data.size_y = size
        else:
            data.shape = "DISK"
            data.size = size
        data.spread = radians(spread)
    elif kind == "SUN":
        data.angle = radians(size)
    else:
        data.shadow_soft_size = size
    if kind == "SPOT":
        data.spot_size = radians(cone)
        data.spot_blend = blend
    o = addobj(name, data, col, co)
    o.rotation_euler = V(direction).normalized().to_track_quat("-Z", "Y").to_euler()
    return o
