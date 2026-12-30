"""Compile the actual Blender meshes and Cycles bakes for a GPU walk-through.
All Blender geometry stays in its original coordinate system (+Z up, +Y along the street).
"""

from textures import W, A, B, L, ROOT
from pathlib import Path
from collections import defaultdict, Counter
import gzip, numpy as np, cv2 as cv, json, math, time
from functools import lru_cache
from math import pi, sin, cos

cv.setNumThreads(2)
data = json.loads((W / "raw.json").read_text())
raw = np.load(W / "raw.npz")
uvt = json.loads((W / "uv.json").read_text())
project = json.loads((W / "project.json").read_text())


def report(a):
    print(a, flush=True)


# Materials use a float lookup texture, indexed by the integer tag on each triangle.
# Rows 0..2 are diffuse + mode, emission + roughness, texture gain/range and metal.
mats = {}
table = []
photo_ids = {}
store_gain = dict(
    city=0.87,
    cross=0.49,
    ozon=1.12,
    amber=1.2,
    clinic=0.92,
    stol=1.12,
    counter=1.08,
    bread=0.96,
    cafe=0.68,
    red=0.79,
    garland=0.89,
    surf=0.76,
    pink=0.66,
    entry=0.59,
    cofix=0.87,
    meat=0.88,
    sushi=0.82,
)
sign_gain = dict(
    entry=0,
    cross=0.1,
    city=4.4,
    bread=6.7,
    counter=6.1,
    stol=4.9,
    clinic=2.2,
    amber=3.7,
    surf=6.2,
    ozon=5.1,
    sushi=6.25,
    cofix=2.88,
)


def mat(name, col=(0.3, 0.3, 0.3), mode=0, em=(0, 0, 0), rough=0.5, metal=0, base=0, gain=0, start=0):
    mats[name] = len(table)
    table.append([*col, mode, *em, rough, metal, base, gain, start])
    return mats[name]


for name, i in data["materials"].items():
    r, g, b, rough, metal, k, x, y, z = i["vals"]
    f = i["file"]
    mode = 0
    strength = (0, 0, 0)
    if name.startswith("face_"):
        mode = 1
        strength = (store_gain.get(name[5:], 0.8), 0.78, 0.54)
    elif name.startswith("sign_"):
        mode = 2
        strength = (0.56, sign_gain.get(name[5:], 4.8), 0.29)
    elif name.startswith("print"):
        mode = 3
    elif name in ["rooms", "offices"]:
        mode = 4
        strength = (0.51, 1.6, 0.19)
    elif name.startswith("needles") or name.startswith("wreath"):
        mode = 7
    elif name.startswith("led") or name in ["lemon", "star", "gilt", "glow", "tip"]:
        mode = 8
    elif name in ["glass", "wind", "lenses", "blueglass"]:
        mode = 9
    elif name.startswith("paint"):
        mode = 10
    elif name in ("wood0", "wood1", "wood2", "wood3", "corten", "wood", "bark", "twig", "ash"):
        mode = 11
    elif name in ("Снег • свежий", "rime", "ice", "flake"):
        mode = 12
    m = mat(name, (r, g, b), mode, (x * k, y * k, z * k), rough, metal, *strength)
    if f and f in uvt:
        photo_ids[m] = f
tower = mat("tower", mode=5)
pier = mat("pier", mode=6)
far = mat("far", mode=13)
assert len(table) < 255
inv = {v: k for k, v in mats.items()}


@lru_cache(None)
def mesh(i):
    v, e, m, uv, fn, vn, sm = [raw[str(i) + a] for a in "vemupns"]
    local = np.array([mats[n] for n in data["mesh"][i][1]], dtype="uint8")
    return v, e, local[m[:, 0]], uv, fn, vn, sm


def islands(i):
    v, e, *_ = mesh(i)
    d = np.zeros(len(v) + 1, "i")
    np.add.at(d, e.min(1), 1)
    np.add.at(d, e.max(1), -1)
    end = np.flatnonzero(d.cumsum()[:-1] == 0) + 1
    start = np.r_[0, end[:-1]]
    k = np.full(len(v), len(e), "i")
    np.minimum.at(k, e.min(1), np.arange(len(e)))
    ok = (end - start > 1) & (k[start] < len(e))
    return start[ok], end[ok], k[start[ok]]


def transf(v, T):
    return v @ T[:3, :3].T + T[:3, 3]


def norm(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1.0e-8)


def mapped(name, u):
    t, x, y, w, h = uvt[name]
    u[..., 0] = x + u[..., 0].clip(0, 1) * w
    u[..., 1] = y + (1 - u[..., 1].clip(0, 1)) * h
    return u


def proj(name, vertices):
    p = project[name]
    co = vertices - np.asarray(p["center"], np.float32)
    return mapped(
        name,
        np.stack(
            [
                co @ np.array(p["x"], "f") / p["size"][0] + 0.5,
                co @ np.array(p["y"], "f") / p["size"][1] + 0.5,
            ],
            -1,
        ),
    )


# Quantized vertex data. Normals are packed separately to keep small bevels.
dtype = np.dtype([("pos", "<i4", 3), ("normal", "i1", 3), ("mat", "u1"), ("uv", "<u2", 2)])
groups = defaultdict(list)
stats = Counter()


def triangles(key, p, normal, mid, uv):
    if not len(p):
        return
    stats[key[0]] += len(p)
    a = np.empty((len(p), 3), dtype=dtype)
    a["pos"] = np.rint(p * 4096).astype("i")
    a["normal"] = np.rint(normal * 127).clip(-127, 127).astype("i1")
    a["mat"] = mid[:, None]
    a["uv"] = np.rint(uv * 65535).clip(0, 65535).astype("uint16")
    groups[key].append(a.ravel())


def panel(key, tex, points, rect=(0, 0, 1, 1), direct=False):
    p = np.float32(points)
    n = norm(np.cross(p[1] - p[0], p[2] - p[0]))
    l, b, r, t = rect
    uv = np.float32([[l, b], [r, b], [r, t], [l, t]])
    uv = proj(tex, p) if direct else mapped(tex, uv)
    ii = [[0, 1, 2], [0, 2, 3]]
    triangles(key, p[ii], n, np.array([far, far]), uv[ii])


def highrise(col, r):
    # Facade detail of more distant towers is consolidated at matching metric elevations.
    o = r[:3, 3]
    right = r[:3, 0]
    inside = r[:3, 1]
    w, d, h = {"25к4": (26.27, 25.22, 75.42), "25к5": (27.087, 26.79, 83.6)}.get(
        col[:4], (26.11, 26.2, 75.71)
    )
    if col.startswith("25к5"):
        w = math.hypot(18.52, 19.77)
    if col.startswith("Дальний"):
        w, d, h = [(26.12, 26.2, 75.71), (27.08, 25.7, 76.2), (25.2, 28.12, 91.8), (26.71, 26.2, 77)][
            int(col[-1]) - 1
        ]
    corners = [o, o + w * right, o + w * right + d * inside, o + d * inside]
    for j in range(4):
        tex = ["north", "across1", "across0", "north"][j]
        if col.startswith("25к5"):
            tex = ["across0", "across1", "north", "across1"][j]
        if col.startswith("Дальний") and j == 0 and col[-1] in "12":
            tex = "across1"
        a = corners[j]
        b = corners[(j + 1) % 4]
        dz = np.array([0, 0, h])
        panel(
            ("outer", col),
            tex,
            [a, b, b + dz, a + dz],
            (0.022, 0.023, 0.978, 0.978) if tex == "north" else (0.018, 0.013, 0.982, 0.984),
        )


# Branch centerlines and radii are recovered from each original tubular component.
@lru_cache(None)
def branches(i, kind):
    v, e, m, *_ = mesh(i)
    start, end, t = islands(i)
    chunks = []
    for a, b, j in zip(start, end, t):
        l = b - a
        if kind == 2:
            if l != 12:
                continue
            n = 6
        else:
            n = {162: 9, 36: 6, 24: 4, 16: 4, 12: 3, 6: 3, 8: 4, 10: 5}.get(l)
        if n is None:
            continue
        ring = v[a:b].reshape(-1, n, 3)
        cx = ring.mean(1)
        rr = np.linalg.norm(ring[:, 0] - cx, axis=1)
        if kind == 2 and rr[0] < 0.010:
            continue
        if max(rr) > 0.075:
            continue
        if l == 10 and kind != 2:
            continue
        if l in [12, 16] and rr[0] < 0.004 and kind != 2:
            cx = cx[[0, -1]]
            rr = rr[[0, -1]]
        for k in range(1, len(cx)):
            if np.linalg.norm(cx[k] - cx[k - 1]) < 0.007:
                continue
            chunks.append([*cx[k - 1], *cx[k], rr[k - 1], rr[k], m[j], kind])
    return np.asarray(chunks, dtype="f").reshape(-1, 10)


veg = defaultdict(list)
balls = []
led = []
glints = []
collision = []


def sprig(i, kind, T):
    cfg = branches(i, kind).copy()
    if not len(cfg):
        return
    cfg[:, :3] = transf(cfg[:, :3], T)
    cfg[:, 3:6] = transf(cfg[:, 3:6], T)
    cfg[:, 6:8] *= np.linalg.norm(T[:3, 0])
    cfg[:, 6:8] = np.maximum(cfg[:, 6:8], 0.0008)
    # Fine tree twigs split out for distance culling.
    tile = (int(T[0, 3] // 9), int(T[1, 3] // 9))
    if kind == 2:
        veg[(2, 0, 0)].append(cfg)
    else:
        big = cfg[:, 6] > 0.0055
        if big.any():
            veg[(kind + 3, *tile)].append(cfg[big])
        if (~big).any():
            veg[(kind, *tile)].append(cfg[~big])


def ornament(i, T):
    v, e, m, *_ = mesh(i)
    a, b, ids = islands(i)
    for s, t, k in zip(a, b, ids):
        if t - s < 49:
            continue
        pts = v[s:t]
        l, h = pts.min(0), pts.max(0)
        balls.append(
            [*transf((l + h) * 0.5, T), float((h[2] - l[2]) * 0.5), int(m[k]), int(t - s > 300)]
        )


def lights(i, T):
    v, e, m, *_ = mesh(i)
    a, b, ids = islands(i)
    p = v.reshape(-1, 23, 3)
    xyz = transf((p[:, 0] + p[:, -1]) * 0.5, T)
    r = (p[:, -1, 2] - p[:, 0, 2]) * 0.5
    for pt, s, k in zip(xyz, r, ids):
        led.append([*pt, s, int(m[k])])


def obstacle(kind, x, y, r):
    if -46 < x < 46 and -50 < y < 74:
        collision.append([kind, round(float(x), 2), round(float(y), 2), round(float(r), 3)])


def hull(p):
    h = cv.convexHull(np.ascontiguousarray(p[:, :2], dtype="f"))
    if len(h) > 8:
        h = cv.approxPolyDP(h, 0.036, True)
    if len(h) >= 3:
        collision.append(["poly", *np.round(h[:, 0].astype(float), 3).ravel().tolist()])


# Buildings and street furniture are blocked as convex sections, retaining access around corners.
for p in [
    [
        (-8.68, -0.045),
        (-8.68, 51.15),
        (-25.15, 51.15),
        (-25.18, 46.72),
        (-38.18, 46.72),
        (-50.91, 24.82),
        (-26.07, -0.045),
    ],
    [
        (8.68, -0.045),
        (32.77, -0.045),
        (53.74, 42.56),
        (38.46, 47.56),
        (25.5, 47.56),
        (25.5, 51.26),
        (8.68, 51.26),
    ],
]:
    collision.append(["poly", *np.asarray(p).ravel().tolist()])
obstacle("fir", 0.656, -0.767, 1.49)
car_ids = {}
dirs = []


def geo(n, c, i, R):
    v, e, m, uv, fn, vn, sm = mesh(i)
    # Large-range stand-ins inherit textures from the corresponding elevations.
    if c.startswith(("25к", "Дальний план")):
        if n.startswith("Кровля"):
            highrise(c, R)
        return
    if c.startswith("2Ак3") and n.startswith("Кладка"):
        return
    if c.startswith("Переулок") and n.startswith("Кладка"):
        return
    if c.startswith("Хвоя") and not n.startswith("Внутренняя"):
        return sprig(i, 2, R)
    if c.startswith("Шары"):
        return ornament(i, R)
    if n.startswith("Тёплые лампочки"):
        return lights(i, R)
    if n.startswith("Тёмный провод"):
        return
    if c.startswith("08 • Посадки / деревья"):
        obstacle("stem", *R[:2, 3], 0.099)
        return sprig(i, 0, R)
    if c.startswith("08 • Посадки / кусты"):
        return sprig(i, 1, R)
    verts = transf(v, R)
    ctr = (verts.min(0) + verts.max(0)) * 0.5
    x, y, z = ctr
    if c.startswith("06"):
        obstacle("post", *R[:2, 3], 0.135 if "консоли" in c else 0.093)
    if (
        c.startswith(("07", "08 • Посадки / камни", "09 •", "10 • Окружение / указатели"))
        and -46 < x < 46
        and -50 < y < 74
    ):
        if "Урна" in n:
            obstacle("bin", x, y, 0.24)
        elif "указатели" in c and "Пешеход" in n:
            obstacle("post", x, y, 0.1)
        else:
            hull(verts)
    if c.startswith("09"):
        # World positions are instanced from the original car models.
        paint = next((k for k in data["mesh"][i][1] if k.startswith("paint")), "paint1")
        id = n.split(".")[0]
        if id not in car_ids:
            car_ids[id] = (i, [], paint)
        car_ids[id][1].append([*R[:3, :].ravel().tolist(), mats[paint]])
        if len(car_ids[id][1]) > 1:
            return
        verts = v
        ctr = (verts.min(0) + verts.max(0)) * 0.5
        R = np.eye(4, dtype="f")
    group = ("city", int(x // 18), int(y // 18))
    if c.startswith("09"):
        group = ("cars", id)
    if c.startswith("07") or c.startswith("06") or c.startswith("08"):
        group = ("furniture", int(x // 10), int(y // 10))
    if c.startswith("05") or n.startswith("Внутрен"):
        group = ("fir", 0)
    if c.startswith(("2Ак1 • аптека", "2Ак2 • пекарня", "Вывески", "02 •")):
        group = ("shops", int(x // 8), int(y // 8))
    if c.startswith("2Ак3"):
        group = ("block", int(x // 18))
    if "башн" in c.lower() or c.startswith(("2Ак1 • восточная", "2Ак2 • западная")):
        group = ("towers", c, n[6:7])
    isfac = group[0] == "towers" and n.startswith("Фасад")
    p = verts[e]
    area2 = np.sum(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) ** 2, axis=1)
    ok = area2 > 1.0e-18
    if isfac:
        ok &= area2 > (0.018 if "экраны" in n else 0.0025) ** 2
        if "экраны" in n:
            ok &= p[:, :, 2].min(1) < 37
    if group[0] == "block" or c.startswith("Переулок"):
        ok &= area2 > 0.012**2
    if c.startswith("10 • Окружение / производ"):
        ok &= area2 > 0.036**2
    if c.startswith("09"):
        ok &= area2 > 0.0014**2
    if group[0] == "shops" and "витрина" in n.lower():
        ok &= area2 > 1.0e-8
    if not ok.any():
        return
    p = p[ok]
    uv = uv[ok].copy()
    m = m[ok].copy()
    mat = np.linalg.inv(R[:3, :3]).astype("f")
    norm0 = norm(fn[ok] @ mat)
    smooth = sm[ok, 0]
    normals = np.repeat(norm0[:, None, :], 3, axis=1)
    if smooth.any():
        normals[smooth] = norm(vn[e[ok][smooth]] @ mat)
    for mid in np.unique(m):
        if mid in photo_ids:
            uv[m == mid] = mapped(photo_ids[mid], uv[m == mid])
    if isfac:
        k = ("east" if c.startswith("2Ак1") else "west") + str(int(n[6]) - 1)
        side = (norm0 @ np.float32(project[k]["out"])) > 0.92
        uv[side] = proj(k, p[side])
        m[side] = tower
    if group[0] == "block":
        side = (
            (norm0[:, 1] < -0.93)
            & (abs(p[:, :, 1].mean(1) - 94.12) < 0.82)
            & (p[:, :, 0].min(1) > -25)
            & (p[:, :, 0].max(1) < 77)
        )
        uv[side] = proj("block", p[side])
        m[side] = tower
    if n.startswith(("Пилоны", "Стилобат")):
        for k, ax, offset in [("east", 0, -8.7), ("west", 0, 8.7), ("entry", 1, 0), ("end", 1, 51.1)]:
            side = ((norm0 @ np.float32(project[k]["out"])) > 0.975) & (
                np.abs(p[:, :, ax].mean(1) - offset) < 0.7
            )
            if n.startswith("Пилоны"):
                side &= np.isin(
                    m, [mats[key] for key in ["wall", "cap", "ceramic", "stone", "aluminium"]]
                )
            if side.any():
                uv[side] = proj(k, p[side])
                m[side] = pier
    if group[0] == "cars":
        m[m == mats[paint]] = mats["paint0"]
    if group[0] == "shops" and len(p) > 1600:
        small = (area2[ok] < 0.003**2) & (~np.isin(m, [mats["pearlLight"], mats["bakeryLight"]]))
        if small.any():
            triangles(("close", *group[1:]), p[small], normals[small], m[small], uv[small])
        p = p[~small]
        normals = normals[~small]
        m = m[~small]
        uv = uv[~small]
    triangles(group, p, normals, m, uv)


def assemble():
    for n, c, i, r in data["objects"]:
        geo(n, c, i, np.float32(r))
    report(stats)
    report(
        f"ornaments: {len(balls)}, led: {len(led)}, stems: {sum(sum(len(a) for a in g) for g in veg.values())}, obstacles: {len(collision)}"
    )
    for name, x, y, z, r, g, b, power, k in data["lights"]:
        if name.startswith(
            (
                "Свет бульвара",
                "Диск • вниз",
                "Свет архитектуры",
                "Складской свет",
                "Крест",
                "Бра • вверх",
                "Фары",
                "Входная группа",
                "Под карнизом",
            )
        ):
            size = (
                0.27
                if name.startswith(("Свет бульвара", "Диск"))
                else 0.147
                if name.startswith(("Свет архитектуры", "Крест", "Складской свет"))
                else 0.064
            )
            glints.append([x, y, z, r, g, b, size, float(power)])
    report("billboards " + str(len(glints)))
    chunks = []
    segments = []
    arrays = {}
    total = 0
    # Index and cache the batches after compressing per-vertex attributes.
    allv = []
    alli = []
    ns = 0
    nv = 0
    for key, parts in groups.items():
        a = np.concatenate(parts)
        q = np.ascontiguousarray(a).view("V20")
        u, first, indices = np.unique(q, return_index=True, return_inverse=True)
        vert = a[first]
        indices = indices.ravel().astype("<u4") + nv
        lower = vert["pos"].min(0) / 4096
        upper = vert["pos"].max(0) / 4096
        mn = 0
        mx = 2000
        if key[0] == "close":
            mx = 26
        if key[0] == "fir":
            mx = 145
        if key[0] == "cars":
            mx = 175
        if key[0] == "furniture":
            mx = 140
        chunks.append(
            dict(
                tag=key[0],
                id=key[1],
                first=ns,
                count=len(indices),
                a=lower.round(4).tolist(),
                b=upper.round(4).tolist(),
                near=mn,
                far=mx,
            )
        )
        nv += len(vert)
        ns += len(indices)
        allv.append(vert)
        alli.append(indices)
    arrays["vertices"] = np.concatenate(allv).view("u1").reshape(-1, 20)
    arrays["indices"] = np.concatenate(alli).view("u1").reshape(-1, 4)
    # Per-segment geometry for twig motion, represented in world metres.
    ng = 0
    arr = []
    for (mode, bx, by), items in veg.items():
        a = np.concatenate(items)
        if mode != 2:
            # Tiny outer twigs are merged into broader clusters in distant plantings.
            if abs(bx) > 3 or by < -5 or by > 7:
                a = a[::2] if mode < 3 else a
        a[:, :6] = np.rint(a[:, :6] * 2000) * 0.0005
        lower = np.minimum(a[:, :3].min(0), a[:, 3:6].min(0))
        upper = np.maximum(a[:, :3].max(0), a[:, 3:6].max(0))
        segments.append(
            dict(
                mode=mode,
                first=ng,
                count=len(a),
                a=lower.round(2).astype(float).tolist(),
                b=upper.round(2).astype(float).tolist(),
                far=[32, 19, 96, 102, 40][mode],
            )
        )
        ng += len(a)
        arr.append(a)
    arrays["stems"] = np.vstack(arr).astype("f").view("u1").reshape(-1, 40)
    for name, a in [("balls", balls), ("led", led), ("glints", glints), ("materials", table)]:
        arrays[name] = np.asarray(a, "f").view("u1").reshape(len(a), -1)
    field = np.load(W / "field.npy")
    arrays["field"] = field.reshape(-1, 4)
    binary = bytearray()
    info = {}
    for name, array in arrays.items():
        # Byte shuffling before deflation improves compression for repeated positions.
        shuffle = name not in ["indices", "materials"]
        b = (array.T if shuffle else array).tobytes()
        report(f"{name} {array.shape} -> {len(b) / 1048576:.2f} MB")
        info[name] = [len(binary), *array.shape, shuffle]
        binary += b
    meta = dict(
        chunks=chunks,
        segments=segments,
        cars={k: v[1] for k, v in car_ids.items()},
        obstacles=collision,
        streams=info,
        keys=mats,
        field=[field.shape[1], field.shape[0]],
    )
    encoded = json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode()
    encoded += b" " * ((-len(encoded)) % 4)
    import struct

    payload = struct.pack("<I", len(encoded)) + encoded + binary
    target = L / "streets.bin.gz"
    target.write_bytes(gzip.compress(payload, compresslevel=6, mtime=0))
    report(
        f"Final archive {target.stat().st_size / 1048576:.2f} MB, {len(groups)} draw groups, {len(segments)} branch groups"
    )
    (W / "meta.json").write_text(json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    assemble()
