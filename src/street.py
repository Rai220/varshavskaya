from core import *

rng = random.Random(9064)
U = rng.uniform


def ground(x, y):
    return float(TERRAIN["z"][np.argmin(abs(TERRAIN["y"] - y)), np.argmin(abs(TERRAIN["x"] - x))])


TERRAIN = dict(np.load(AS / "ground.npz"))


def disk(x, y, height=4.94, on=True, remote=False):
    col = "06 • Освещение / торшеры"
    g = G((x, y, 0))
    g.cyl(0, 0, -0.16, height - 0.007, 0.055, "carbon", 16, 0.043)
    g.cyl(0, 0, -0.03, 0.33, 0.071, "steel", 16)
    g.cyl(0, 0, 0.30, 0.32, 0.073, "black", 16)
    g.box(0, -0.054, 0.568, 0.047, 0.008, 0.226, "steel")
    for a in [0, pi]:
        g.orb(0.047 * cos(a), 0.047 * sin(a), 0.691, 0.009, "silver", 6, 4)
    g.cyl(0, 0, height - 0.09, height + 0.032, 0.064, "carbon", 18)
    g.cyl(0, 0, height - 0.023, height + 0.011, 0.248, "lamp" if on else "wall", 28, 0.268)
    g.cyl(0, 0, height + 0.01, height + 0.052, 0.287, "steel", 32, 0.286)
    g.cyl(0, 0, height + 0.052, height + 0.085, 0.289, "rime", 32, 0.247)
    g.cyl(0, 0, height + 0.085, height + 0.105, 0.247, "drift", 32, 0.11)
    g.mesh("Диск • " + ("свет" if on else "выключен"), col, 0.0028)
    if on:
        light(
            col,
            "Диск • вниз",
            "AREA",
            (x, y, height - 0.073),
            233 if not remote else 158,
            "ffedce",
            0.48,
            spread=148,
        )


def arm(x, y, ang=0, h=4.55, road=False, remote=False):
    col = "06 • Освещение / консоли"
    g = G((x, y, 0), ang)
    if road:
        g.cyl(0, 0, -0.15, h, 0.108, "air", 12, 0.06)
    else:
        g.box(0, 0, h / 2 - 0.075, 0.146, 0.146, h + 0.24, "carbon")
        g.box(0, 0, 0.24, 0.182, 0.18, 0.66, "steel")
        g.box(0, -0.077, 0.795, 0.092, 0.009, 0.28, "steel")
        g.box(0, -0.076, 1.48, 0.052, 0.006, 0.081, "stone")
    length = 1.16 if road else 0.629
    g.box(0, 0, h - 0.069, length * 2, 0.111, 0.076, "air" if road else "steel")
    g.box(0, 0, h - 0.018, length * 2, 0.115, 0.036, "drift")
    for i in [-1, 1]:
        u = i * length
        g.box(u, 0, h - 0.115, 0.37, 0.346, 0.08, "grey")
        for j in range(2):
            g.box(u, j * 0.168 - 0.084, h - 0.171, 0.37, 0.146, 0.055, "pale" if road else "white_led")
        g.box(u, 0, h - 0.06, 0.379, 0.358, 0.046, "drift")
        if not remote:
            light(
                col,
                "Свет бульвара",
                "AREA",
                g.world(u, 0, h - 0.223),
                525 if road else 163,
                "ebefff" if road else "fff6e6",
                (0.355, 0.319),
                spread=151,
            )
    g.mesh("Опора • двойная консоль", col, 0.005)


def binprop(x, y, dim=1, tall=False):
    g = G((x, y, 0))
    z = 0.775 * dim
    if tall:
        g.box(0, 0, 0.39, 0.325, 0.386, 0.91, "carbon")
        g.box(0, 0, 0.927, 0.353, 0.412, 0.063, "carbon")
        g.box(0, 0, 0.964, 0.351, 0.401, 0.022, "rime")
        for u in [1, -1]:
            g.box(0, 0.169 * u, 0.82, 0.316, 0.097, 0.138, "ink")
            g.box(0, 0.185 * u, 0.735, 0.31, 0.038, 0.027, "steel")
            for j in range(7):
                g.box(j * 0.04 - 0.121, u * 0.194, 0.381, 0.012, 0.007, 0.611, "steel")
    else:
        # hollow rim and black liner
        n = 24
        r = 0.191 * dim
        for i in range(n):
            j = (i + 1) % n

            def pt(t, k, l):
                return (r * k * cos(t * tau / n), r * k * sin(t * tau / n), l * z)

            g.poly([pt(i, 0.94, 0.01), pt(j, 0.94, 0.01), pt(j, 1, 1), pt(i, 1, 1)], "grey", True)
            g.poly([pt(i, 1, 1), pt(j, 1, 1), pt(j, 0.91, 1.015), pt(i, 0.91, 1.015)], "rime")
            g.poly(
                [pt(j, 0.91, 0.77), pt(i, 0.91, 0.77), pt(i, 0.91, 1.015), pt(j, 0.91, 1.015)],
                "black",
                True,
            )
        g.cyl(0, 0, 0.01, 0.78 * z, r * 0.91, "black", 24)
    g.mesh("Урна • " + ("прямоугольная" if tall else "металл"), "07 • Улица / мебель", 0.0034)


def bench(x, y, rot=0, back=True, dusted=0.83):
    g = G((x, y, 0), rot)
    z = 0.463
    L = 1.922
    for i in range(6):
        v = (i - 2.5) * 0.078
        g.box(0, v, z - 0.026, L - 0.04, 0.071, 0.054, "wood" + str(i % 4))
        for end in (-1, 1):
            g.cyl(end * 0.852, v, z - 0.001, z + 0.002, 0.006, "steel", 6)
        # Narrow irregular residue on the slats.
        q = -0.939
        while q < 0.93:
            w = min(U(0.07, 0.52), 0.94 - q)
            if rng.random() < dusted:
                g.box(
                    q + 0.5 * w,
                    v + U(-0.007, 0.007),
                    z + 0.007,
                    w,
                    0.057 + U(-0.018, 0.02),
                    U(0.012, 0.024),
                    "drift",
                )
            q += w + U(0.003, 0.023)
    for end in (-1, 1):
        u = end * (L / 2 - 0.024)
        for s in (-1, 1):
            g.box(u, s * 0.195, 0.21, 0.048, 0.047, 0.499, "carbon", tilt=s * 0.079)
            g.box(u, s * 0.215, 0.03, 0.07, 0.116, 0.012, "steel")
        g.box(u, 0.0, z - 0.025, 0.048, 0.511, 0.057, "steel")
        g.box(u - end * 0.088, 0, z - 0.071, 0.057, 0.47, 0.038, "carbon")
        if back:
            g.box(u, 0.26, 0.69, 0.048, 0.042, 0.564, "carbon", tilt=-0.174)
            for h in [0.735, 0.912]:
                g.rod((u, 0.226, h), (u, 0.284, h + 0.01), 0.011, "metal", 8)
    g.box(0, 0, z - 0.084, L, 0.078, 0.05, "carbon")
    if back:
        g.box(0, 0.262, 0.843, L - 0.072, 0.047, 0.194, "corten", tilt=-0.163)
        g.box(0, 0.265, 0.841, L - 0.08, 0.048, 0.006, "cocoa", tilt=-0.163)
        g.box(0, 0.278, 0.947, L - 0.071, 0.054, 0.018, "drift", tilt=-0.162)
    g.mesh("Скамья • дерево и сталь" if back else "Скамья без спинки", "07 • Улица / мебель", 0.004)


def bar(x, y, rot=0, w=1.038, h=0.82):
    g = G((x, y, 0), rot)
    for s in [-1, 1]:
        g.box(w * 0.5 * s, 0, 0.5 * h - 0.1, 0.052, 0.049, h + 0.2, "carbon")
    g.box(0, 0, h - 0.023, w, 0.048, 0.046, "carbon")
    g.box(0, 0, 0.174, w, 0.049, 0.046, "carbon")
    g.box(0, 0, h + 0.007, w + 0.026, 0.049, 0.015, "rime")
    g.mesh("Рамка • велопарковка", "07 • Улица / мебель", 0.0045)


def uplight(x, y, tgt, lit=True):
    g = G((x, y, 0))
    col = "06 • Освещение / подсветка деревьев"
    g.cyl(0, 0, -0.15, 0.484, 0.048, "steel", 10)
    g.box(0, 0, 0.464, 0.126, 0.063, 0.086, "carbon")
    u = V((tgt[0] - x, tgt[1] - y, 1.76)).normalized()
    b = V((0, 0, 0.503))
    g.rod(b, b + u * 0.18, 0.076, "carbon", 14)
    g.rod(b + u * 0.179, b + u * 0.184, 0.063, "diode" if lit else "silver", 14)
    g.rod(b + u * 0.184, b + u * 0.220, 0.079, "rime", 14, 0.062)
    if lit:
        g.rod(b + u * 0.221, b + u * 0.226, 0.059, "pale", 14)
        light(col, "Локальный свет", "SPOT", g.world(*(b + u * 0.24)), 56, "fff2d1", 0.08, u, 52, 0.8)
    g.mesh("Наземный прожектор", col, 0.0025)


def globe_sign(x, y, z, col, mode, angle=0):
    g = G((x, y, z), angle)
    g.box(0, -0.217, 0, 0.132, 0.48, 0.06, "steel")
    g.rod((-0.081, -0.539, 0), (0.081, -0.539, 0), 0.31, "carbon", 32)
    for s in [1, -1]:
        g.rod(
            (s * 0.082, -0.539, 0),
            (s * 0.089, -0.539, 0),
            0.285,
            mode if mode == "signred" else "bluebox",
            32,
        )
        if mode != "signred":
            m = "sign_bread"
            u0, u1 = 0.039, 0.145
            tex = [(u0, 0.19), (u1, 0.19), (u1, 0.907), (u0, 0.907)]
            g.poly(
                [
                    (s * 0.094, -0.539 - s * 0.181, -0.185),
                    (s * 0.094, -0.539 + s * 0.181, -0.185),
                    (s * 0.094, -0.539 + s * 0.181, 0.185),
                    (s * 0.094, -0.539 - s * 0.181, 0.185),
                ],
                m,
                False,
                tex,
            )
            p = [
                V((s * 0.094, -0.539 + 0.277 * cos(i * tau / 40), 0.277 * sin(i * tau / 40)))
                for i in range(41)
            ]
            g.tube(p, 0.009, "skyblue", 5)
        if mode == "signred":
            g.box(s * 0.091, -0.54, 0, 0.006, 0.24, 0.067, "diode")
            for ang in [-0.758, 0.758]:
                g.box(
                    s * 0.093,
                    -0.629,
                    0.047 * (1 if ang > 0 else -1),
                    0.008,
                    0.158,
                    0.057,
                    "diode",
                    tilt=-ang,
                )
    g.mesh("Консольная вывеска", col, 0.006)


def street():
    mat("white_led", "fff3d3", lit=56)
    mat("signred", "fd1e3b", lit=4.87)
    for i, v in enumerate(["6d5143", "745848", "775747", "684e40"]):
        mat("wood" + str(i), v, 0.62, texnoise=(4, 0.49), depth=(140, 0.0015, 0.45))
    # The disk nearest the camera in A is unlit in the source.
    for i, (x, y) in enumerate(
        [
            (4.18, -28.35),
            (3.68, -16.7),
            (3.69, -41.12),
            (-3.62, -14.65),
            (-6.7, -24.2),
            (-13, -35.4),
            (-20.8, -24.4),
            (-26.7, -15.81),
            (-33.4, -8.45),
            (16.1, -10.16),
            (26.21, -10.29),
            (15.1, -28),
            (24.54, -19.49),
            (11.55, -40.51),
            (6, -56.83),
            (-18, -10.64),
            (30.42, -2.31),
            (-25.81, -6.76),
            (-0.54, -52.08),
        ]
    ):
        disk(x, y, 5.03 if i == 0 else 4.98, on=i not in (0, 5, 8, 17))
    for x, y in [
        (3.93, 7.29),
        (3.89, 23.75),
        (4.403, 47.663),
        (-3.22, 59.22),
        (4.11, 59.39),
        (-16.44, 55.6),
        (15.65, 55.5),
    ]:
        arm(x, y, 0, 4.59)
    for i in range(-2, 4):
        arm(-12.8 + i * 14, -62.9 - 11.2 * i, -0.72, 8.13, True)
    for i in range(8):
        arm(-52 + 14.21 * i, 70.14, 0, 8.39, True)
    for i in range(7):
        arm(-17 - 12 * i, -55 + 12 * i, 0.83, 8.8, True)
    for i in range(5):
        arm(26.7 + 6.12 * i, -44 + 13 * i, -0.43, 8.6, True)
    for i in range(8):
        arm(26.8 * i - 93, -113.4, -0.66, 9.7, True, True)
    # Long approach and public space
    for x, y, rot, back in [
        (8.18, -25.18, -pi / 2, True),
        (7.86, -14.42, -pi / 2, True),
        (12.15, -4.45, 0, False),
        (21.3, -11.59, 0.12, True),
        (26.24, -24.71, 0.15, False),
        (-3.14, -18.66, pi * 0.5, False),
        (-12.12, -18.37, pi * 0.65, True),
        (-7.81, -30.1, 0.21, True),
        (-24.16, -6.6, 0.16, False),
        (12.84, -33.4, pi * 0.66, True),
        (-4.45, 26.0, -pi / 2, True),
        (-4.19, 16.45, pi / 2, True),
        (3.72, 27.85, -pi / 2, False),
        (5.14, 44.97, -pi / 2, True),
        (-5.41, 44.4, pi / 2, True),
        (4.22, 18.61, -pi / 2, True),
        (5.1, 54.28, -pi * 0.86, True),
        (-5.15, 54.38, pi * 0.96, False),
        (-3.54, 62.84, 1.62, True),
        (3.39, 62.7, -1.61, True),
    ]:
        bench(x, y, rot, back, U(0.42, 0.94))
    for x, y, a in [
        (8.43, -30.65, 0),
        (16.7, -21.26, 0),
        (10.32, -8.36, 0),
        (-7.18, -37.18, 0.31),
        (-14.6, -9.04, 1.44),
        (-2.94, 36.66, pi / 2),
        (2.94, 27.36, pi / 2),
        (-3.18, 12.36, pi / 2),
        (3.04, 17.36, pi / 2),
        (-3.13, 51.03, 0),
        (3.51, 51.22, 0),
        (2.97, 38.36, pi / 2),
        (5.02, 58.64, pi / 2),
    ]:
        bar(x, y, a)
    for x, y in [
        (7.17, -11.67),
        (15.56, -18.2),
        (-3.99, -16),
        (13.36, -32.8),
        (-25.13, -9.49),
        (-8.07, 34.2),
        (7.75, 41.71),
        (20.43, -0.58),
        (-4.8, 55.2),
        (3.56, 63.41),
    ]:
        binprop(x, y)
    for x, y in [
        (7.95, 7.41),
        (7.96, 14.88),
        (8.02, 29.24),
        (-8, 12.96),
        (-8, 27.77),
        (-8.0, 40.8),
        (7.98, 47.88),
    ]:
        binprop(x, y, tall=True)
    for x, y, tx, ty, on in [
        (7.84, -29.83, 8.56, -30.41, False),
        (3.05, -28.33, 2.61, -29.94, False),
        (3.27, -17.3, 2.38, -18.35, False),
        (7.84, -21.63, 8.65, -21.31, False),
        (7.91, -17.41, 8.54, -16.91, True),
        (3.13, -13.6, 2.42, -14, True),
        (-3.28, -13.1, -4.14, -14.44, True),
        (-10.4, -12.53, -10.7, -13.1, True),
        (-6.72, -24.59, -6.85, -25.4, False),
        (12.53, -33, 12.7, -34, True),
        (18.9, -14.8, 19.8, -15.1, True),
        (17.0, -25.2, 18.0, -25, True),
    ]:
        uplight(x, y, (tx, ty), on)
    globe_sign(-8.69, 50.32, 3.18, "02 • Магазины", "signred", pi / 2)
    globe_sign(-8.69, 20.28, 3.2, "02 • Магазины", "signred", pi / 2)
    globe_sign(8.69, 41.67, 3.19, "02 • Магазины", "signred", -pi / 2)
    globe_sign(9.35, 0, 3.35, "02 • Магазины", "skyblue", 0)
    status("Street fixtures")
