"""Winter tree modelled with linked needles on individual irregular boughs.
Each ornament projects from the canopy. Star, garlands and fence are separate."""

from core import *

rnd = random.Random(2116)
U = rnd.uniform
pick = rnd.choice
XY = (0.656, -0.767)


def radius(z):
    return 0.054 + 1.192 * max(0.0, (5.565 - z) / 4.94) ** 0.97


def pos(a, r, z):
    return V((r * cos(a), r * sin(a), z))


def materials():
    for i, c in enumerate(
        ["111e16", "192c21", "253c28", "2e4930", "45512a", "102416", "263020", "172f25"]
    ):
        mat("needles" + str(i), c, 0.55, spec=0.42)
    for i, h, m, r in [
        ("wine", "cf1722", 0.56, 0.192),
        ("redgloss", "b91c29", 0.8, 0.134),
        ("holly", "cb1727", 0.31, 0.325),
        ("honey", "f7bc30", 0.83, 0.173),
        ("champagne", "ffdb77", 0.72, 0.217),
        ("glossy", "ffdc83", 0.97, 0.105),
        ("pearl", "f6eee0", 0.58, 0.245),
        ("platinum", "fcf5e4", 0.89, 0.123),
        ("bell", "dea331", 0.78, 0.252),
        ("hook", "e6b45e", 0.66, 0.298),
    ]:
        b = mat(i, h, r, m, texnoise=(85, 0.04))
        bs = next(n for n in b.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bs.inputs["Coat Weight"].default_value = 0.32
        bs.inputs["Coat Roughness"].default_value = 0.08
    for k, c, e in [
        ("led1", "ffe894", 19),
        ("led2", "ffd389", 9),
        ("led3", "fff1bf", 29),
        ("led4", "c5e7ff", 15),
        ("star", "ffb633", 2.35),
    ]:
        mat(k, c, 0.18, 0.05, lit=e)
    mat("strap", "3d6459", 0.61, 0.1)
    mat("inner", "dfbe83", 0.47, 0.08)


def fence(col):
    # Flat 1.09 m advertising panels, skirting, seam caps and warm interior.
    g = G((*XY, 0))
    yaw = -0.925
    pts = [pos(yaw + tau * i / 8, 1.424, 0.757) for i in range(8)]
    keys = [1, 0, 0, 2, 0, 1, 0, 0]
    for i, p in enumerate(pts):
        q = pts[(i + 1) % 8]
        a = rnd.uniform(0.006, 0.018)
        l = p.copy()
        r = q.copy()
        l.z = -0.037
        r.z = -0.037
        g.poly([l, r, q, p], "print" + str(keys[i]), False, [(0, 0), (1, 0), (1, 1), (0, 1)])
        pl = p.copy()
        ql = q.copy()
        pl.xy *= 0.987
        ql.xy *= 0.987
        bl = pl.copy()
        br = ql.copy()
        bl.z = 0
        br.z = 0
        g.poly([br, bl, pl, ql], "inner")
        g.poly([p, q, ql, pl], "brass")
        g.rod(l, p, 0.0075, "air", 6)
        for h in [0.101, 0.657]:
            g.orb(l.x * 1.002, l.y * 1.002, h, 0.009, "silver", 6, 3)
    g.cyl(0, 0, 0.013, 0.411, 0.18, "carbon", 16)
    g.cyl(0, 0, 0.2, 5.87, 0.112, "bark", 12, 0.024)
    return g.mesh("Восемь щитов • LIFE Варшавская", col, 0.002)


def branch(variant):
    g = G()
    cen = [
        V((-0.545, 0, -0.061)),
        V((-0.335, 0.01, -0.054)),
        V((-0.251, 0.0, -0.046)),
        V((-0.123, 0, -0.031)),
        V((0, 0, 0.012)),
    ]
    g.tube(cen, [0.014, 0.009, 0.008, 0.005, 0.002], "needles5", 6)

    def needle_stem(p, q, mul, ang):
        # Supplementary winter sprays and single tapered blades.
        w = q - p
        length = w.length
        d = w.normalized()
        n = d.orthogonal().normalized()
        v = d.cross(n).normalized()
        g.rod(p, q, 0.006 * mul, "needles0", 5, 0.001, False)
        g.rod(p + 0.15 * w, q, 0.019 * mul, "needles" + str(pick([1, 5, 7, 3])), 6, 0.006, False)
        for k in range(round(length * 485)):
            tt = U(0, 1)
            phi = k * 2.4 + ang + U(-0.42, 0.42)
            ca = cos(phi)
            sa = sin(phi)
            u = n * ca + v * sa
            direct = (u * U(0.62, 1.11) + d * U(0.05, 0.94)).normalized()
            start = p + tt * w + u * 0.0045
            l = U(0.017, 0.051) * mul * (1 - 0.24 * tt)
            tip = start + direct * l + V((0.0, 0.0, U(0.0, 0.008)))
            across = (v * ca - n * sa) * U(0.0014, 0.0048)
            m = pick(
                [
                    "needles0",
                    "needles1",
                    "needles2",
                    "needles3",
                    "needles3",
                    "needles4",
                    "needles5",
                    "needles6",
                    "needles7",
                ]
            )
            g.poly([tuple(start - across), tuple(start + across), tuple(tip)], m)
            if k % 4 == 0:
                g.poly([tuple(start - 0.005 * d), tuple(start + 0.005 * d), tuple(tip)], m)

    for i in range(7):
        x = -0.41 + i * 0.053 + U(-0.012, 0.012)
        p = V((x, U(-0.012, 0.012), x * 0.1 - 0.018))
        length = U(0.134, 0.169) * (1 - 0.077 * i)
        for s in [-1, 1]:
            q = p + V((length * U(0.37, 0.94), s * length * U(0.72, 1.26), length * U(-0.48, 0.52)))
            needle_stem(p, q, U(0.89, 1.2), U(0, tau))
        if not i % 2:
            q = p + V((length * 0.75, U(-0.05, 0.05), length * U(0.36, 0.82)))
            needle_stem(p, q, 0.89, U(0, tau))
    needle_stem(cen[-3], cen[-1], 1.18, 0)
    return g


def boughs(col):
    # Reuse geometry, not billboards. A clipped, layered inner volume ensures density.
    library = []
    for i in range(20):
        g = branch(i)
        ob = g.mesh("Лапа • %02d" % i, col)
        library.append(ob)
    core = G((*XY, 0))
    count = 0
    for k in range(34):
        z = 0.658 + k * 0.146
        R = radius(z)
        rays = max(5, round(tau * R / 0.186))
        start = U(0, tau)
        for j in range(rays):
            a = start + tau * (j + U(-0.24, 0.24)) / rays
            r = R + U(-0.04, 0.086)
            zz = z + U(-0.051, 0.061)
            p = pos(a, r, zz)
            if count < len(library):
                ob = library[count]
            else:
                ref = pick(library)
                ob = addobj("Ветвь • ярус %02d" % (k + 1), ref.data, col)
            ob.location = p + V((*XY, 0))
            s = min(1.12, 0.276 + R * 1.27)
            ob.scale = (s * U(0.86, 1.12), U(0.9, 1.19) * (1 if r > 0.18 else 0.65), U(0.86, 1.33))
            ob.rotation_euler = (U(-0.49, 0.49), U(-0.44, 0.23), a + U(-0.21, 0.21))
            count += 1
        n = 39
        for i in range(n):
            l = i * tau / n
            r = (i + 1) * tau / n
            for off in [0, 0.054]:
                aa = max(0.028, R * 0.796 + U(-0.026, 0.035) - off)
                bb = max(0.022, aa - 0.1)
                core.poly(
                    [
                        pos(l, aa, z - 0.095),
                        pos(r, aa, z - 0.095),
                        pos(r, bb, z + 0.17),
                        pos(l, bb, z + 0.17),
                    ],
                    pick(["needles1", "needles0", "needles2", "needles7"]),
                )
    core.mesh("Внутренняя крона", col)
    status(f"{count} branches with needles")


def rib(g, x, y, z, rad, m, j=14):
    # Fluted anodized ball.
    n = 48
    k = 9
    for i in range(k + 1):
        phi = -pi / 2 + pi * i / k
        b = len(g.v)
        for u in range(n):
            a = tau * u / n
            r = rad * max(0.002, cos(phi)) * (1 + 0.053 * cos(a * 16 + phi * 1.1))
            g.v.append((x + r * cos(a), y + r * sin(a), z + rad * sin(phi)))
        if i:
            for l in range(n):
                g.f((b - n + l, b - n + (l + 1) % n, b + (l + 1) % n, b + l), m, True)


def ornaments(col):
    balls = [G((*XY, 0)) for _ in range(4)]
    seen = []
    for n in range(4650):
        if len(seen) >= 655:
            break
        z = 5.563 - 4.733 * sqrt(U(0.001, 1.0))
        u = U(0, 1)
        if u < 0.367:
            typ = 0
            rr = U(0.027, 0.041)
            m = pick(["redgloss", "wine", "holly"])
        elif u < 0.48:
            typ = 1
            rr = U(0.064, 0.087)
            m = pick(["pearl", "platinum", "pearl"])
        elif u < 0.897:
            typ = 2
            rr = U(0.046, 0.069)
            m = pick(["glossy", "champagne", "honey", "honey"])
        else:
            typ = 3
            rr = U(0.057, 0.083)
            m = pick(["champagne", "bell", "pearl", "champagne"])
        if z > 5.03:
            rr *= 0.78
        a = U(0, tau)
        p = pos(a, radius(z) + U(-0.023, 0.086) + rr * 0.23, z)
        if any(abs(p.z - q.z) < rr + r + 0.03 and (p - q).length < (rr + r + 0.028) for q, r in seen):
            continue
        seen.append((p, rr))
        g = balls[typ]
        if typ == 3:
            rib(g, *p, rr, m)
        else:
            g.orb(*p, rr, m, 16 if rr > 0.05 else 12, 10 if rr > 0.05 else 7)
        g.cyl(p.x, p.y, p.z + rr * 0.94, p.z + rr * 1.18, 0.23 * rr, "hook", 8)
        g.rod(
            p + V((0, 0, rr * 1.15)),
            p + V((-0.089 * cos(a), -0.089 * sin(a), rr + 0.068)),
            0.0014,
            "brass",
            4,
        )
    for g, n in zip(balls, ["Рубин", "Перламутр", "Шампанское", "Рифлёные"]):
        g.mesh("Шары • " + n, col)
    status(f"{len(seen)} ornaments")


def fairy(col):
    g = G((*XY, 0))
    cable = G((*XY, 0))
    lights = 0
    for j in range(2):
        pts = []
        count = 1030 if j == 0 else 670
        phi = j * pi * 0.76
        for i in range(count):
            t = i / count
            z = 5.54 - 4.777 * sqrt(1 - t)
            phi += tau * (0.069 if j == 0 else 0.102) / max(0.57, tau * radius(z))
            zz = z + 0.083 * sin(phi * 6 + j) + 0.069 * cos(phi * 1.97) + U(-0.081, 0.078)
            r = radius(zz) + U(-0.009, 0.079)
            p = pos(phi, r, max(0.791, zz))
            pts.append(p)
            m = rnd.choices(["led1", "led2", "led3", "led4"], [0.44, 0.33, 0.195, 0.035])[0]
            g.orb(p.x, p.y, p.z, U(0.0064, 0.0138), m, 7, 4)
            lights += 1
            if i % 24 == 1 and j == 0:
                q = pos(phi, r + 0.053, zz)
                light(col, "Гирлянда • свет", "POINT", g.world(*q), U(1.14, 2.01), "ffdf7f", 0.066)
        cable.tube(pts, 0.0027, "needles0", 4)
    g.mesh("Тёплые лампочки • %d" % lights, col)
    cable.mesh("Тёмный провод", col)


def star(col):
    g = G((*XY, 0), -0.834)
    h = 5.868

    def pt(a, r, d):
        return V((sin(a) * r, d, h + cos(a) * r))

    for k in [-1, 1]:
        ring = [pt(pi * j / 5, 0.265 if j % 2 == 0 else 0.133, k * 0.066) for j in range(10)]
        for i, v in enumerate(ring):
            right = ring[(i + 1) % 10]
            g.rod(v, right, 0.012, "star", 8)
            g.rod(v, (0, 0.093 * k, h), 0.0064, "brass", 7)
            if k == 1:
                g.rod(v, v - V((0, 0.132, 0)), 0.01, "star", 7)
            if not i % 2:
                g.rod(v, ring[(i + 4) % 10], 0.0056, "star", 5)
            for j in range(5):
                g.orb(
                    *(v + (right - v) * j / 5),
                    0.013 if j % 2 else 0.0165,
                    "led2" if i % 2 else "gilt",
                    7,
                    4,
                )
                if not i % 2 and j % 2:
                    g.orb(*(v * 0.53 + V((0, 0.12 * k, h)) * 0.47), 0.018, "gilt", 7, 4)
    g.cyl(0, 0, 5.40, 5.71, 0.024, "brass", 12)
    g.orb(0, 0, h, 0.061, "led1", 10, 5)
    g.mesh("Золотая звезда • проволочный каркас", col)
    light(col, "Звезда", "POINT", g.world(0, -0.16, h), 5.6, "ffce65", 0.23)


def tree():
    materials()
    name = "05 • Новогодняя ель"
    c = group(name)
    fence(c)
    boughs(group("Хвоя • 34 яруса", c))
    ornaments(group("Шары и подвесы", c))
    fairy(group("Электрогирлянды", c))
    star(c)
    status("Tree")
