"""Residential buildings. Four elevations per tower, with their own returns,
window reveals, alternating panel bands and facade lighting."""

from core import *

AT = json.load(open(AS / "rooms.json"))
POOL = [
    k
    for k in AT
    if k[:1] in "NCBAD"
    and 25 <= AT[k][-1] <= 221
    and not (k[:1] == "A" and int(k.split("_")[-1]) >= 20)
]
DARK = [k for k in POOL if AT[k][-1] <= 62]
LIT = [k for k in POOL if AT[k][-1] >= 144]


def glazing(g, x1, x2, y, zb, zt, sample=None, detail=True, far=False, dark=False):
    if sample is None or sample not in AT:
        sample = rng.choice(DARK if dark else (LIT if rng.random() < 0.074 else POOL))
    uv = AT[sample]
    m = "offices" if far else "rooms"
    # dark reveal, sill, physical outer frame and glass
    g.bound(x1, x2, y + 0.004, y + 0.15, zb, zt, "black")
    g.sheet(x1 + 0.049, x2 - 0.049, y, zb + 0.054, zt - 0.052, m, uv)
    if detail:
        g.box((x1 + x2) * 0.5, y - 0.032, zb + 0.008, x2 - x1 + 0.035, 0.196, 0.055, "sill")
        n = 3 if x2 - x1 > 2.12 else 2
        for k in range(1, n):
            g.box(x1 + k * (x2 - x1) / n, y - 0.02, (zt + zb) / 2, 0.048, 0.055, zt - zb, "carbon")
        if n == 3 or rng.random() < 0.68:
            g.box((x1 + x2) * 0.5, y - 0.02, zb + 0.46, x2 - x1, 0.052, 0.042, "carbon")


def cage(g, x, y, z, w, h, m="airt", detail=True):
    # Metal screens visible beneath the windows. Rear condenser is recessed.
    g.box(x, y - 0.169, z, w, 0.35, h, m)
    g.box(x, y - 0.354, z, w - 0.069, 0.027, h - 0.069, "dark")
    if detail:
        for k in range(8):
            g.box(x, y - 0.385, z - h * 0.43 + k * h * 0.12, w - 0.046, 0.071, 0.039, m, tilt=-0.25)
        for s in [-1, 1]:
            g.box(x + s * (w * 0.5 - 0.027), y - 0.36, z, 0.054, 0.055, h, m)
        g.box(x, y - 0.351, z + h * 0.49, w, 0.14, 0.04, "rime")


def architectural_light(g, x, z, near, col, wide=False):
    g.box(x, -0.269, z + 0.06, 0.385, 0.42, 0.15, "grey")
    g.box(x, -0.317, z - 0.023, 0.218, 0.159, 0.043, "diode")
    if near:
        light(
            col,
            "Свет архитектуры",
            "SPOT",
            g.world(x, -0.779, z - 0.068),
            625 if wide else 750,
            "ffd194",
            0.14,
            g.world(0, 0.29, -1) - g.world(0, 0, 0),
            54 if wide else 61,
            0.8,
        )


def towerface(col, base, rot, w, H, h0, n, style, idx, lod):
    g = G(base, rot)
    a = G(base, rot)
    detail = lod == 0
    is5 = style == "five"
    if is5:
        rows = [
            (0, 0.036),
            (0.13, 0.20),
            (0.288, 0.355),
            (0.40, 0.492),
            (0.52, 0.612),
            (0.655, 0.725),
            (0.815, 0.884),
            (0.961, 1),
        ]
    else:
        rows = [
            (0, 0.044),
            (0.092, 0.164),
            (0.228, 0.332),
            (0.376, 0.447),
            (0.498, 0.569),
            (0.615, 0.715),
            (0.78, 0.852),
            (0.947, 1),
        ]
    # Shell set behind all the apertures.
    f = (H - h0 - 1.14) / n
    top = h0 + f * n
    g.bound(0, w, 0.162, 0.36, h0 - 0.065, top, "recess")
    lime = lambda: "lime" + str(rng.randrange(6))
    for j, ((_, en), (st, _)) in enumerate(zip(rows, rows[1:])):
        L = en * w
        R = st * w
        m = lime()
        g.bound(L, R, -0.02, 0.17, h0, top, m)
        if lod < 2:
            for ii in range(1, 2 * n):
                z = top - ii * f * 0.5
                g.box((L + R) * 0.5, -0.023, z, R - L, 0.009, 0.015, "stone")
            if R - L > 1.4:
                g.box((L + R) * 0.5, -0.023, (h0 + top) * 0.5, 0.017, 0.009, top - h0, "stone")
    # Architectural palette varies at the offset cross stripes.
    for j, (ls, rs) in enumerate(rows):
        l = ls * w
        r = rs * w
        cx = (l + r) * 0.5
        for i in range(n):
            z = top - f * (i + 1)
            cross = (i + (2 if is5 else 0)) % 6 == (4 if j < 4 else 1)
            pale = (is5 and j in (3, 4)) or cross and j not in (0, 3, 4, 7)
            m = lime() if pale else rng.choice(["dark", "dark", "recess", "warmdark"])
            g.bound(l, r, 0.004, 0.16, z, z + f, m)
            typ = "N" if is5 else "A"
            k = f"{typ}_{j - 1}_{i}"
            if (
                j == 0
                or j == 7
                or (idx > 0 and rng.random() < 0.78)
                or (style not in ("five", "one") and rng.random() < 0.67)
                or (typ == "A" and i > 19)
            ):
                k = None
            opening = 2.2 if j in (0, 7) or (not is5 and j in (2, 5)) else 1.68
            if cross:
                opening = 2.18
            t = z + f - 0.40
            b = t - opening
            glazing(
                g,
                l + 0.009,
                r - 0.009,
                -0.007,
                b,
                t,
                k,
                detail,
                far=(lod >= 2),
                dark=(i == n - 1 and is5),
            )
            if j in ((1, 3, 4, 6) if is5 else (1, 3, 4, 6)) and i < n - 1 and lod < 2 and not cross:
                cage(
                    a,
                    cx + rng.choice([-0.08, 0.06]),
                    -0.01,
                    b - 0.28,
                    1.01,
                    0.716,
                    "air" if pale else "airt",
                    detail and i > n - 14,
                )
            if j in [0, 7] or (not is5 and j in (2, 5)):
                if lod <= 1:
                    a.box(cx, -0.167, b + 0.592, r - l, 0.052, 0.045, "carbon")
                    a.box(cx, -0.161, b + 0.145, r - l, 0.045, 0.034, "carbon")
                    a.box(cx, -0.108, b + 0.369, 0.063, 0.15, 0.516, "carbon")
                    if lod == 0:
                        for k in range(1, 11):
                            a.box(l + k * (r - l) / 11, -0.158, b + 0.36, 0.018, 0.019, 0.45, "steel")
    # Wrapping white brise-soleil and slender strips in orange anodised metal.
    for side in range(2):
        hleft = 0.501 * w if is5 else 0.571 * w
        L, R = (-0.075, hleft + 0.10) if side == 0 else (hleft - 0.11, w + 0.075)
        k = 4 if not side else 1
        if is5:
            k = 3 if not side else 4
        stripe = 0
        for i in range(k, n + 1, 6):
            z = top - i * f
            if i < n:
                g.bound(L, R, -0.303, 0.02, z - 0.23, z + 0.23, "ribbon")
                g.bound(L, R, -0.311, -0.029, z + 0.227, z + 0.274, "drift")
                if not is5 or (side == 0 and i > 3):
                    g.bound(L, R, -0.25, 0.02, z - f - 0.16, z - f + 0.173, "ribbon")
                    g.bound(L, R, -0.255, -0.026, z - f + 0.171, z - f + 0.213, "drift")
            stripe += 1
    bands = (
        [
            (1, 0, 4, 0.0),
            (0, 5, 10, 1.0),
            (2, 11, 16, 0.0),
            (0, 17, 22, 1.0),
            (5, 2, 7, 0.2),
            (4, 8, 13, 0.0),
            (5, 14, 19, 1.0),
            (4, 20, 22, 0.0),
        ]
        if not is5
        else [
            (1, 0, 9, 0.9),
            (0, 15, 22, 0.15),
            (5, 0, 4, 0.12),
            (3, 6, 12, 0.1),
            (5, 12, 18, 0.8),
            (6, 18, 22, 0.2),
        ]
    )
    for j, i0, i1, o in bands:
        if i0 >= n:
            continue
        A = rows[j][1] * w
        B = rows[j + 1][0] * w
        ww = min(0.95 if j in [0, 4] else 0.604, B - A - 0.06)
        x = A + ww * 0.5 + (B - A - ww) * o
        z1 = top - i0 * f - 0.24
        z0 = top - min(n, i1) * f + 0.14
        g.box(x, -0.064, (z0 + z1) * 0.5, ww, 0.087, z1 - z0, "bronze")
        architectural_light(g, x, z1, lod < 2, col)
    for j in (1, 3, 5):
        A = rows[j][1] * w
        B = rows[j + 1][0] * w
        for i in range(1 if j == 5 else 4, n, 6):
            z = top - f * i
            g.bound(A, min(A + 1, B), -0.084, 0.013, z - f + 0.22, z - 0.24, "gold")
    g.bound(-0.04, w + 0.04, -0.038, 0.36, top, H, "lime0")
    g.box(w * 0.5, -0.275, H - 0.28, w + 0.6, 0.515, 0.375, "ribbon")
    g.box(w * 0.5, -0.281, H - 0.502, w - 0.9, 0.28, 0.078, "mist")
    g.box(w * 0.5, -0.275, H - 0.06, w + 0.59, 0.52, 0.09, "drift")
    for x in [0.24, w - 0.24]:
        g.cyl(x, 0.36, H, H + 0.711, 0.037, "carbon", 6)
        g.orb(x, 0.36, H + 0.714, 0.109, "tip", 8, 4)
    g.mesh("Фасад %d • камень, стекло, карнизы" % (idx + 1), col)
    a.mesh("Фасад %d • экраны и ограждения" % (idx + 1), col)


def retail_base(o, r, w, d, z, col, style, lod):
    g = G(o, r)
    is5 = style == "five"
    g.box(w / 2, d / 2, z / 2, w - 0.1, d - 0.1, z, "recess")
    g.box(w * 0.5, d * 0.5, z - 0.2, w + 0.69, d + 0.66, 0.54, "wall")
    for i in range(8):
        x0 = w * i / 8
        x1 = x0 + w / 8
        g.box(x0 + 0.363, -0.15, z / 2, 0.73, 0.54, z, "wall" if i != 5 else "bronze")
        g.sheet(
            x0 + 0.735,
            x1,
            -0.12,
            0.27,
            3.75,
            "face_" + rng.choice(["entry", "cafe", "cross", "cofix", "pink"]),
        )
        g.sheet(
            x0 + 0.735,
            x1,
            -0.12,
            3.81,
            4.35,
            "sign_" + rng.choice(["entry", "cross", "cofix", "clinic"]),
        )
        g.box(x0 + w / 16 + 0.28, -0.083, 4.96, w / 8 - 0.72, 0.18, 1.14, "dark")
        g.sheet(x0 + 0.735, x1, -0.12, 5.59, z - 0.92, "offices", AT[rng.choice(DARK)])
        for j in [0, 1]:
            g.box(x0 + 0.735 + j * (x1 - x0 - 0.735) / 2, -0.122, z / 2, 0.079, 0.12, z - 0.38, "steel")
        if not i % 2:
            architectural_light(g, x0 + 0.36, z - 0.46, lod < 2, col, True)
    if is5:
        for k in [1, 4, 6, 7]:
            xx = w * k / 8 + 0.363
            g.box(xx, -0.44, 5.19, 0.296, 0.19, 0.39, "steel")
            for sign in [-1, 1]:
                g.box(xx, -0.442, 5.19 + sign * 0.213, 0.278, 0.237, 0.042, "diode")
                light(
                    col,
                    "Двусторонний свет",
                    "SPOT",
                    g.world(xx, -0.864, 5.19 + 0.27 * sign),
                    239,
                    "ffe0b8",
                    0.081,
                    g.world(0, 0.177, sign) - g.world(0, 0, 0),
                    50,
                    0.67,
                )
        for k in [0.0, w * 0.52, w]:
            light(
                col,
                "Вестибюль",
                "AREA",
                g.world(k, -0.678, 3.55),
                232,
                "d9eeff",
                (3.33, 2.448),
                g.world(0, -1, -0.55) - g.world(0, 0, 0),
            )
    # side returns of the foyer
    for sign in [-1, 1]:
        x = 0 if sign < 0 else w
        for j in range(8):
            u = (j + 0.5) * d / 8
            g.box(x + sign * 0.01, u, z * 0.482, 0.17, d / 8 - 0.481, z * 0.925, "glass")
            g.box(x + sign * 0.13, u - d / 16, z * 0.5, 0.45, 0.511, z, "lime3")
            g.box(x + sign * 0.126, u, z * 0.45, 0.094, d / 8, 0.14, "carbon")
            g.box(x + sign * 0.136, u, z * 0.483, 0.099, 0.07, z * 0.92, "carbon")
            if j % 3 == 2:
                g.box(x + sign * 0.145, u, z * 0.42, 0.085, d / 8 - 0.813, 0.125, "skyblue")
        g.box(x + sign * 0.137, d * 0.5, z * 0.736, 0.22, d, 0.25, "wall")
    g.mesh("Нижние этажи", col)


def tower(name, xy, end, d, z, h0, n=22, style="one", lods=(0, 0, 1, 1)):
    col = group(name, "03 • Башни")
    dx, dy = end[0] - xy[0], end[1] - xy[1]
    w = hypot(dx, dy)
    rot = atan2(dy, dx)
    g = G((*xy, 0.0), rot)
    g.box(w / 2, d / 2, (z + h0 - 0.13) * 0.5, w - 0.38, d - 0.39, z - h0 + 0.13, "recess")
    g.box(w / 2, d / 2, z - 0.06, w, d, 0.14, "drift")
    g.box(w * 0.5, d * 0.5, z + 1.23, w * 0.48, d * 0.42, 2.46, "stone")
    g.box(w * 0.5, d * 0.5, z + 2.49, w * 0.48 + 0.2, d * 0.42 + 0.12, 0.13, "drift")
    for u in range(5):
        g.cyl(w * 0.26 + u * 1.15, d * 0.33, z + 1, z + 3.47, 0.313, "air", 10)
        g.cyl(w * 0.26 + u * 1.15, d * 0.33, z + 3.47, z + 3.6, 0.4, "steel", 10)
    g.mesh("Кровля и сердцевина", col)
    if style in ["five", "north", "distant"]:
        retail_base((*xy, 0), rot, w, d, h0, col, style, lods[0])
    for i, (x, y, l) in enumerate([(0, 0, w), (w, 0, d), (w, d, w), (0, d, d)]):
        towerface(col, g.world(x, y, 0), rot + i * pi / 2, l, z, h0, n, style, i, lods[i])
    status(name)


def towers():
    tower(
        "2Ак1 • восточная",
        (-38.20, 21.03),
        (-12.04, 21.03),
        25.7,
        77.33,
        5.60,
        style="one",
        lods=(0, 0, 1, 2),
    )
    tower(
        "2Ак2 • западная",
        (12.18, 21.77),
        (38.46, 21.77),
        25.67,
        77.33,
        5.60,
        style="two",
        lods=(0, 2, 1, 0),
    )
    tower(
        "25к5 • за проездом",
        (-25.70, -86.25),
        (-44.22, -66.48),
        26.79,
        83.6,
        10.43,
        style="five",
        lods=(0, 1, 2, 2),
    )
    tower(
        "25к4 • над галереей",
        (8.1, -143.15),
        (-18.17, -143.15),
        25.22,
        75.42,
        10.24,
        n=21,
        style="north",
        lods=(1, 2, 2, 1),
    )
    for k, (x, y, w, d, z) in enumerate(
        [
            (62.3, -198.78, 26.12, 26.2, 75.71),
            (13.16, -241.1, 27.08, 25.7, 76.2),
            (113.50, -276.51, 25.2, 28.12, 91.8),
            (62.25, -346.3, 26.71, 26.2, 77),
        ]
    ):
        tower(
            f"Дальний план • {k + 1}",
            (x, y),
            (x - w, y),
            d,
            z,
            9.7,
            n=21 if k != 2 else 26,
            style="distant",
            lods=(2, 2, 2, 2),
        )


def endblock(name, x0, x1, y, angle, levels, cols, mode, dep=15.5, main=False):
    col = group(name, "04 • Квартал / в глубине")
    g = G((x0, y, 0), angle)
    a = G((x0, y, 0), angle)
    w = x1 - x0
    h0 = 4.49
    f = 3.092
    h = h0 + (levels - 1) * f + 0.85
    matid = {0: "brick8", 1: "brick2", 2: "ochre", 3: "clay"}[mode]
    g.bound(0.01, w - 0.01, 0.17, dep, 0.019, h, matid)
    g.bound(0, w, 0.01, dep, h - 0.12, h + 0.06, "mute")
    g.bound(-0.01, w + 0.01, -0.034, dep, h + 0.058, h + 0.175, "drift")
    g.bound(0, w, -0.014, 0.191, h0, h - 0.117, matid)
    # Bands of warm and cool bonded masonry.
    if mode in (0, 1, 3):
        rows = round((h - h0) / 0.32)
        step = (h - h0) / rows
        for j in range(rows):
            xx = 0
            while xx < w - 0.024:
                s = min(w - xx, rng.choice([0.55, 1.16, 1.16, 1.21, 1.86, 1.87, 2.4]))
                mid = rng.randrange(0, 8) if mode == 1 else rng.randrange(8, 16)
                a.bound(
                    xx,
                    xx + s - 0.015,
                    -0.034 + rng.uniform(-0.006, 0),
                    0.004,
                    h0 + step * j,
                    h0 + (j + 1) * step - 0.014,
                    "brick" + str(mid),
                )
                xx += s
    for i in range(cols):
        cx = (i + 0.5) * w / cols
        if i % 2 == 1:
            cx += 0.052
        ww = 2.15 if i % 3 == 2 else 1.86
        for j in range(levels - 1):
            z = h0 + j * f + 1.044
            material = "C" if mode == 1 else "B" if mode == 0 else "D"
            sm = material + "_" + str(i) + ("_%d" % (levels - 2 - j)) if main else None
            if mode == 2 and j in (0, 2, 4, 6, 7):
                g.box(cx, -0.044, z + 2.27, ww + 0.01, 0.079, 1.62, "warmdark")
            glazing(
                g, cx - 0.5 * ww, cx + 0.5 * ww, -0.096, z, z + 1.845, sm, detail=main, far=not main
            )
            if i % 3 == 1 or (mode == 2 and i % 2 == 1):
                cage(
                    g,
                    cx + 0.26 * (-1 if i % 2 else 1),
                    -0.093,
                    z - 0.44,
                    0.96,
                    0.675,
                    "air" if mode == 1 else "airt",
                    detail=main,
                )
            if main and i % 2 == 0:
                g.box(cx, -0.18, z + 0.5, ww, 0.058, 0.032, "carbon")
        if not i % 3:
            g.cyl(cx, 1.85, h, h + 0.65, 0.206, "grey", 10)
            g.cyl(cx, 1.85, h + 0.65, h + 0.721, 0.266, "steel", 10)
        if main:
            g.cyl(cx, 0.25, h, h + 0.737, 0.011, "carbon", 6)
    g.rod((0, 0.23, h + 0.692), (w, 0.23, h + 0.692), 0.029, "steel", 8)
    g.box(w * 0.5, 0, 2.15, w, 0.23, 4.3, "recess")
    # Homes set over a continuous retail level.
    mcount = max(3, round(w / 3.67))
    step = w / mcount
    for k in range(mcount):
        l = step * k
        r = step * (k + 1) - 0.67
        matid = rng.choice(
            ["cofix", "cross", "surf", "entry", "cafe", "clinic", "bread", "sushi", "red", "pink"]
        )
        g.box(r + 0.335, -0.147, h0 / 2, 0.67, 0.39, h0, "warmdark")
        g.sheet(l, r, -0.155, 0.19, 2.98, "face_" + matid)
        g.sheet(l, r, -0.155, 3.03, 3.57, "sign_" + matid)
        g.box((l + r) / 2, -0.188, 1.56, 0.064, 0.1, 3.04, "carbon")
        if k % 2 == 0 and main:
            g.box(r + 0.335, -0.367, 3.78, 0.136, 0.204, 0.269, "lamp")
            light(
                col,
                "Входная группа",
                "SPOT",
                g.world(r + 0.335, -0.63, 3.82),
                84,
                "ffd3a5",
                0.09,
                g.world(0, 0.13, -1) - g.world(0, 0, 0),
                57,
                0.79,
            )
    g.mesh("Секция • %s этажей" % levels, col)
    a.mesh("Кладка • %s этажей" % levels, col)


def endblocks():
    name = "2Ак3 • вдоль улицы"
    for l, r, lv, n, m in [
        (-22.7, -6.74, 11, 5, 0),
        (-6.74, 26.2, 9, 11, 1),
        (26.2, 47.2, 10, 6, 2),
        (47.2, 60.2, 7, 4, 3),
        (60.2, 73.1, 9, 4, 1),
    ]:
        endblock(name, l, r, 94.12, 0, lv, n, m, 15.6, main=l < 47)
    endblock(name, -22.7, 2.4, 109.71, pi / 2, 11, 8, 1)
    endblock(name, -22.7, 7, 134.82, pi / 2, 12, 10, 0)
    endblock(name, -22.7, 11, 164.53, pi / 2, 10, 11, 2)
    endblock(name, 73.1, 129.2, 165, -pi / 2, 9, 18, 0)
    endblock(name, 23, 76, 180.2, pi, 9, 17, 1)
    far = "Переулок • дальние секции"
    endblock(far, 73.1, 93.7, 113.2, 0, 10, 7, 0)
    endblock(far, 93.7, 121, 113.2, 0, 10, 9, 1)
    endblock(far, 73.1, 92.77, 128.7, pi / 2, 11, 7, 3)
    endblock(far, -58, -30, 174.1, 0.035, 8, 9, 1)
    endblock(far, -86, -58, 174.1, 0.035, 10, 8, 0)
    endblock(far, -125, -93, 94, 0.004, 12, 9, 2)
    status("Urban block")


def arcade():
    mat("blueglass", "3897de", 0.31, 0.45, lit=3.2)
    col = group("Галерея • Каширский проезд", "03 • Башни")
    # Two-storey podium bridging the pair in the background
    pts = [
        (-18.17, -143.16),
        (-17.2, -135.8),
        (-9.26, -126.6),
        (-5.7, -124.4),
        (-0.84, -124.4),
        (3.27, -127.2),
        (59.0, -181.53),
        (59, -199),
    ]
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        w = hypot(bx - ax, by - ay)
        g = G((bx, by, 0), atan2(ay - by, ax - bx))
        g.box(w / 2, 5, 5.1, w, 9.55, 10.24, "dark")
        g.box(w / 2, 0.5, 10.32, w + 0.38, 2.8, 0.55, "ribbon")
        g.box(w / 2, 0.5, 10.64, w + 0.38, 2.8, 0.09, "drift")
        n = max(round(w / 4.3), 1)
        for i in range(n):
            k = i * w / n
            r = k + w / n
            g.box(k + 0.33, -0.065, 5, 0.66, 0.78, 10.1, "wall")
            m = rng.choice(["cross", "clinic", "cofix", "surf"])
            g.sheet(k + 0.66, r, 0.11, 0.35, 3.63, "face_" + m)
            g.sheet(k + 0.66, r, 0.11, 3.67, 4.35, "sign_" + m)
            g.sheet(k + 0.66, r, 0.11, 5.3, 8.9, "rooms", AT[rng.choice(LIT if i < 2 else POOL)])
            if ax < 5:
                g.box((k + r) * 0.5, 0.053, 8.49, 0.5 * (r - k), 0.082, 0.124, "skyblue")
                g.box((k + r) * 0.5, 0.053, 6.35, (r - k), 0.075, 0.076, "blueglass")
            if ax < 5 and i % 2 == 0:
                light(col, "Витражи", "POINT", g.world((k + r) / 2, -1.4, 6.67), 174, "86d3ff", 1.45)
            g.box((k + r) / 2, 0.05, 7.16, 0.061, 0.15, 4.08, "steel")
            light(
                col,
                "Колонна",
                "SPOT",
                g.world(k + 0.31, -1, 8.52),
                425,
                "ffddb5",
                0.12,
                g.world(0, 0.13, -1) - g.world(0, 0, 0),
                45,
                0.7,
            )
        g.mesh("Галерея • витражи", col)
    status("Gallery")
