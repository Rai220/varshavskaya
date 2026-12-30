"""Retail podiums, glass, interior projections, piers, signs and downlights."""

from core import *

Z = 4.195
H = 5.728
NAMES = {
    "wine": "Витрина • магазин",
    "city": "Аптеки • Горздрав",
    "cross": "Горздрав • витрина",
    "ozon": "Ozon • пункт выдачи",
    "amber": "Студия • янтарь",
    "clinic": "Медицинская лаборатория",
    "stol": "Столички",
    "sushi": "UP SUSHI",
    "pink": "Доставка",
    "counter": "Лаборатория хлеба • прилавок",
    "bread": "Лаборатория хлеба • зал",
    "cafe": "Кафе-пекарня • вход",
    "entry": "Вход в дом",
    "cofix": "Cofix bakery",
    "red": "Красное и Белое",
    "surf": "Surf Coffee",
    "garland": "Зимняя витрина",
    "meat": "Мясо",
}
TINT = {
    "wine": "ffce99",
    "city": "7dffd9",
    "cross": "74fbd5",
    "ozon": "ff7e98",
    "amber": "ffcb7d",
    "clinic": "d3e3ff",
    "stol": "78ffd3",
    "sushi": "ffacd8",
    "pink": "ff9ad9",
    "counter": "ffdda8",
    "bread": "ffdda5",
    "cafe": "ffe6cd",
    "entry": "ffe4c0",
    "cofix": "ffcca7",
    "red": "ffd5c4",
    "surf": "ffd995",
    "garland": "feefdd",
    "meat": "c8ecff",
}
MULL = {
    "wine": (0.21, 0.483, 0.716),
    "city": (0.255, 0.502, 0.756),
    "cross": (0.219, 0.476, 0.709),
    "ozon": (0.154, 0.249, 0.496, 0.74),
    "amber": (0.23, 0.44, 0.67, 0.868),
    "clinic": (0.214, 0.323, 0.57, 0.799),
    "stol": (0.073, 0.337, 0.557, 0.77),
    "sushi": (0.177, 0.348, 0.544, 0.752),
    "pink": (0.457,),
    "bread": (0.249, 0.497, 0.746),
    "counter": (0.202, 0.397, 0.596, 0.796),
    "cofix": (0.218, 0.449, 0.678, 0.861),
    "red": (0.186, 0.376, 0.555, 0.782),
    "surf": (0.18, 0.37, 0.54, 0.75),
    "entry": (0.58,),
    "cafe": (0.205, 0.47, 0.728),
    "garland": (0.25, 0.5, 0.726),
    "meat": (0.326, 0.582, 0.812),
}


def offset(p, d):
    vs = []
    for i, xy in enumerate(p):
        a = V(xy) - V(p[i - 1])
        a.normalize()
        b = V(p[(i + 1) % len(p)]) - V(xy)
        b.normalize()
        n1 = V((a.y, -a.x))
        n2 = V((b.y, -b.x))
        v = V(xy) + d * (n1 + n2) / max(0.1, 1 + n1.dot(n2))
        vs.append((v.x, v.y))
    return vs


def prism(g, poly, z0, z1, m, shift=0):
    p = offset(poly, shift)
    g.poly([(x, y, z0) for x, y in reversed(p)], m)
    g.poly([(x, y, z1) for x, y in p], m)
    for i, (x, y) in enumerate(p):
        nx, ny = p[(i + 1) % len(p)]
        g.poly([(x, y, z0), (nx, ny, z0), (nx, ny, z1), (x, y, z1)], m)


def base(col, p):
    g = G()
    prism(g, p, -0.57, Z - 0.01, "dark", -0.33)
    prism(g, p, Z - 0.016, Z + 0.022, "wall", 0.433)
    prism(g, p, Z + 0.022, 4.68, "wall", 0.45)
    prism(g, p, 4.68, 4.935, "recess", 0.347)
    prism(g, p, 4.935, 5.205, "gold", 0.40)
    prism(g, p, 5.205, H - 0.038, "ribbon", 0.455)
    prism(g, p, H - 0.038, H + 0.017, "grey", 0.466)
    prism(g, p, H + 0.017, H + 0.093, "drift", 0.484)
    g.mesh("Стилобат • облицовка и многослойный карниз", col, 0.009)
    pts = offset(p, -0.36)
    for i, (a, b) in enumerate(zip(pts, pts[1:] + pts[:1])):
        dx = b[0] - a[0]
        dy = b[1] - a[1]
        w = hypot(dx, dy)
        rail = G((*a, 0), atan2(dy, dx))
        for j in range(3):
            rail.box(w * 0.5, 0, H + j * 0.205 + 0.104, w + 0.02, 0.037, 0.038, "steel")
        for j in range(int(w / 1.28) + 1):
            rail.box(j * w / int(w / 1.28), 0, H + 0.263, 0.044, 0.039, 0.56, "steel")
        # Vertical joints at prefab panel boundaries
        for j in range(1, int(w / 1.2)):
            x = j * w / int(w / 1.2)
            rail.box(x, -0.815, H - 0.283, 0.012, 0.007, 0.484, "stone")
            rail.box(x, -0.812, Z + 0.24, 0.013, 0.01, 0.443, "stone")
        rail.mesh("Карниз • ограждение %02d" % (i + 1), col)


def spotpair(g, x, col, amount=1):
    y = -0.141
    g.box(x, -0.068, 2.646, 0.194, 0.127, 0.16, "steel")
    g.cyl(x, y, 2.532, 2.769, 0.097, "carbon", 18)
    for q in [1, -1]:
        z = 2.654 + q * 0.126
        g.cyl(x, y, z - 0.009, z + 0.009, 0.081, "diode", 16)
        loc = g.world(x, -0.204, 2.65 + q * 0.145)
        light(
            col,
            "Бра • вверх" if q > 0 else "Бра • вниз",
            "SPOT",
            loc,
            amount * (49 if q > 0 else 73),
            "ffcd89",
            0.046,
            g.world(0, 0.166, q) - g.world(0, 0, 0),
            57 if q > 0 else 54,
            0.68,
        )


def pier(G0, l, r, col, lamps=True, simple=False, banner=False):
    w = r - l
    cx = (r + l) * 0.5
    if w <= 0.02:
        return
    g = G0
    g.box(cx, 0.182, 2.05, w - 0.003, 0.368, 4.3, "stone")
    rows = [-0.12, 0.437, 1.073, 1.702, 2.334, 2.92, 3.555, Z]
    count = max(1, round(w / 1.45))
    for j in range(count):
        for i, (b, t) in enumerate(zip(rows, rows[1:])):
            m = "ceramic" if i == 4 else rng.choice(["wall", "wall", "cap"])
            g.box(
                l + w * (j + 0.5) / count,
                -0.011,
                (b + t) * 0.5,
                w / count - 0.006,
                0.035,
                t - b - 0.008,
                m,
            )
    g.box(cx, -0.033, 0.069, w, 0.018, 0.115, "aluminium")
    if banner:
        g.box(cx, -0.046, 1.766, min(1, w * 0.72), 0.037, 0.96, "brass")
        g.box(cx, -0.069, 1.77, min(0.84, w * 0.65), 0.016, 0.81, "gold")
        for i in range(7):
            g.box(cx, -0.081, 2.033 - i * 0.081, rng.uniform(0.26, 0.6), 0.009, 0.011, "corten")
    if lamps and w > 0.61:
        spotpair(g, cx, col, 0.8 if simple else 1.0)


def handle(g, cx):
    for h in [0.754, 1.383]:
        g.rod((cx, -0.038, h), (cx, -0.17, h), 0.016, "silver")
    g.cyl(cx, -0.168, 0.724, 1.415, 0.019, "silver", 10)


def winter_trim(g, l, r, top, typ):
    if typ == "ozon":
        mat("poppy", "b71426", 0.27, 0.14)
        mat("crimson", "e33140", 0.23, 0.12)
        for x in [l + 0.047, r - 0.037]:
            for i in range(18):
                z = i * 0.145 + 0.17
                g.orb(
                    x + rng.uniform(-0.052, 0.052),
                    -0.025 + rng.uniform(-0.046, 0.035),
                    z,
                    rng.uniform(0.07, 0.127),
                    rng.choice(["poppy", "crimson"]),
                    10,
                    6,
                )
        for i in range(20):
            g.orb(l + i * (r - l) / 19, 0, top + 0.045, rng.uniform(0.065, 0.125), "crimson", 10, 6)
    if typ in ("sushi", "surf", "garland"):
        mat("wreath", "162e20", 0.88, texnoise=(30, 0.74))
        mat("wreath2", "29432a", 0.73)
        mat("rose", "a41828", 0.27, 0.61)
        for h in [0, 1, 2]:
            n = round((top if h < 2 else r - l) * 36)
            for ii in range(n):
                a = ii / n
                X = (l, r, l + a * (r - l))[h]
                z = a * top if h < 2 else top
                d = rng.uniform(-0.055, 0.03)
                for j in range(6):
                    dx, dy, dz = (
                        rng.uniform(-0.112, 0.112),
                        rng.uniform(-0.142, 0.048),
                        rng.uniform(-0.116, 0.116),
                    )
                    g.rod(
                        (X, d, z),
                        (X + dx, d + dy, z + dz),
                        0.043,
                        rng.choice(["wreath2", "wreath", "wreath"]),
                        4,
                        0.003,
                        False,
                        False,
                    )
                if ii % 4 == 1:
                    g.orb(
                        X + dx * 0.7,
                        -0.126,
                        z + dz * 0.53,
                        rng.uniform(0.022, 0.046),
                        "brass" if typ == "surf" else "rose",
                        8,
                        5,
                    )
                if ii % 3 == 0:
                    g.orb(X + dx * 0.9, -0.138, z, 0.012, "lemon", 6, 3)


def bay(origin, rot, col, l, r, typ, door=(), close=True, trim=True):
    w = r - l
    cx = (l + r) * 0.5
    g = G(origin, rot)
    # Storefronts are independent modules. The photographs are sampled only
    # on the interior side of the glazing, leaving all the outer metal in 3D.
    g.bound(l, r, 0.273, 0.37, -0.09, Z, "black")
    g.box(cx, 0.179, 3.818, w, 0.26, 0.746, "ink")
    for i in range(12):
        g.box(cx, 0.043, 3.592 + 0.046 * i, w - 0.09, 0.059, 0.022, "carbon", tilt=0.21)
    for f in range(1, 4):
        g.box(l + w * f / 4, 0.011, 3.87, 0.024, 0.09, 0.61, "carbon")
    g.box(cx, 0.089, 3.264, w - 0.04, 0.167, 0.613, "black")
    g.sheet(l + 0.036, r - 0.036, -0.004, 2.986, 3.561, "sign_" + typ)
    g.box(cx, -0.004, 2.982, w, 0.075, 0.067, "carbon")
    # The video optically contains the opposite shop reflected in the glazing.
    # A second, weak glossy lobe in the surface captures changes of viewpoint.
    g.sheet(l + 0.015, r - 0.015, 0.146, 0.425, 2.943, "face_" + typ)
    g.box(cx, 0.155, 0.184, w, 0.212, 0.492, "sill")
    g.box(cx, 0.081, 0.404, w, 0.29, 0.065, "aluminium")
    g.box(cx, 0.084, 0.449, w, 0.241, 0.03, "drift")
    for x in [l, r]:
        g.box(x, 0.113, 2.082, 0.081, 0.385, 4.23, "carbon")
    cross = {
        "city": 2.376,
        "bread": 2.602,
        "counter": 2.602,
        "cross": 2.375,
        "stol": 2.13,
        "cofix": 2.268,
        "surf": 2.399,
        "ozon": 2.397,
        "sushi": 2.106,
        "pink": 2.106,
    }.get(typ, 2.355)
    g.box(cx, 0.101, cross, w, 0.118, 0.056, "carbon")
    g.box(cx, 0.092, 2.935, w, 0.144, 0.07, "carbon")
    for f in MULL[typ]:
        g.box(l + w * f, 0.088, 1.692, 0.055, 0.128, 2.538, "carbon")
    if typ in ("bread", "counter", "cofix"):
        g.box(cx, 0.044, 0.381, w, 0.032, 0.064, "black")
        g.box(cx, 0.088, 2.982, w, 0.035, 0.024, "aluminium")
    if door:
        ll = l + door[0] * w
        rr = l + door[1] * w
        top = cross - 0.014
        g.box((ll + rr) / 2, 0.021, 0.193, rr - ll, 0.215, 0.484, "ink")
        g.sheet(
            ll,
            rr,
            0.004,
            0.076,
            top,
            "face_" + typ,
            (door[0], 0.0, door[1], (top - 0.431) / (2.943 - 0.431)),
        )
        g.box((ll + rr) / 2, -0.035, 0.122, rr - ll, 0.13, 0.197, "carbon")
        for x in [ll, rr]:
            g.box(x, -0.033, top / 2, 0.084, 0.132, top - 0.015, "carbon")
        g.box((ll + rr) / 2, -0.033, top, rr - ll, 0.132, 0.099, "carbon")
        if rr - ll > 1.32:
            g.box((ll + rr) / 2, -0.033, top / 2, 0.067, 0.117, top - 0.06, "carbon")
            for side in [-1, 1]:
                handle(g, (ll + rr) / 2 + side * 0.09)
        else:
            handle(g, rr - 0.129)
        g.box((ll + rr) / 2, -0.24, 0.042, rr - ll + 0.47, 0.581, 0.079, "grey")
        g.box((ll + rr) / 2, -0.41, 0.094, rr - ll + 0.28, 0.75, 0.04, "rubber")
        # cantilevered steel and glass over-door canopy
        if typ in ("sushi", "cafe", "entry", "cofix", "garland", "surf", "red"):
            g.box((ll + rr) / 2, -0.457, top + 0.174, (rr - ll) + 0.56, 1.063, 0.068, "aluminium")
            g.box((ll + rr) / 2, -0.46, top + 0.22, (rr - ll) + 0.56, 1.067, 0.042, "drift")
            g.box((ll + rr) / 2, -0.995, top + 0.141, (rr - ll) + 0.56, 0.054, 0.091, "steel")
            for x in (ll, rr):
                g.rod((x, 0.03, top + 0.58), (x, -0.867, top + 0.183), 0.012, "metal", 7)
        if trim:
            winter_trim(
                g,
                l + 0.495 * w if typ == "ozon" else ll - 0.036,
                r - 0.016 if typ == "ozon" else rr + 0.036,
                top + 0.086,
                typ,
            )
    obj = g.mesh(NAMES[typ], col, 0.0065, 2)
    obj["Витрина"] = typ
    if not close:
        return
    # Area sources are attached to each window, room and sign.
    c = TINT[typ]
    e = {
        "counter": 184,
        "bread": 207,
        "ozon": 137,
        "clinic": 176,
        "city": 157,
        "entry": 42,
        "cross": 78,
        "amber": 105,
        "surf": 85,
        "cofix": 160,
        "stol": 199,
        "pink": 62,
        "sushi": 102,
    }.get(typ, 111)
    direct = g.world(0, -1, -0.52) - g.world(0, 0, 0)
    light(
        col,
        "Витрина • " + typ,
        "AREA",
        g.world(cx, -0.1, 1.93),
        e * 1.49,
        c,
        (w * 0.89, 2.19),
        direct,
        spread=143,
    )
    if typ in ("bread", "counter", "cofix", "clinic", "stol", "city", "sushi", "ozon", "surf", "cafe"):
        lampc = {
            "bread": "bed5ff",
            "counter": "cce4ff",
            "sushi": "f5ccff",
            "cafe": "b8d9ff",
            "cofix": "e4eaff",
        }.get(typ, c)
        light(
            col,
            "Ореол • " + typ,
            "AREA",
            g.world(cx, -0.12, 3.36),
            94,
            lampc,
            (w * 0.78, 0.318),
            g.world(0, -0.24, 0.87) - g.world(0, 0, 0),
        )
    for xx in [l + 0.435, r - 0.435] if w > 3.35 else [cx]:
        g1 = G(origin, rot)
        g1.cyl(xx, -0.228, 4.149, 4.17, 0.115, "grey", 12)
        g1.cyl(xx, -0.228, 4.143, 4.155, 0.089, "diode", 12)
        g1.mesh("Встроенный свет", col)
        light(
            col,
            "Под карнизом",
            "SPOT",
            g.world(xx, -0.232, 4.101),
            38,
            "ffe2bc",
            0.083,
            (0, 0, -1),
            88,
            0.79,
        )


def wall(col, start, end, definition, close=True, trim=True):
    dx, dy = end[0] - start[0], end[1] - start[1]
    w = hypot(dx, dy)
    rot = atan2(dy, dx)
    origin = (*start, 0.0)
    g = G(origin, rot)
    prev = 0
    for site in definition:
        l, r, k, *door = site
        pier(g, prev, l, col, close, not close, k == "entry")
        bay(origin, rot, col, l, r, k, door[0] if door else (), close, trim)
        prev = r
    pier(g, prev, w, col, close, not close)
    g.mesh("Пилоны • плитка и настенные бра", col, 0.006, 2)


def generic(col, a, b, lit=False):
    w = hypot(a[0] - b[0], a[1] - b[1])
    count = max(1, round(w / 6.33))
    s = w / count
    defs = [
        (
            j * s + 0.62,
            (j + 1) * s - 0.65,
            rng.choice(["entry", "meat", "cross", "cafe", "garland", "red", "surf"]),
        )
        for j in range(count)
    ]
    wall(col, a, b, defs, lit, False)


def shops():
    p1 = [
        (-8.7, 0),
        (-8.7, 51),
        (-25.1, 51),
        (-25.1, 46.74),
        (-38.2, 46.74),
        (-50.88, 24.82),
        (-26.05, 0),
    ]
    p2 = [
        (8.7, 0),
        (32.76, 0),
        (53.74, 42.56),
        (38.46, 47.47),
        (25.43, 47.47),
        (25.43, 51.22),
        (8.7, 51.22),
    ]
    c1 = group("2Ак1 • аптека и сервисы", "02 • Магазины")
    c2 = group("2Ак2 • пекарня и кофе", "02 • Магазины")
    base(c1, p1)
    base(c2, p2)
    wall(
        c1,
        p1[0],
        p1[1],
        [
            (1.03, 6.06, "city"),
            (7.32, 11.75, "cross"),
            (13.4, 19.56, "ozon", (0.013, 0.257)),
            (22.56, 27.18, "amber", (0.013, 0.246)),
            (28.82, 33.52, "clinic", (0.013, 0.315)),
            (35.03, 39.84, "stol", (0.053, 0.329)),
            (41.38, 46.10, "sushi", (0.017, 0.339)),
            (47.25, 49.88, "pink"),
        ],
    )
    wall(
        c1,
        p1[-1],
        p1[0],
        [
            (1, 5.35, "garland", (0.66, 0.986)),
            (6.55, 10.56, "cofix", (0.68, 0.985)),
            (11.85, 16.2, "cross", (0.61, 0.978)),
        ],
        True,
        False,
    )
    L = 51.22
    defs = [
        (0.99, 6.24, "bread"),
        (7.69, 13.41, "cafe", (0.022, 0.264)),
        (15.43, 20.61, "garland", (0.687, 0.986)),
        (23.42, 28.5, "wine", (0.65, 0.965)),
        (29.91, 34.91, "surf", (0.576, 0.924)),
        (36.43, 40.96, "red", (0.576, 0.97)),
        (42.52, 47.52, "cofix", (0.684, 0.98)),
        (48.55, 50.33, "entry", (0.04, 0.95)),
    ]
    wall(c2, p2[-1], p2[0], [(L - r, L - l, k, *z) for l, r, k, *z in reversed(defs)])
    wall(
        c2,
        p2[0],
        p2[1],
        [
            (1.0, 6.51, "counter"),
            (8.06, 9.99, "entry", (0.035, 0.91)),
            (11.64, 14.31, "cross"),
            (15.96, 21.45, "meat", (0.54, 0.984)),
            (22.46, 23.38, "entry"),
        ],
    )
    for col, p, ids in [(c1, p1, [1, 2, 3, 4, 5]), (c2, p2, [1, 2, 3, 4, 5])]:
        for i in ids:
            generic(col, p[i], p[i + 1], i in (1, 5))
    status("Podium shops")
