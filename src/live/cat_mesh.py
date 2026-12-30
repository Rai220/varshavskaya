"""СберКот for the boulevard: the character with a tail, a mouth and three levels of detail.

Z is height in metres, +Y is the character's forward direction, feet stand on z=0.
Needs two more packages: uv pip install scikit-image fast-simplification
Output: assets/live/sberkot.bin (gzip). The layout is described in pack().
"""

import gzip, json, os, sys
from math import pi
from pathlib import Path

import fast_simplification
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator as Hermite
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from skimage.measure import marching_cubes

root = Path(__file__).resolve().parents[2]
OUT = Path(os.environ.get("OUT", root / "assets/live/sberkot.bin"))
UNIT = 16384
LEG, SMOOTH, EYE, SHINE, NOSE, KNIT, STRAND, FACE, MOUTH, TAIL = range(10)
VERTEX = np.dtype(
    [("p", "<i2", 3), ("style", "u1"), ("w", "u1"), ("n", "i1", 3), ("a", "u1"), ("c", "u1", 3), ("b", "u1")]
)


def unit(a):
    return a / np.maximum(1e-11, np.linalg.norm(a, axis=-1, keepdims=True))


def rgb(x):
    return np.array([int(x[i : i + 2], 16) / 255 for i in [0, 2, 4]]) if isinstance(x, str) else x


def mix(a, b, q):
    q = np.clip(q, 0, 1)[..., None]
    return rgb(a) * (1 - q) + rgb(b) * q


def smooth(a, b, v):
    q = np.clip((v - a) / (b - a), 0, 1)
    return q * q * (3 - 2 * q)


def bell(x, w):
    return np.exp(-((x / w) ** 2))


class Mesh:
    """Collects surfaces and, separately, loose strands. `far` selects the coarse tessellation."""

    def __init__(self, far=False):
        self.far = far
        self.rng = np.random.default_rng(30807)
        self.parts, self.faces, self.strands, self.count = [], [], [], 0
        self.names = {}

    def emit(self, p, f, n, c, bone, style, coat=()):
        p, n, f = p.reshape(-1, 3), unit(n.reshape(-1, 3)), f.reshape(-1, 3).astype(int)
        q = p[f]
        N = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        turned = (N * n[f].sum(1)).sum(-1) < 0
        f[turned] = f[turned, ::-1]
        c = np.broadcast_to(rgb(c), (len(p), 3))
        j = np.broadcast_to([bone, bone, 0.0] if np.isscalar(bone) else bone, (len(p), 3))
        self.parts.append(np.c_[p, n, np.clip(c, 0, 1), np.full(len(p), style), j])
        self.faces.append(f + self.count)
        self.names.setdefault(style, []).append(len(f))
        self.count += len(p)
        for layer in [] if self.far else coat:
            self.comb(p, f, n, c, j, np.linalg.norm(N, axis=1), **layer)

    def comb(self, p, f, n, c, j, area, count, flow, length, width, lift=0.46, keep=None, spread=0.22):
        """A short combed coat breaks the perfectly smooth silhouette: one triangle per strand."""
        rng = self.rng
        if keep is not None:
            area = area * keep(p[f].mean(1))
        inds = f[rng.choice(len(f), size=count, p=area / area.sum())]
        ratio = rng.dirichlet([1.4] * 3, count)
        pos, norm, tone = (np.einsum("ij,ijk->ik", ratio, a[inds]) for a in (p, n, c))
        norm = unit(norm)
        way = unit(flow(pos)) + rng.normal(size=pos.shape) * spread
        way = unit(way - norm * (way * norm).sum(-1, keepdims=True))
        size = rng.uniform(*length[:2], count) * (length[2](pos) if len(length) > 2 else 1)
        rise = lift(pos)[:, None] if callable(lift) else lift
        side = unit(np.cross(norm, way)) * rng.uniform(*width, (count, 1))
        base = pos - norm * 0.0006
        tip = pos + (rise * norm + way) * size[:, None]
        tone = tone * rng.choice(np.linspace(0.87, 1.12, 8), (count, 1))
        # Darker roots and lighter ends read as depth even without shadows.
        self.blades(base - side, base + side, tip, norm, tone * 0.93, tone * 1.05, j[inds[:, 0]])

    def blades(self, a, b, tip, norm, low, high, joints):
        k = len(a)
        self.strands.append(
            np.c_[
                np.stack([a, b, tip], 1).reshape(-1, 3),
                np.repeat(norm, 3, axis=0),
                np.clip(np.stack([low, low, high], 1), 0, 1).reshape(-1, 3),
                np.full(k * 3, STRAND),
                np.repeat(np.broadcast_to(joints, (k, 3)), 3, axis=0),
            ]
        )

    def surface(
        self, fn, us, vs, color, bone, style, wrap=False, poles=False, out=None, normal=None, coat=()
    ):
        """Tessellates p=fn(u,v). Normals come from the function, so they do not depend on the level."""
        u, v = np.meshgrid(us, vs)
        p = fn(u, v)
        if normal is None:
            h, k = 1e-4 * (us[-1] - us[0]), 1e-4 * (vs[-1] - vs[0])
            w = np.clip(v, vs[0] + 9 * k, vs[-1] - 9 * k) if poles else v
            normal = np.cross(fn(u + h, w) - fn(u - h, w), fn(u, w + k) - fn(u, w - k))
            way = p - p.reshape(-1, 3).mean(0) if out is None else np.asarray(out, float)
            if (unit(normal) * way).sum() < 0:
                normal = -normal
        rows, cols = u.shape
        pick = lambda a: (
            np.asarray(a(u, v) if callable(a) else a, float) if not isinstance(a, str) else rgb(a)
        )
        color, bone = pick(color), bone if np.isscalar(bone) else pick(bone)
        if wrap:
            cols -= 1
            cut = lambda a: a[:, :-1] if np.ndim(a) == 3 else a
            p, normal, color, bone = p[:, :-1], normal[:, :-1], cut(color), cut(bone)
        i, j = np.meshgrid(np.arange(rows - 1), np.arange(cols if wrap else cols - 1), indexing="ij")
        a, b = i * cols + j, i * cols + (j + 1) % cols
        f = np.stack([np.stack([a, b, a + cols], -1), np.stack([a + cols, b, b + cols], -1)], 2)
        flat = lambda a: a.reshape(-1, 3) if np.ndim(a) == 3 else a
        self.emit(p, f, normal, flat(color), flat(bone), style, coat)

    def egg(self, center, r, color, bone, style=SMOOTH, angles=(0, 0, 0), ns=20, ms=12):
        rot = Rotation.from_euler("xyz", angles).as_matrix()

        def ball(u, v):
            return np.stack((np.cos(v) * np.cos(u), np.cos(v) * np.sin(u), np.sin(v)), -1)

        us, vs = np.linspace(0, 2 * pi, ns + 1), np.linspace(-pi / 2, pi / 2, ms + 1)
        u, v = np.meshgrid(us, vs)
        self.surface(
            lambda u, v: center + (ball(u, v) * r) @ rot.T,
            us, vs, color, bone, style, wrap=True, normal=(ball(u, v) / r) @ rot.T,
        )  # fmt: skip

    def pipe(self, path, r, color, bone, style=SMOOTH, sides=7, ring=False):
        path = np.asarray(path, float)
        if ring:
            # A closed horizontal ring: the frame hangs on the vertical, so its ends meet exactly.
            T = unit(np.roll(path[:-1], -1, axis=0) - np.roll(path[:-1], 1, axis=0))
            T = np.vstack([T, T[:1]])
            X = unit(np.array([0, 0, 1.0]) - T[:, 2:] * T)
        else:
            T = unit(np.gradient(path, axis=0))
            X = [np.eye(3)[np.argmin(abs(T[0]))]]
            for t in T:
                X.append(unit(X[-1] - np.dot(X[-1], t) * t))
            X = np.array(X[1:])
        Y = np.cross(T, X)
        us = np.linspace(0, 2 * pi, sides + 1)
        n = X[:, None] * np.cos(us)[None, :, None] + Y[:, None] * np.sin(us)[None, :, None]
        p = path[:, None] + n * np.broadcast_to(r, (len(T),))[:, None, None]
        self.surface(lambda u, v: p, us, np.arange(len(path)), color, bone, style, wrap=True, normal=n)

    def sculpt(self, low, high, pitch, field, color, joints, style, target, coat=()):
        """Marching cubes over a smooth union of primitives, then quadric decimation to `target` faces."""
        X, Y, Z = np.ogrid[tuple(slice(a, b, pitch) for a, b in zip(low, high))]

        def egg(x, y, z, w, d, h):
            return (np.sqrt(((X - x) / w) ** 2 + ((Y - y) / d) ** 2 + ((Z - z) / h) ** 2) - 1) * min(w, d, h)

        def link(a, b, r, s):
            x, y, z = X - a[0], Y - a[1], Z - a[2]
            u, v, w = np.subtract(b, a)
            t = np.clip((x * u + y * v + z * w) / (u * u + v * v + w * w), 0, 1)
            return np.sqrt((x - u * t) ** 2 + (y - v * t) ** 2 + (z - w * t) ** 2) - (r + (s - r) * t)

        f = gaussian_filter(field(egg, link, X, Y, Z), 0.45)
        p, faces, n, _ = marching_cubes(f, level=0, allow_degenerate=False)
        p = p.astype(float) * pitch + low
        q, faces = fast_simplification.simplify(
            p.astype("f4"), faces.astype("i4"), target_count=target, agg=4
        )
        # The field gradient is a better normal than the decimated faces. skimage points it inwards.
        tree = cKDTree(p)

        def gradient(q):
            d, i = tree.query(q, 4)
            return unit(-(n[i] / (d[..., None] + 1e-5)).sum(-2))

        q = q.astype(float)
        self.emit(q, faces, gradient(q), color(q), joints(q) if callable(joints) else joints, style, coat)
        return gradient


def union(a, b, k):
    return np.minimum(a, b) - np.maximum(k - np.abs(a - b), 0) ** 2 / (4 * k)


# ---------------------------------------------------------------- skeleton

pivots = [[0, 0, 0.336], [0, 0, 0.535], [0, 0, 0.814], [-0.128, 0, 1.147], [0.128, 0, 1.147], [0, 0, 0.872]]
for s in [-1, 1]:
    x = 0.087 * s
    pivots.extend([[x, -0.007, 0.345], [x, 0.031, 0.204], [x, -0.012, 0.072], [x, 0.023, 0.028]])
for s in [-1, 1]:
    pivots.extend(
        [
            [s * 0.151, 0, 0.695],
            [s * 0.223, -0.019, 0.548],
            [s * 0.262, 0.009, 0.425],
            [s * 0.26, 0.026, 0.352],
        ]
    )
pivots.extend([[-0.095, 0.165, 1.114], [0.095, 0.165, 1.114]])
parent = [-1, 0, 1, 2, 2, 2, 0, 6, 7, 8, 0, 10, 11, 12, 1, 14, 15, 16, 1, 18, 19, 20, 2, 2]

# Relaxed S-curve of the tail. The first point lies inside the pelvis, the second one is the root joint.
spine = np.array(
    [
        [0.000, -0.080, 0.349],
        [0.000, -0.131, 0.336],
        [0.003, -0.205, 0.306],
        [0.010, -0.283, 0.290],
        [0.019, -0.355, 0.318],
        [0.022, -0.401, 0.386],
        [0.014, -0.412, 0.468],
        [-0.004, -0.401, 0.549],
        [-0.020, -0.414, 0.627],
        [-0.022, -0.455, 0.690],
    ]
)


def arc_length(points, start):
    """Spline through `points` parametrised by metres, zero at point number `start`."""
    k = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    line = CubicSpline(k, points)
    t = np.linspace(0, k[-1], 4001)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line(t), axis=0), axis=1))]
    s -= np.interp(k[start], t, s)
    return CubicSpline(s, line(t)), s[0], s[-1]


tail_line, TAIL_IN, TAIL_LENGTH = arc_length(spine, 1)
TAIL_BONES = 8
SEGMENT = TAIL_LENGTH / TAIL_BONES
for k in range(TAIL_BONES):
    parent.append(23 + k if k else 0)
    pivots.append(tail_line(k * SEGMENT).tolist())

# Transported frames: X stays lateral, Y is the back of the tail (its upper side at the root).
AXIS = np.linspace(TAIL_IN, TAIL_LENGTH, 1600)
TANGENT = unit(tail_line(AXIS, 1))
frame = [np.array([1.0, 0, 0])]
for t in TANGENT:
    frame.append(unit(frame[-1] - np.dot(frame[-1], t) * t))
ACROSS = np.array(frame[1:])
UPPER = np.cross(ACROSS, TANGENT)
UPPER *= np.sign(UPPER[0, 2])
axis_tree = cKDTree(tail_line(AXIS))


def along(p):
    """Position near the tail: metres along it, distance from the axis, angle (sine is 1 on the back), direction."""
    d, i = axis_tree.query(p)
    q = p - axis_tree.data[i]
    return AXIS[i], d, np.arctan2((q * UPPER[i]).sum(-1), (q * ACROSS[i]).sum(-1)), TANGENT[i]


def tail_joints(s):
    """Two joints per ring. The share changes smoothly from the middle of one bone to the middle of the next."""
    t = np.asarray(s) / SEGMENT
    k = np.clip(np.floor(t + 0.5), 0, TAIL_BONES - 1)
    first = np.where(k > 0, 23 + k, 0)
    share = np.where(k > 0, smooth(-0.5, 0.5, t - k), smooth(-0.42, 0.5, t))
    return np.stack([first, 24 + k, share], -1)


# ---------------------------------------------------------------- head

S = 1.30 / (432 - 27)
# Samples of one half of the frontal contour, in pixels of the first 447px reference.
# The second radius controls depth. Sculpted cheeks and the bridge are added below.
silhouette = np.array(
    [
        (192, 2, 4, 20),
        (189, 23, 31, 17),
        (181, 46, 50, 9),
        (175, 53, 57, 6),
        (166, 65, 64, 3),
        (152, 77, 70, 0),
        (137, 82.5, 71, -1),
        (124, 79.4, 71, -1),
        (114, 74.8, 70, -2),
        (101, 69.8, 68, -3),
        (90, 64, 64, -3),
        (80, 59, 59, -4),
        (70, 52, 53, -4),
        (60, 43, 44, -4),
        (53, 32, 33, -3),
        (48, 21, 22, -2),
        (45.8, 1, 1, 0),
    ]
)
profile = Hermite((432 - silhouette[:, 0]) * S, silhouette[:, 1:] * S)
HEAD_LOW, HEAD_TOP = 240 * S, 386.2 * S


def features(x, z):
    h = abs(x)
    # Eyelid sockets, padded muzzle, ridge above each eye and the chin.
    return (
        0.041 * bell(x, 0.102) * bell(z - 0.926, 0.095)
        + 0.031 * bell(h - 0.038, 0.032) * bell(z - 0.95, 0.034)
        + 0.024 * bell(x, 0.038) * bell(z - 0.99, 0.047)
        + 0.013 * bell(x, 0.061) * bell(z - 0.895, 0.031)
        - 0.018 * bell(h - 0.093, 0.052) * bell(z - 1.024, 0.043)
        + 0.009 * bell(h - 0.091, 0.078) * bell(z - 1.105, 0.027)
        - 0.009 * bell(z - 0.916 - 0.011 * (h / 0.079) ** 2, 0.008) * bell(x, 0.074)
    )


def front(x, z):
    rx, ry, cy = np.moveaxis(profile(np.clip(z, HEAD_LOW, HEAD_TOP)), -1, 0)
    cs = np.sqrt(np.maximum(0, 1 - (x / rx) ** 2))
    return ry * cs + cy + features(x, z) * smooth(0.14, 0.67, cs)


def facecolor(p):
    x, y, z = np.moveaxis(p, -1, 0)
    h = abs(x)
    lit = smooth(0.012, 0.156, y)
    c = mix("747eaa", "a5afd0", smooth(0.895, 1.192, z))
    c = mix(c, "596489", bell(h - 0.108, 0.063) * bell(z - 1.049, 0.063) * lit * 0.68)
    c = mix(c, "b5bce6", bell(z - 0.955, 0.041) * smooth(0.114, 0.199, h) * 0.73)
    c = mix(c, "746d9f", bell(z - 0.911, 0.037) * smooth(0.114, 0.182, h) * 0.53)
    ice = smooth(1.011, 0.948, z) * smooth(0.157, 0.063, h + 0.32 * (z - 0.936)) * lit
    c = mix(c, "f5f7f9", ice)
    c = mix(c, "f8fafc", bell(x, 0.064) * bell(z - 0.937, 0.075) * lit * 0.7)
    return mix(c, "6a7198", bell(z - 0.919 - 0.012 * (h / 0.079) ** 2, 0.008) * bell(x, 0.07) * lit * 0.72)


# The mouth is a dark patch lying on the muzzle. The vertex shader folds it into the smile line:
#   dz=(z+curve*x*x-p.z)*(1-talk); p.z+=dz; p.y+=slope*dz-inset*(1-smoothstep(0,ramp,talk))
mouth = dict(z=0.9165, curve=round(0.018 / 0.073**2, 4), slope=0.38, inset=0.02, ramp=0.12, jaw=0.07)


def lip(x):
    return mouth["z"] + mouth["curve"] * x * x


def jaw(x, y, z):
    """Share of the jaw bone: the chin follows the lower lip, cheeks and the upper lip stay."""
    return 0.42 * smooth(0.914, 0.882, z) * smooth(0.125, 0.045, abs(x)) * smooth(0.04, 0.15, y)


def head_joints(p):
    x, y, z = np.moveaxis(p, -1, 0)
    return np.stack([x * 0 + 2, x * 0 + 5, jaw(x, y, z)], -1)


def hood_top(p):
    a = np.arctan2(p[:, 0], p[:, 1] + 0.016)
    return 0.797 - 0.041 * np.cos(a) + 0.018


def head(m):
    def skull(u, v):
        rx, ry, cy = np.moveaxis(profile(np.clip(v, HEAD_LOW, HEAD_TOP)), -1, 0)
        x = rx * np.sin(u)
        y = cy + ry * np.cos(u) + features(x, v) * smooth(0.14, 0.67, np.cos(u))
        # Three tufts extend the cheek contour of the supplied profile. They fade before the muzzle and the nape.
        tuft = (
            0.011 * bell(v - 0.928, 0.006) + 0.014 * bell(v - 0.953, 0.007) + 0.010 * bell(v - 0.979, 0.007)
        )
        return np.stack((x + np.sign(x) * bell(np.cos(u), 0.36) * tuft, y, v), -1)

    if m.far:
        us = np.r_[np.linspace(-1.75, 1.75, 31), np.linspace(1.75, 2 * pi - 1.75, 12)[1:]]
        vs = np.r_[
            0.77, 0.79, 0.82, 0.85, 0.872, 0.89, 0.906, 0.916, 0.928, 0.941, 0.953, 0.966, 0.979, 0.994
        ]
        vs = np.r_[vs, 1.012, 1.034, 1.056, 1.08, 1.104, 1.13, 1.155, 1.18, 1.2, 1.218, 1.232, HEAD_TOP]
    else:
        # Dense where the muzzle and the cheek tufts are, sparse on the back of the head.
        us = np.r_[np.linspace(-1.8, 1.8, 65), np.linspace(1.8, 2 * pi - 1.8, 24)[1:]]
        vs = np.r_[np.linspace(HEAD_LOW, 0.895, 13), np.linspace(0.895, 0.992, 31)[1:]]
        vs = np.r_[vs, np.linspace(0.992, 1.2, 22)[1:], np.linspace(1.2, HEAD_TOP, 7)[1:]]
    vs[0], vs[-1] = HEAD_LOW, HEAD_TOP
    paint = lambda u, v: facecolor(skull(u, v))

    def muzzle(p):
        return (
            smooth(0.082, 0.062, abs(p[:, 0])) * smooth(0.93, 0.919, p[:, 2]) * smooth(0.866, 0.876, p[:, 2])
        )

    m.surface(
        skull, us, vs, paint, lambda u, v: head_joints(skull(u, v)), FACE, wrap=True,
        coat=[dict(
            count=15000, length=(0.0035, 0.0105), width=(0.0004, 0.00105), keep=lambda p: p[:, 2] > hood_top(p),
            flow=lambda p: np.c_[p[:, 0] * 5.1, -np.ones(len(p)), (p[:, 2] - 1.017) * 4.7],
            # Strands lie flat where the open mouth is drawn over them.
            lift=lambda p: 0.46 - 0.38 * muzzle(p) * (p[:, 1] > 0),
        )],
    )  # fmt: skip
    m.egg(
        [0, 0, 1.230], [0.035, 0.036, 0.010], "b9c1df", 2, FACE, ns=10 if m.far else 16, ms=4 if m.far else 6
    )
    tufts(m)
    for side in [-1, 1]:
        ear(m, side)
        eye(m, side)
        brow(m, side)
    nose(m)
    smile(m)


def tufts(m):
    """Unruly crest between the ears."""
    rng, shades = m.rng, ["bbc1dd", "b0b8d6", "c0c7df"]
    for k in range(14 if m.far else 74):
        x0, y0, h = rng.uniform(-0.034, 0.034), rng.uniform(-0.038, 0.028), rng.uniform(0.012, 0.036)
        path = [[x0, y0, 1.225], [x0 - 0.002, y0 - 0.003, 1.243], [1.23 * x0, y0 - 0.017, 1.232 + h]]
        if m.far:
            path, r = [path[0], path[2]], [0.0065, 0.0004]
        else:
            r = [0.0042, 0.0019, 0.0001]
        m.pipe(path, r, rng.choice(shades), 2, FACE, 3)
    if m.far:
        return
    k = 170
    a = np.c_[rng.uniform(-0.036, 0.036, k), rng.uniform(-0.04, 0.03, k), np.full(k, 1.236)]
    tip = np.c_[
        a[:, 0] * 1.35 + rng.normal(0, 0.004, k),
        a[:, 1] - rng.uniform(0.006, 0.02, k),
        1.25 + rng.uniform(0, 0.022, k),
    ]
    side = unit(np.c_[rng.normal(size=(k, 2)), np.zeros(k)]) * 0.0011
    tone = np.array([rgb(q) for q in rng.choice(shades, k)])
    norm = unit(tip - a + [0, 0.012, 0])
    m.blades(a - side, a + side, tip, norm, tone * 0.93, tone * 1.05, [2, 2, 0])


def ear(m, side):
    """Rounded triangular pinna with a deep pink concha."""
    bone = 3 if side < 0 else 4

    def edge(v):
        return np.maximum(0, 1 - np.clip(v, 0, 1) ** 1.4)

    def pinna(u, v, back=False):
        w = 0.083 * edge(v) ** 0.72 + 0.0009
        x = side * (0.111 + 0.053 * v + 0.014 * v * v) + w * u
        y0 = 0.009 - 0.039 * v + 0.010 * np.sin(pi * v) - 0.012 * u * side
        z = 1.102 + 0.194 * v - 0.023 * side * u * (1 - v)
        # Round the tip instead of ending in a hard angle.
        x = x - side * 0.009 * np.maximum(v, 0) ** 8
        z = z + 0.006 * np.sin(pi * v)
        rim = np.sqrt(np.maximum(0, 1 - u * u)) * np.sqrt(np.maximum(0, 1 - v * v))
        return np.stack([x, y0 + (-0.055 * rim if back else rim * (0.058 - 0.040 * inside(u, v))), z], -1)

    def inside(u, v):
        return smooth(0.88, 0.45, abs(u)) * smooth(0.995, 0.82, v) * smooth(0.085, 0.351, v)

    def fur(u, v):
        return mix("7e85ae", "b9c4df", smooth(0.42, 0.95, v))

    def concha(u, v):
        return mix(fur(u, v), mix("a34f65", "ed9aab", smooth(0.231, 0.83, v)), inside(u, v))

    # Columns follow a circle, so the rounded rim keeps its shape with few faces.
    k, r = (9, 8) if m.far else (23, 19)
    us, vs = np.sin(np.linspace(-pi / 2, pi / 2, k)), 1 - (1 - np.linspace(0, 1, r)) ** 1.25
    n = 1e-3
    for back in [False, True]:
        fn = lambda u, v, back=back: pinna(np.clip(u, -1 + n, 1 - n), np.clip(v, n, 1 - n), back)
        u, v = np.meshgrid(us, vs)
        q, h = np.clip(u, -0.985, 0.985), np.clip(v, 0.004, 0.985)
        normal = np.cross(fn(q + 0.004, h) - fn(q - 0.004, h), fn(q, h + 0.003) - fn(q, h - 0.003))
        normal *= np.sign(normal[..., 1:2]) * (-1 if back else 1)
        m.surface(
            fn, us, vs, fur if back else concha, bone, FACE, normal=normal,
            coat=[dict(
                count=420 if back else 640, length=(0.003, 0.009), width=(0.0004, 0.001),
                flow=lambda p: np.c_[p[:, 0] * 5.1, -np.ones(len(p)), (p[:, 2] - 1.017) * 4.7],
            )],
        )  # fmt: skip
    v = np.linspace(0, 1, 7 if m.far else 19)
    for u in [-1, 1]:
        m.pipe(pinna(v * 0 + u, v), 0.0055 * (1 - v) + 0.0015, "a4aece", bone, FACE, 4 if m.far else 6)


def eye(m, side):
    """Separate convex surface. Sclera and the green limbus share one chart, the lid line is swept above."""

    def outline(u, r):
        dx = 0.0508 * r * np.cos(u)
        return dx, 0.0417 * r * np.sin(u) * (0.91 + 0.09 * np.sin(u)) - 0.04 * dx * side

    def lens(dx, dz):
        """Convex cap over the eyelid outline."""
        c, d = dx / 0.0508, (dz + 0.04 * dx * side) / 0.0417
        r = np.hypot(c, d) + 1e-9
        for k in range(12):
            s = d / (0.91 + 0.09 * np.clip(d / r, -1, 1))
            r = np.hypot(c, s) + 1e-9
        x, z = 0.095 * side + dx, 1.024 + dz
        return np.stack([x, front(x, z) + 0.0023 + 0.016 * (1 - r * r), z], -1), r

    # Rings follow the pupil and the limbus, the outer ones turn into the eyelid outline.
    middle = np.array([-0.007 * side, 0.001])
    a = np.linspace(0, 2 * pi, 721)
    ox, oz = outline(a, 1)
    turn = np.unwrap(np.arctan2(oz - middle[1], ox - middle[0]))
    turn, reach = turn - 2 * pi * round((turn[0] - 0) / (2 * pi)), np.hypot(ox - middle[0], oz - middle[1])

    def chart(u, k):
        c, s = np.cos(u), np.sin(u)
        edge = np.interp((u - turn[0]) % (2 * pi) + turn[0], turn, reach)
        ring = np.minimum(
            np.minimum(k, 1.06) / np.hypot(c / 0.035, s / 0.0356), edge * (0.985 + 0.01 * np.minimum(k, 1.06))
        )
        ring = ring + (edge - ring) * np.clip(k - 1.06, 0, 1)
        return middle[0] + ring * c, middle[1] + ring * s

    def ball(u, k):
        return lens(*chart(u, k))[0]

    def pigment(u, k):
        dx, dz = chart(u, k)
        r = lens(dx, dz)[1]
        xn, zn = (dx - middle[0]) / 0.035, (dz - middle[1]) / 0.0356
        rr = np.hypot(xn, zn)
        iris = mix("105632", "87ee62", smooth(0.25, 1, rr) * (0.67 - 0.28 * zn))
        iris = mix(iris, "102c1d", smooth(0.819, 1, rr))
        if not m.far:
            iris = iris * (1 + 0.115 * np.sin(20 * u + np.sin(rr * 10))[..., None])
        iris = mix(iris, "060b0c", smooth(0.755, 0.68, rr))
        sclera = mix("ffffff", "abb2c1", smooth(0.54, 1.07, r) * 0.8)
        return mix(sclera, iris, smooth(1.06, 0.967, rr))

    if m.far:
        us, ks = np.linspace(0, 2 * pi, 25), np.array([1e-3, 0.68, 0.76, 0.9, 0.98, 1.06, 2.06])
    else:
        us = np.linspace(0, 2 * pi, 81)
        ks = np.r_[
            1e-3, 0.4, 0.68, 0.705, 0.73, 0.76, 0.81, 0.86, 0.92, 0.965, 1, 1.03, 1.06, 1.4, 1.75, 2.06
        ]
    u, k = np.meshgrid(us, ks)
    dx, dz = chart(u, k)
    h = 4e-4
    bulge = np.cross(
        lens(dx + h, dz)[0] - lens(dx - h, dz)[0],
        lens(dx, dz + h)[0] - lens(dx, dz - h)[0],
    )
    m.surface(ball, us, ks, pigment, 2, EYE, wrap=True, normal=-bulge)
    n, sides = (9, 4) if m.far else (27, 6)
    a = np.linspace(0, pi, n)
    m.pipe(lens(*outline(a, 1))[0], 0.0012 + 0.0027 * np.sin(a) ** 0.6, "424358", 2, EYE, sides)
    # The closed eye: a lash line hidden inside the eyeball until the blink flattens it.
    s = np.linspace(-1, 1, n)
    x, z = 0.095 * side + 0.044 * s, 1.024 - 0.0115 * (1 - s * s) - 0.0018 * s * side
    m.pipe(np.stack([x, front(x, z) + 0.0012, z], 1), 0.0023 - 0.0013 * s**4, "3c3d52", 2, SMOOTH, sides - 1)
    if not m.far:
        m.pipe(lens(*outline(a + pi, 1))[0], 0.00135, "828492", 2, EYE, 5)
    for a, b, r in [(-0.011, 0.015, 0.0064), (-0.017, 0.004, 0.0021), (0.012, -0.012, 0.00145)][
        : 1 if m.far else 3
    ]:
        x, z = 0.088 * side + a, 1.025 + b
        y = front(x, z) + 0.0193 - 0.016 * (((x - 0.095 * side) / 0.0508) ** 2 + ((z - 1.024) / 0.0417) ** 2)
        ns, ms = (7, 4) if m.far else (12, 6)
        m.egg([x, y, z], [r, 0.003, r * 1.14], "f2f7ff", 2, SHINE, ns=ns, ms=ms)


def brow(m, side):
    """Brow fur tapers on the outer corner."""
    rng, bone = m.rng, 22 if side < 0 else 23
    n = 9 if m.far else 24
    s = np.linspace(0, 1, n) ** 1.3
    x, z = side * (0.044 + s * 0.108), 1.119 - 0.02 * s + 0.006 * np.sin(pi * s)
    path = np.stack([x, front(x, z) + 0.003, z], axis=1)
    r = (0.005 + 0.006 * np.sin(pi * (s + 0.077))) * (1 - 0.79 * s**2) * np.sqrt(np.clip(s / 0.075, 0.02, 1))
    m.pipe(path, r, "515475", bone, FACE, 5 if m.far else 10)
    if m.far:
        return
    k = 190
    u = rng.uniform(0, 1, k)
    a = (
        np.stack([np.interp(u, s, path[:, i]) for i in range(3)], 1)
        + np.c_[np.zeros(k), np.full(k, 0.006), rng.normal(0, 0.0036, k)]
    )
    tip = (
        a
        + np.c_[
            side * rng.uniform(0.006, 0.012, k), rng.uniform(-0.002, 0.002, k), rng.uniform(-0.0005, 0.005, k)
        ]
    )
    tone = np.array([rgb(q) for q in rng.choice(["626783", "565a7c", "444858"], k)])
    up = np.array([0, 0.0007, 0.0011])
    m.blades(
        a - up,
        a + up,
        tip,
        np.broadcast_to(unit(np.array([side * 0.3, 1, 0.3])), (k, 3)),
        tone * 0.95,
        tone,
        [bone, bone, 0],
    )


def nose(m):
    """Inverted heart-shaped nose from ref. 3."""

    def heart(a, b):
        x = 0.0323 * np.cos(b) * np.cos(a) * (1 + 0.54 * np.sin(b))
        return np.stack((x, 0.277 + 0.015 * np.cos(b) * np.sin(a), 0.978 + 0.0182 * np.sin(b)), -1)

    ns, ms = (12, 7) if m.far else (28, 14)
    m.surface(
        heart, np.linspace(0, 2 * pi, ns + 1), np.linspace(-pi / 2, pi / 2, ms + 1),
        lambda a, b: mix("9c5761", "efb4ae", smooth(-0.76, 0.81, np.sin(b))), 2, NOSE, wrap=True, poles=True,
    )  # fmt: skip
    if not m.far:
        for side in [-1, 1]:
            m.egg([side * 0.019, 0.288, 0.975], [0.0043, 0.0021, 0.0025], "844753", 2, NOSE, ns=10, ms=6)


def smile(m):
    n = 15 if m.far else 49
    x = np.linspace(-0.073, 0.073, n)
    r = abs(x) / 0.073
    z = 0.916 + 0.018 * r**2 + 0.0032 * bell(x, 0.011)
    m.pipe(
        np.stack([x, front(x, z) + 0.003, z], axis=1),
        0.0035 - 0.0022 * r**3,
        "525263",
        2,
        SMOOTH,
        4 if m.far else 7,
    )
    z = np.linspace(0.917, 0.968, 5 if m.far else 15)
    m.pipe(
        np.stack([z * 0, front(z * 0, z) + 0.001, z], axis=1), 0.0015, "92909d", 2, SMOOTH, 3 if m.far else 5
    )

    # Open mouth: s runs along the smile, t from the upper lip to the lower one.
    half, depth = 0.058, 0.037

    def gape(s, t):
        x = half * s
        z = lip(x) - depth * np.maximum(0, 1 - abs(s) ** 2.3) ** 0.72 * t
        return np.stack([x, front(x, z) + 0.0006 + 0.0028 * smooth(0, 0.16, t), z], -1)

    def flesh(s, t):
        c = mix("2b0c17", "6a2234", smooth(0.1, 0.95, t))
        # A hint of the tongue with a soft groove.
        tongue = smooth(1, 0.7, np.hypot(s / 0.66, (t - 1.03) / 0.52))
        return mix(
            mix(c, mix("c25b6d", "ee929b", smooth(0.5, 0.95, t)), tongue),
            "a94a60",
            tongue * bell(s, 0.05) * 0.5,
        )

    ss, ts = (
        (np.linspace(-1, 1, 11), np.linspace(0, 1, 5))
        if m.far
        else (np.linspace(-1, 1, 33), np.linspace(0, 1, 13))
    )
    s, t = np.meshgrid(ss, ts)
    # The normals describe a hollow, so the lamps above light the tongue and not the palate.
    hollow = np.stack([-0.55 * s, 1 + 0 * s, 1.3 * (t - 0.4)], -1)
    bone = lambda s, t: head_joints(gape(s, t))
    m.surface(gape, ss, ts, flesh, bone, MOUTH, normal=hollow, out=[0, 1, 0])
    rim = gape(ss, ss * 0 + 1)
    m.pipe(
        rim + [0, 0.0004, 0],
        0.0023 * (1 - 0.55 * ss**4),
        "5a4659",
        lambda u, k: np.repeat(head_joints(rim)[:, None], u.shape[1], 1),
        MOUTH,
        3 if m.far else 6,
    )


# ---------------------------------------------------------------- body


def trousers(egg, link, X, Y, Z):
    a = egg(0, 0, 0.364, 0.182, 0.145, 0.098)
    for side in [-1, 1]:
        x = 0.087 * side
        a = union(a, link((x, 0, 0.345), (x, 0.012, 0.212), 0.096, 0.078), 0.027)
        a = union(a, link((x, 0.012, 0.221), (x, -0.012, 0.083), 0.077, 0.067), 0.021)
        a = union(a, egg(x, 0.016, 0.052, 0.073, 0.102, 0.050), 0.012)
        for j in (-1, 0, 1):
            a = union(a, egg(x + 0.045 * j, 0.087 - 0.011 * abs(j), 0.032, 0.031, 0.045, 0.032), 0.005)
    # A soft fillet leads into the tail.
    a = union(a, link((0, -0.085, 0.344), tail_line(0.016), 0.056, 0.0405), 0.036)
    # The waist stays inside the hoodie, seen from above it used to show over the hem.
    a = a + 0.026 * smooth(0.372, 0.404, Z)
    return np.maximum(a, 0.001 - Z)


def fur(p):
    """Trousers of fur, white socks and the light belly."""
    x, y, z = np.moveaxis(p, -1, 0)
    c = mix("71799a", "929cc3", smooth(0.08, 0.35, z))
    c = mix(c, "f4f6fc", smooth(0.087, 0.038, z) * smooth(-0.033, 0.051, y))
    c = mix(c, "f3f5ff", smooth(0.276, 0.371, z) * smooth(0.035, 0.13, y) * bell(x, 0.124))
    return c * (1 - 0.18 * bell(z - 0.369, 0.019))[..., None]


def plush(p):
    """Tail: a darker back, a light underside and a white tip."""
    s, d, u, _ = along(p)
    q = s / TAIL_LENGTH
    c = mix("8089b2", "a3add0", smooth(0.0, 0.75, q))
    c = mix(c, "5f6992", smooth(-0.1, 0.95, np.sin(u)) * (0.72 - 0.25 * q))
    c = mix(c, "b9c1e0", smooth(-0.3, -1, np.sin(u)) * 0.45)
    return mix(c, "f3f5fb", smooth(0.79, 0.93, q + 0.014 * np.sin(5 * u + 46 * s) + 0.01 * np.sin(3 * u)))


def socks(p):
    # The fur of the pelvis turns into the fur of the tail along the first joint.
    s, d, _, _ = along(p)
    q = smooth(0.0, 0.085, s)
    return mix(fur(p), plush(p), q * smooth(0.075, 0.05, d))


def legs(p):
    x, y, z = p.T
    j = np.where(x < 0, 6, 10)
    s, d, _, _ = along(p)
    # The root of the tail does not follow the steps, it bends with the tail.
    pairs = np.c_[j * 0, j, smooth(0.363, 0.236, z) * smooth(0.0, 0.062, abs(x)) * smooth(0.056, 0.1, d)]
    a = d < 0.056
    pairs[a] = np.c_[
        j[a] * 0,
        j[a] * 0 + 24,
        tail_joints(np.minimum(s[a], SEGMENT * 0.49))[:, 2] * smooth(0.056, 0.047, d[a]),
    ]
    a = z < 0.234
    pairs[a] = np.c_[j[a], j[a] + 1, smooth(0.234, 0.165, z[a])]
    a = z < 0.101
    pairs[a] = np.c_[j[a] + 1, j[a] + 2, smooth(0.101, 0.053, z[a])]
    a = z < 0.047
    pairs[a] = np.c_[j[a] + 2, j[a] + 3, smooth(0.047, 0.031, z[a])]
    return pairs


def torso(m):
    """Knitted hoodie with a ribbed hem, raised neckline and back drape."""
    knots = np.array(
        [
            [0.377, 0.172, 0.141],
            [0.394, 0.176, 0.144],
            [0.419, 0.1795, 0.1505],
            [0.471, 0.178, 0.146],
            [0.56, 0.175, 0.149],
            [0.65, 0.188, 0.151],
            [0.69, 0.188, 0.145],
            [0.744, 0.164, 0.128],
            [0.778, 0.094, 0.096],
            [0.791, 0.01, 0.02],
        ]
    )
    chest = Hermite(knots[:, 0], knots[:, 1:])

    def knit(u, z):
        rx, ry = np.moveaxis(chest(np.clip(z, 0.377, 0.791)), -1, 0)
        fold = (0.004 * np.sin(9 * u + z * 22) + 0.002 * np.cos(16 * u - 44 * z)) * smooth(0.416, 0.45, z)
        rx = rx + fold * bell(z - 0.47, 0.103)
        ry = ry + fold * bell(z - 0.45, 0.056)
        return np.stack((rx * np.sin(u), ry * np.cos(u), z + 0.004 * np.sin(2 * u)), -1)

    def dye(u, z):
        c = mix("23994b", "43c464", smooth(0.38, 0.66, z))
        return c * (1 - 0.23 * bell(z - 0.763, 0.044) - 0.127 * bell(z - 0.422, 0.006))[..., None]

    zs = np.r_[0.377, 0.4, 0.422, 0.46, 0.51, 0.56, 0.61, 0.65, 0.69, 0.72, 0.744, 0.764, 0.79]
    if not m.far:
        zs = np.r_[
            0.377, 0.386, 0.394, 0.403, 0.411, 0.419, 0.427, np.linspace(0.439, 0.76, 19), 0.77, 0.779, 0.79
        ]
    spine = lambda u, z: np.stack([z * 0, z * 0 + 1, smooth(0.395, 0.625, z)], -1)
    m.surface(knit, np.linspace(0, 2 * pi, 33 if m.far else 73), zs, dye, spine, KNIT, wrap=True)

    # Every rib takes four columns, so the relief is regular all around.
    ribs = 1 if m.far else 80

    def hem(t, d):
        r = 0.180 + 0.005 * np.sin(pi * d) + (0 if m.far else 0.0015 * np.sin(t * ribs))
        return np.stack((r * np.sin(t), r * 0.851 * np.cos(t), 0.381 + 0.035 * d - 0.005 * np.cos(t)), -1)

    def band(t, d):
        return mix("2a9c4a", "34b056", 0.5 + (0 if m.far else 0.5 * np.sin(t * ribs)) + d * 0)

    ts = np.linspace(0, 2 * pi, 33 if m.far else ribs * 4 + 1)
    m.surface(hem, ts, np.linspace(0, 1, 3 if m.far else 4), band, 0, KNIT, wrap=True)
    if not m.far:
        t = np.linspace(0, 2 * pi, 57)
        m.pipe(hem(t, t * 0), 0.0032, "35b566", 0, KNIT, 4, ring=True)
        m.pipe(hem(t, t * 0 + 1), 0.0032, "279253", 0, KNIT, 4, ring=True)

    def hood(a, b):
        r = 0.135 + 0.042 * np.cos(b) + 0.009 * np.sin(3 * a)
        z = 0.797 - 0.041 * np.cos(a) - 0.022 * bell(np.sin(a), 0.33) * np.cos(a) + 0.047 * np.sin(b)
        return np.stack((r * np.sin(a), r * np.cos(a) - 0.016, z), -1)

    na, nb = (24, 8) if m.far else (60, 16)
    m.surface(
        hood, np.linspace(0, 2 * pi, na + 1), np.linspace(0, 2 * pi, nb + 1), "30a755", 1, KNIT, wrap=True
    )
    m.egg(
        [0, -0.129, 0.702],
        [0.151, 0.073, 0.158],
        "28a453",
        1,
        KNIT,
        ns=16 if m.far else 32,
        ms=8 if m.far else 14,
    )
    if m.far:
        return
    t = np.linspace(-1.5, 0.6, 21)
    m.pipe(
        np.stack([t * 0, -0.129 - 0.0732 * np.cos(t), 0.702 + 0.1583 * np.sin(t)], axis=1),
        0.0022,
        "229049",
        1,
        KNIT,
        5,
    )

    # Small embroidered check at the wearer's left, from the front photo.
    def on_chest(x, z):
        rx, ry = np.moveaxis(chest(z), -1, 0)
        return np.stack((x, ry * np.sqrt(np.maximum(0, 1 - (x / rx) ** 2)) + 0.0027, z), axis=-1)

    t = np.linspace(pi * 0.38, pi * 2 + 0.33, 36)
    m.pipe(on_chest(-0.089 + 0.0149 * np.cos(t), 0.692 + 0.0149 * np.sin(t)), 0.00245, "e7ffee", 1, SMOOTH, 6)
    m.pipe(
        on_chest(np.array([-0.081, -0.089, -0.106]), np.array([0.696, 0.690, 0.705])),
        0.0025,
        "e7ffee",
        1,
        SMOOTH,
        6,
    )


def arms(m):
    for side, i in [(-1, 14), (1, 18)]:
        A, B, C, D = np.asarray(pivots[i : i + 4])

        def sleeve(egg, link, X, Y, Z):
            a = union(link(A, B, 0.078, 0.061), link(B, C, 0.062, 0.047), 0.015)
            return np.maximum(a, 0.432 - Z)

        def shades(p):
            x, y, z = p.T
            c = mix("279f4c", "43c566", smooth(0.432, 0.71, z))
            return c * (1 - 0.15 * bell(abs(x) - 0.172, 0.017) * smooth(0.513, 0.644, z))[:, None]

        def rig(p):
            x, y, z = p.T
            return np.c_[x * 0 + i, x * 0 + i + 1, smooth(0.606, 0.497, z)]

        bound = sorted([side * 0.033, side * 0.361])
        m.sculpt(
            [bound[0], -0.136, 0.4],
            [bound[1], 0.114, 0.79],
            0.005,
            sleeve,
            shades,
            rig,
            KNIT,
            380 if m.far else 1900,
        )
        t = np.linspace(0, 2 * pi, 17 if m.far else 41)
        path = np.stack(
            (C[0] + 0.047 * np.sin(t), C[1] + 0.046 * np.cos(t), C[2] + 0.021 - 0.011 * np.sin(t) * side),
            axis=1,
        )
        m.pipe(path, 0.018, "3fb961", i + 1, KNIT, 6 if m.far else 9, ring=True)
        if not m.far:
            m.pipe(path - [0, 0, 0.012], 0.009, "2ea954", i + 1, KNIT, 5, ring=True)

        def hand(egg, link, X, Y, Z):
            x = C[0] + 0.004 * side
            a = link(C, [x, 0.029, 0.363], 0.035, 0.045)
            for k in [-1, 0, 1]:
                base = [x, 0.028 + 0.025 * k, 0.365]
                end = [x - 0.012 * side, 0.032 + 0.023 * k, 0.311 + (0.011 if k else 0)]
                a = union(a, link(base, end, 0.024, 0.021), 0.007)
            thumb = link([x - 0.012 * side, 0.05, 0.394], [x - 0.021 * side, 0.117, 0.396], 0.028, 0.020)
            return union(a, thumb, 0.011)

        def glove(p):
            return mix("8590b1", "aeb9d9", smooth(0.433, 0.34, p[:, 2]))

        m.sculpt(
            [bound[0], -0.08, 0.252], [bound[1], 0.14, 0.496], 0.0039, hand, glove, i + 2, LEG, 420 if m.far else 2100,
            coat=[dict(
                count=1000, length=(0.0035, 0.0105), width=(0.0004, 0.00105), keep=lambda p: p[:, 2] < 0.436,
                flow=lambda p: np.broadcast_to([0, -0.12, -1.0], p.shape),
            )],
        )  # fmt: skip


# ---------------------------------------------------------------- tail


def tail(m, pelvis):
    sides, step = (8, SEGMENT / 5) if m.far else (22, SEGMENT / 9)
    cap = 0.066
    body = np.arange(0, TAIL_LENGTH - cap, step)
    end = TAIL_LENGTH - cap + cap * np.sin(np.linspace(0, pi / 2, 5 if m.far else 10))
    s = np.r_[TAIL_IN, TAIL_IN + 1e-4, TAIL_IN * 0.5, body, end]
    frame = [Hermite(AXIS, ACROSS), Hermite(AXIS, UPPER)]
    thick = Hermite(
        np.array([-0.2, 0, 0.12, 0.3, 0.5, 0.68, 0.82, 0.93, 1.05]) * TAIL_LENGTH,
        [0.050, 0.0425, 0.0385, 0.0370, 0.0400, 0.0470, 0.0505, 0.047, 0.038],
    )

    def fluff(u, s):
        # Locks of fur: a gentle twist of ridges, stronger towards the tip.
        k = smooth(0.02, 0.3, s) * (0.6 + 0.6 * s / TAIL_LENGTH)
        return 1 + k * (
            0.030 * np.sin(5 * u + 46 * s)
            + 0.022 * np.sin(3 * u - 71 * s + 1)
            + 0.018 * np.sin(8 * u + 30 * s)
        )

    def plume(u, s):
        s = np.clip(s, TAIL_IN, TAIL_LENGTH)
        tip = np.sqrt(np.maximum(0, 1 - np.maximum(0, (s - TAIL_LENGTH + cap) / cap) ** 2))
        r = thick(s) * tip * (fluff(u, s) if not m.far else 1) * np.where(s <= TAIL_IN, 0, 1)
        x, y = (unit(f(s)) for f in frame)
        return tail_line(s) + (x * np.cos(u)[..., None] + y * np.sin(u)[..., None]) * r[..., None]

    us = np.linspace(0, 2 * pi, sides + 1)
    u, v = np.meshgrid(us, s)
    w = np.clip(v, TAIL_IN + 0.004, TAIL_LENGTH - 0.0012)
    normal = np.cross(plume(u + 1e-3, w) - plume(u - 1e-3, w), plume(u, w + 5e-4) - plume(u, w - 5e-4))
    if (normal * (plume(u, w) - tail_line(w))).sum() < 0:
        normal = -normal
    # Shading starts from the pelvis as well: no crease of light where the two surfaces cross.
    q = smooth(0.015, 0.1, v)[..., None]
    normal = unit(normal) * q + pelvis(plume(u, v)) * (1 - q)

    def paint(u, s):
        p = plume(u, s)
        # Colours continue the pelvis, so the joint is not visible.
        return mix(fur(p), plush(p), smooth(0.0, 0.085, s))

    m.surface(
        plume, us, s, paint, lambda u, s: tail_joints(s), TAIL, wrap=True, normal=normal,
        coat=[
            dict(
                count=7600, length=(0.011, 0.024, lambda p: 0.62 + 0.38 * smooth(0.0, 0.3, along(p)[0])),
                width=(0.0006, 0.0015), flow=lambda p: along(p)[3], keep=lambda p: along(p)[0] > 0.006, spread=0.17,
                lift=lambda p: 0.36 + 0.14 * smooth(0.05, 0.4, along(p)[0]),
            )
        ],
    )  # fmt: skip


# ---------------------------------------------------------------- packing


def build(far):
    m = Mesh(far)
    pelvis = m.sculpt(
        [-0.24, -0.22, -0.011], [0.24, 0.20, 0.464], 0.0055, trousers, socks, legs, LEG, 1500 if far else 6200,
        coat=[dict(
            count=4200, length=(0.0035, 0.0105, lambda p: smooth(0.025, 0.089, p[:, 2])), width=(0.0004, 0.00105),
            flow=lambda p: np.broadcast_to([0, -0.12, -1.0], p.shape), keep=lambda p: (p[:, 2] < 0.39) & (p[:, 2] > 0.028),
        ), dict(
            # Longer fur combed along the tail covers the place where it leaves the body.
            count=620, length=(0.011, 0.021), width=(0.0006, 0.0014), spread=0.2, lift=0.3,
            flow=lambda p: along(p)[3], keep=lambda p: (along(p)[1] < 0.062) & (p[:, 1] < -0.13) & (p[:, 2] < 0.379),
        )],
    )  # fmt: skip
    torso(m)
    arms(m)
    tail(m, pelvis)
    head(m)
    return m


def quantise(a, loose=False):
    """Strands are placed at random, so their low bits do not compress. Coarser steps save a tenth of the file."""
    v = np.zeros(len(a), VERTEX)
    step, turn, tone = (2, 6, 4) if loose else (1, 1, 1)
    v["p"] = np.round(a[:, :3] * UNIT / step) * step
    v["n"] = np.round(unit(a[:, 3:6]) * 126 / turn) * turn
    v["c"] = np.minimum(np.round(a[:, 6:9] * 255 / tone) * tone, 255)
    v["style"] = a[:, 9]
    v["a"], v["b"], v["w"] = a[:, 10], a[:, 11], np.round(np.clip(a[:, 12], 0, 1) * 255)
    # One spelling per meaning: a vertex of a single bone never refers to the second one.
    v["b"][v["w"] == 0] = v["a"][v["w"] == 0]
    full = v["w"] == 255
    v["a"][full], v["w"][full] = v["b"][full], 0
    return v


def weld(a, f):
    v = quantise(a)
    _, first, inverse = np.unique(v.view("V16"), return_index=True, return_inverse=True)
    v, f = v[first], inverse.reshape(-1)[f]
    p = v["p"].astype(np.int64)[f]
    area = np.abs(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])).sum(1)
    return v, f[area > 0]


def cache_order(f, n, size=16):
    """Tipsify (Sander, Nehab, Barczak 2007): a linear-time order for the post-transform cache."""
    live = np.bincount(f.ravel(), minlength=n).tolist()
    start = np.r_[0, np.cumsum(live)].tolist()
    use = (np.argsort(f.ravel(), kind="stable") // 3).tolist()
    tri, stamp, done, out, dead = f.tolist(), [0] * n, [False] * len(f), [], []
    clock, cursor, fan = size + 1, 0, 0
    while fan >= 0:
        ring = []
        for t in use[start[fan] : start[fan + 1]]:
            if done[t]:
                continue
            done[t] = True
            out.append(t)
            for v in tri[t]:
                ring.append(v)
                dead.append(v)
                live[v] -= 1
                if clock - stamp[v] > size:
                    stamp[v] = clock
                    clock += 1
        fan, best = -1, -1
        for v in ring:
            if live[v] > 0:
                rank = clock - stamp[v] if clock - stamp[v] + 2 * live[v] <= size else 0
                if rank > best:
                    fan, best = v, rank
        while fan < 0 and dead:
            v = dead.pop()
            if live[v] > 0:
                fan = v
        while fan < 0 and cursor < n:
            if live[cursor] > 0:
                fan = cursor
            cursor += 1
    return f[out]


def arrange(v, f):
    """Vertices in the order of their first use make the index stream almost sequential."""
    f = cache_order(f, len(v))
    # Rotate every triangle to begin with its smallest vertex. The winding is preserved.
    flat = f.ravel()
    seen, first = np.unique(flat, return_index=True)
    order = seen[np.argsort(first)]
    name = np.empty(len(v), int)
    name[order] = np.arange(len(order))
    return v[order], name[f]


def morton(p):
    q = ((p - p.min(0)) / np.ptp(p, axis=0).max() * 255).astype(np.int64)
    return sum(((q[:, i] >> b) & 1) << (3 * b + i) for b in range(8) for i in range(3))


def misses(f, size=16):
    """Average number of transformed vertices per triangle for a FIFO cache."""
    stamp, clock = {}, 0
    for v in f.ravel().tolist():
        if v not in stamp or clock - stamp[v] >= size:
            stamp[v] = clock
            clock += 1
    return clock / len(f)


def pack(near, far):
    """u32 header length, JSON header padded with spaces, 16-byte vertices, u32 indices."""
    v, f = arrange(*weld(np.vstack(near.parts), np.vstack(near.faces)))
    s = quantise(np.vstack(near.strands), True)
    p = s["p"].reshape(-1, 3, 3).astype(np.int64)
    solid = np.abs(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])).sum(1) > 0
    s, p = s.reshape(-1, 3)[solid], p[solid]
    s = s[np.argsort(morton(p[:, 0]), kind="stable")].reshape(-1)
    w, g = arrange(*weld(np.vstack(far.parts), np.vstack(far.faces)))
    vertices = np.concatenate([v, s, w])
    fur = np.arange(len(s)).reshape(-1, 3) + len(v)
    indices = np.concatenate([f, fur, g + len(v) + len(s)]).astype("<u4")
    p = vertices["p"] / UNIT
    header = dict(
        n=len(vertices),
        pivots=[[round(float(q), 5) for q in b] for b in pivots],
        parent=parent,
        tail=[24, 31],
        # Level 1 is the beginning of level 0: the same surface without the strands behind it.
        lods=[
            dict(first=0, count=(len(f) + len(fur)) * 3),
            dict(first=0, count=len(f) * 3),
            dict(first=(len(f) + len(fur)) * 3, count=len(g) * 3),
        ],
        bounds=[p.min(0).round(4).tolist(), p.max(0).round(4).tolist()],
        height=round(float(p[:, 2].max()), 4),
        mouth=mouth,
    )
    text = json.dumps(header, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    raw = len(text).to_bytes(4, "little") + text + vertices.tobytes() + indices.tobytes()
    return header, vertices, indices, gzip.compress(raw, 9, mtime=0)


def check(header, v, f):
    assert v.dtype.itemsize == 16 and len(header["pivots"]) == len(header["parent"]) == 32
    assert f.max() < len(v) and v["a"].max() < 32 and v["b"].max() < 32 and v["style"].max() <= TAIL
    assert np.isfinite(np.array(header["pivots"])).all()
    assert abs(np.linalg.norm(v["n"] / 127, axis=1) - 1).max() < 0.05
    p = v["p"].astype(float) / UNIT
    q = p[f]
    N = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    loose = v["style"][f[:, 0]] == STRAND
    agree = (N * v["n"][f].sum(1)).sum(1)
    assert (agree[~loose] < 0).mean() < 0.002, (agree[~loose] < 0).mean()
    for lod in header["lods"][1:]:
        t = f[lod["first"] // 3 : (lod["first"] + lod["count"]) // 3]
        t = t[v["style"][t[:, 0]] == TAIL]
        _, name = np.unique(p[t.ravel()], axis=0, return_inverse=True)
        e = np.sort(name.reshape(-1, 3)[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1)
        assert (np.unique(e, axis=0, return_counts=True)[1] == 2).all(), "the tail is not watertight"
    sizes = [lod["count"] // 3 for lod in header["lods"]]
    assert sizes[0] <= 150000 and sizes[1] <= 60000 and sizes[2] <= 12000, sizes
    return sizes


def main():
    near, far = build(False), build(True)
    header, v, f, packed = pack(near, far)
    sizes = check(header, v, f)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    # Replace in one step: other tools may be reading the file.
    spare = OUT.with_name(OUT.name + ".part")
    spare.write_bytes(packed)
    spare.replace(OUT)
    cache = []
    for lod in header["lods"][1:]:
        cache.append(round(misses(f[lod["first"] // 3 : (lod["first"] + lod["count"]) // 3]), 3))
    print(f"{OUT.name}: {len(packed)} bytes, {len(v)} vertices, triangles {sizes}, misses {cache}")
    print("tail", round(TAIL_LENGTH, 3), "bounds", header["bounds"])
    if "-v" in sys.argv:
        for m in (near, far):
            print(
                {k: sum(a) for k, a in sorted(m.names.items())},
                len(m.strands) and sum(map(len, m.strands)) // 3,
            )


if __name__ == "__main__":
    main()
