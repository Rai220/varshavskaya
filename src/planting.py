"""Leafless boulevard trees, planted beds and the snow-capped rocks."""

from core import *

R = random.Random(85723)
U = R.uniform
pick = R.choice


def xyz(a, r, z):
    return V((cos(a) * r, sin(a) * r, z))


def taper(g, p, d, radius, kind, depth, ice, spread=1):
    # Saplings follow the overall tangent, then turn upwards. Opposing lateral buds.
    zaxis = V((0, 0, 1))
    L = d.length
    npt = 3 if depth < 1 else 5
    pts = [p]
    unit = d.normalized()
    for j in range(npt):
        unit = (unit + xyz(U(0, tau), U(0.016, 0.144), 0.051 if depth else 0.085)).normalized()
        pts.append(pts[-1] + unit * L / npt)
    rr = [radius * (1.0 - 0.86 * i / npt) for i in range(npt + 1)]
    g.tube(pts, rr, kind, 6 if depth > 1 else (4 if depth else 3))
    if ice and L > 0.233 and abs(d.z) / L < 0.91 and R.random() < 0.73:
        dx = V((0, 0, 1)) - unit * unit.z
        dx.normalize()
        s = [v + dx * k * 0.934 for k, v in zip(rr, pts)]
        g.tube(s, [r * 0.77 for r in rr], "rime", 4)
    if depth == 0:
        if R.random() < 0.19:
            g.orb(*pts[-1], 0.0053, "twig", 4, 3)
        return
    start = atan2(d.y, d.x)
    for j in range(1, npt + 1):
        if j == 1 and R.random() < 0.45:
            continue
        a = start + (-1 if j % 2 else 1) * U(0.6, 1.7)
        fromhere = (pts[j - 1] + pts[j]) * 0.5
        q = (d.normalized() * 0.51 + xyz(a, U(0.25, 0.72) * spread, U(0.02, 0.57))).normalized()
        length = L * U(0.28, 0.56) * (1 - 0.34 * j / npt)
        taper(
            g,
            fromhere,
            q * length,
            radius * U(0.29, 0.47) * (1 - 0.2 * j / npt),
            "twig" if depth == 1 else kind,
            depth - 1,
            ice,
            spread,
        )


def species(i, col):
    winter = i in [0, 1, 3, 6]
    g = G()
    h = U(4.17, 5.6)
    trunk = "ash" if winter else "bark"
    orientation = U(0, tau)
    dx = U(-0.103, 0.103)
    dy = U(-0.083, 0.083)
    pts = [V((0, 0, -0.16))]
    for f in [
        0.08,
        0.21,
        0.32,
        0.42,
        0.45,
        0.50,
        0.56,
        0.62,
        0.66,
        0.7,
        0.735,
        0.79,
        0.835,
        0.87,
        0.92,
        0.945,
        1.0,
    ]:
        bias = max(0, f - 0.4) ** 1.3
        pts.append(V((dx * f + U(-0.086, 0.086) * bias, dy * f + U(-0.104, 0.104) * bias, h * f)))
    radii = [max(0.003, 0.0365 * (1 - j / len(pts)) ** 0.8) for j in range(len(pts))]
    g.tube(pts, radii, trunk, 9, True)
    if winter:
        g.tube(
            [p + V((r * 0.76, -r * 0.25, 0)) for p, r in zip(pts, radii)],
            [r * 0.57 for r in radii],
            "rime",
            6,
        )
    for j, p in enumerate(pts[4:-1]):
        a = orientation + 2.399 * j + U(-0.43, 0.43)
        b = U(0.4, 0.98) * (1 - 0.057 * j)
        d = xyz(a, b, U(0.66, 1.75) * (1 - 0.045 * j))
        taper(g, p, d, (0.0116 + 0.006 * R.random()) * (1 - j * 0.049), trunk, 2, winter)
        if j < 7:
            taper(g, p, xyz(a + pi, b * 0.64, U(0.61, 1.19)), 0.009, trunk, 1, winter)
    # bark markings and fork calluses
    for j in range(13):
        f = U(0.22, 2.01)
        a = orientation + j * 1.672
        g.orb(
            dx * f / h + 0.027 * cos(a),
            dy * f / h + 0.027 * sin(a),
            f,
            (0.0075, 0.0075, U(0.009, 0.027)),
            "cocoa",
            6,
            4,
        )
    return g.mesh("Саженец • тип %d" % (i + 1), col)


def shrub(i, col):
    g = G()
    for j in range(29):
        a = U(0, tau)
        r = U(0.05, 0.31)
        h = U(0.36, 0.698)
        p = xyz(a, r * 0.42, 0.044)
        d = xyz(a, r, h)
        taper(g, p, d, U(0.0035, 0.007), "twig" if j % 4 else "ash", 1, False)
        q = p + d * 0.59
        for k in range(3):
            u = xyz(a + U(-2.0, 2.0), U(0.042, 0.159), U(0.12, 0.36))
            g.rod(q, q + u, 0.0028, "bark", 3, 0.00084, False)
            if R.random() < 0.5:
                v = q + u * 0.73
                g.rod(v, v + xyz(a + 1.52, 0.06, 0.09), 0.00159, "bark", 3, 0.00057, False)
            if R.random() < 0.24:
                g.orb(*(q + u), (0.006, 0.006, 0.01), "dry", 4, 3)
    return g.mesh("Кизильник • %02d" % i, col)


def stone(i, col):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    bm.verts.ensure_lookup_table()
    planes = [(xyz(U(0, tau), 1, U(-0.52, 0.85)).normalized(), U(0.705, 0.92)) for _ in range(9)]
    for v in bm.verts:
        for d, c in planes:
            z = v.co.dot(d) - c
            if z > 0:
                v.co -= z * d
        v.co += V((U(-0.056, 0.056), U(-0.052, 0.052), U(-0.063, 0.063)))
        v.co.z *= 0.81
        v.co.x += 0.22 * v.co.z
    bm.normal_update()
    bm.verts.index_update()
    g = G()
    vs = [v.co.copy() for v in bm.verts]
    for p in vs:
        g.v.append(tuple(p))
    for f in bm.faces:
        g.f(tuple(v.index for v in f.verts), "shale", False)
    # The loose upper layer loses snow on the steeper faces.
    off = len(vs)
    for v in bm.verts:
        a = U(0.037, 0.087)
        g.v.append(tuple(v.co + v.normal * (a * 0.64) + V((0, 0, a))))
    edge_count = {}
    for f in bm.faces:
        z = f.calc_center_median().z
        if f.normal.z + z * 0.5 + U(-0.31, 0.31) > 0.69 and z > 0:
            ii = tuple(v.index for v in f.verts)
            g.f(tuple(off + j for j in ii), "drift", True)
            for j, v in enumerate(ii):
                w = ii[(j + 1) % 3]
                if (w, v) in edge_count:
                    del edge_count[(w, v)]
                else:
                    edge_count[v, w] = 1
    for v, w in edge_count:
        g.f((v, w, w + off, v + off), "rime", False)
    # Remove unused snow vertices.
    seen = {i for face in g.p for i in face}
    remap = {a: i for i, a in enumerate(sorted(seen))}
    g.v = [g.v[a] for a in sorted(seen)]
    g.p = [tuple(remap[i] for i in f) for f in g.p]
    bm.free()
    return g.mesh("Гранит • снег %02d" % i, col, 0.011)


def distribute(objs, poses, col, title):
    for j, (x, y, z, sx, sy, sz, rot) in enumerate(poses):
        ob = objs[j] if j < len(objs) else addobj(title, pick(objs).data, col)
        ob.location = (x, y, z)
        ob.rotation_euler[2] = rot
        ob.scale = (sx, sy, sz)


def plant():
    mat("dry", "895949", 0.64)
    c = group("08 • Посадки / деревья")
    lib = [species(i, c) for i in range(8)]
    pts = [
        (2.61, -29.94),
        (8.65, -30.41),
        (8.65, -21.32),
        (8.54, -16.91),
        (2.41, -18.26),
        (2.42, -14.01),
        (7.73, -11.62),
        (-4.14, -14.44),
        (-10.7, -13.1),
        (-6.85, -25.4),
        (12.7, -34),
        (19.8, -15.1),
        (18, -25),
        (-2.53, -21.6),
        (15.32, -12.25),
        (14.5, -19.95),
        (-20.91, -10.69),
        (-32, -4),
        (-17, -28.13),
        (-3.53, 55.29),
        (6.55, 52.64),
        (3.35, 61.31),
        (-3.31, 70.22),
        (9.17, 71.12),
    ]
    for i in range(-4, 7):
        pts += [
            (i * 6.25 + U(-0.66, 0.64), -39.7 + U(-1.45, 1.44)),
            (i * 8 + U(-1, 1), 65.3 + U(-1.5, 1.5)),
        ]
    for i in range(8):
        pts.extend(
            [
                (20 + i * 3, -33 + i * 6),
                (-14 - i * 5, -32 + i * 5),
                (-34 - i * 4, -5 + i * 4),
                (6 - i * 7, -54.7 + i * 6.77),
            ]
        )

    def treepose(x, y):
        s = U(0.74, 1.14)
        return x, y, 0, s, s, U(0.78, 1.08), U(0, tau)

    place = [treepose(*p) for p in pts]
    place[0] = (2.61, -29.94, 0.0, 0.8, 0.8, 0.98, -1.4)
    place[1] = (8.65, -30.41, 0, 0.87, 0.87, 1.03, 0.2)
    distribute(lib, place, c, "Дерево")
    # Low continuous beds between the paths, plus the young ornamental trees.
    col = group("08 • Посадки / кусты")
    bushes = [shrub(i, col) for i in range(5)]
    p = []
    for x, y, length, num in [
        (3.13, 6.36, 8.45, 23),
        (-3.18, 6.4, 6.68, 17),
        (-7.33, 6.32, 5.18, 14),
        (-3.02, 26.8, 7.86, 19),
        (3.23, 28.6, 5.6, 14),
        (-3.56, 40, 3.02, 7),
        (3.22, 39.97, 3.98, 9),
        (9.63, -27.23, 8.2, 12),
        (-26.2, -31.9, 6, 18),
        (17.7, -17.83, 8.9, 15),
        (35, -11, 12, 20),
    ]:
        for i in range(num):
            px = x + U(-0.16, 0.16)
            py = y + length * i / num
            p.append((px, py, 0, U(0.71, 1.13), U(0.8, 1.09), U(0.66, 0.99), U(0, tau)))
    for x, y in [
        (5.66, 47.52),
        (-5.16, 48.11),
        (4.77, 47.32),
        (-3.55, 31.01),
        (4.11, 10.36),
        (9.71, -22.93),
        (-2.75, -12.1),
    ]:
        p.append((x, y, 0, 1.14, 1.2, U(1.75, 2.44), U(0, tau)))
    distribute(bushes, p, col, "Кизильник")
    col = group("08 • Посадки / камни")
    lib = [stone(i, col) for i in range(6)]
    pp = []
    for j, (x, y, r) in enumerate(
        [
            (13.6, -17.94, 1.19),
            (12.32, -18.44, 0.388),
            (15.56, -15.86, 0.71),
            (19.44, -13.19, 0.85),
            (-7.3, -21.85, 0.933),
            (-16.21, -27.1, 0.669),
            (23.4, -23.16, 0.88),
            (-15.4, -14.72, 0.37),
            (-4.1, 62.4, 0.684),
            (14.3, 66.4, 0.81),
        ]
    ):
        pp.append((x, y, 0.37 * r, r * 1.28, r * 0.93, r * 1.14, U(0, tau)))
        for k in range(4):
            q = U(0.14, 0.43)
            pp.append(
                (x + U(-1.35, 1.35), y + U(-1.3, 1.3), q * 0.37, q * 1.23, q, q * U(0.48, 1), U(0, tau))
            )
    distribute(lib, pp, col, "Камень")
    status("Trees and planted beds")
