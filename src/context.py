"""At the outer boundary the films show dark industrial buildings,
a roadside fence, snowy parking lanes and other distant city lights."""

from core import *
from street import ground

rnd = random.Random(256)
U = rnd.uniform
pick = rnd.choice


def hall(name, x, y, ang, w, d, h, lit=0.14, style=0):
    c = "10 • Окружение / производственные корпуса"
    g = G((x, y, 0), ang)
    shade = ["shed", "shed1", "shed2", "shed3"][style % 4]
    g.box(w * 0.5, d * 0.5, h * 0.49, w, d, h * 1.02, shade)
    g.box(w * 0.5, d * 0.5, h - 0.082, w + 0.2, d + 0.2, 0.31, "steel")
    g.box(w * 0.5, d * 0.5, h + 0.125, w + 0.32, d + 0.32, 0.13, "rime")
    for i in range(int(w / 14)):
        x = i * 14 + U(2, 9)
        g.box(x, d * 0.355, h + 0.52, 2.86, 2.32, 1.37, shade)
        g.cyl(x + 0.94, d * 0.355, h + 0.98, h + 1.96, 0.242, "steel", 8)
        g.box(x, d * 0.355, h + 1.196, 3.06, 2.57, 0.12, "drift")
    for i in range(round(w / 2.53)):
        x = (i + 0.5) * w / round(w / 2.53)
        if style != 2:
            g.box(x, -0.052, 0.46 * h, 0.054, 0.126, h * 0.925, "grey")
        if i % 11 == 3:
            g.box(x, -0.085, 1.874, 2.49, 0.147, 3.81, "grey")
            for j in range(8):
                g.box(x, -0.16, 0.266 + j * 0.414, 2.422, 0.025, 0.06, "steel")
            if rnd.random() < 0.73:
                g.box(x, -0.235, 4.482, 1.11, 0.252, 0.155, "skyblue")
                light(c, "Складской свет", "AREA", g.world(x, -0.645, 4.321), 125, "c1ecff", 0.67)
        if style == 1 and i % 6 < 2:
            continue
        for k in range(int((h - 3.68) / 3.1)):
            z = h - 1.75 - k * 3.11
            m = (
                pick(["skyblue", "dimlit", "turquoise", "haze"])
                if rnd.random() < lit
                else pick(["dark", "wind", "steel", "dark"])
            )
            g.box(x, -0.096, z, 1.88, 0.14, 1.46, "dark")
            for j in [-1, 1]:
                g.box(x + j * 0.438, -0.191, z, 0.826, 0.061, 1.291, m)
            g.box(x, -0.229, z + 0.23, 1.798, 0.04, 0.034, "air")
    for x in np.arange(2, w - 2, 12):
        g.box(x, -0.262, h - 0.866, 0.344, 0.418, 0.232, "skyblue" if rnd.random() < lit else "recess")
        g.cyl(x - 0.44, -0.18, 0.3, h - 0.14, 0.096, "air", 9)
    g.mesh(name, c)


def fence(a, b, kind=0):
    c = "10 • Окружение / ограждения"
    h = 2.482 if kind else 2.158
    w = hypot(b[0] - a[0], b[1] - a[1])
    g = G((*a, 0), atan2(b[1] - a[1], b[0] - a[0]))
    n = round(w / 2.7)
    for k in range(n):
        l = k * w / n
        r = (k + 1) * w / n
        cx = (l + r) / 2
        if kind == 2:
            for z in [0.46, 0.82, 1.91, 2.386]:
                g.box(cx, 0, z, r - l, 0.035, 0.031, "air")
            for i in range(14):
                g.cyl(l + (r - l) * i / 14, 0, 0.1, h, 0.011, "grey", 5)
        else:
            m = "aluminium" if kind == 0 else "ceramic"
            g.box(cx, 0, h * 0.5, r - l - 0.025, 0.11, h, m)
            if kind:
                g.box(cx, -0.058, h - 0.32, r - l, 0.01, 0.138, "wall")
                if k % 5 == 0:
                    g.box(cx, -0.065, h * 0.58, 1.02, 0.023, 0.425, "salmon")
                else:
                    for i in range(3):
                        g.box(cx, -0.065, h * 0.61 - i * 0.142, U(0.795, 2.06), 0.016, 0.045, "mute")
            else:
                for i in range(15):
                    g.box(l + i * (r - l) / 15, -0.061, h * 0.515, 0.027, 0.054, h * 0.968, "grey")
            g.box(cx, 0.01, h + 0.038, r - l, 0.187, 0.078, "rime")
        g.cyl(l, -0.074, 0, h + 0.117, 0.041, "grey", 6)
    g.mesh("Граница улицы", c)


def crossing(x, y, angle):
    c = "10 • Окружение / указатели"
    g = G((x, y, 0), angle)
    g.cyl(0, 0, 0.01, 3.644, 0.049, "metal", 10)
    g.box(0, -0.077, 3.108, 0.85, 0.05, 0.85, "acid")
    for side in [-1, 1]:
        y = -0.077 + side * 0.04
        g.box(0, y, 3.108, 0.712, 0.02, 0.712, "cobalt")
        g.poly(
            [
                (-0.316, y + 0.013 * side, 2.864),
                (0.316, y + 0.013 * side, 2.864),
                (0, y + 0.013 * side, 3.387),
            ],
            "ribbon",
        )
        a = y + 0.023 * side
        g.orb(-0.021, a, 3.218, 0.035, "black", 8, 5)
        for (ax, z), (bx, v) in [
            ((-0.021, 3.177), (0.038, 3.047)),
            ((0.023, 3.075), (-0.095, 2.929)),
            ((0.023, 3.075), (0.114, 2.929)),
            ((-0.014, 3.136), (-0.103, 3.061)),
            ((-0.012, 3.144), (0.116, 3.087)),
        ]:
            g.rod((ax, a, z), (bx, a, v), 0.018, "ink", 6)
        for j in range(5):
            g.box((j - 2) * 0.089, a, 2.903, 0.065, 0.013, 0.021, "black")
    g.mesh("Пешеходный переход", c)


def outskirts():
    mat("shed", "50515b", 0.79, texnoise=(0.79, 0.25))
    mat("shed1", "755851", 0.75, texnoise=(1.72, 0.31))
    mat("shed2", "555357", 0.79, texnoise=(0.4, 0.28))
    mat("shed3", "504a49", 0.68, texnoise=(0.6, 0.3))
    mat("haze", "ffe1a4", 0.58, lit=0.52)
    mat("turquoise", "90fded", 0.54, lit=1.66)
    mat("salmon", "c96c5e", 0.84)
    mat("acid", "c7d145", 0.46, 0.14, lit=0.16)
    mat("cobalt", "27519d", 0.44, 0.28, lit=0.08)
    for a in [
        ("Депо", -66, -112, 2.098, 83, 18, 8.93, 0.095, 1),
        ("Мастерские", -54, -178, 1.705, 68, 18, 11.83, 0.14, 0),
        ("Сервис", -78.6, -82.3, 2.132, 54, 14, 10.1, 0.11, 2),
        ("Производственный корпус", -89, -64, 1.799, 63, 25, 7.42, 0.08, 3),
        ("Склад", -83, -9, 0.45, 37, 14, 8.23, 0.17, 2),
        ("Цех", -68, -112, 2.12, 24, 12, 12.31, 0.11, 2),
        ("Комбинат", 71, 10, -2.01, 81, 21, 9.1, 0.064, 3),
        ("Офисы", 100, 65, -2.015, 102, 35, 14.8, 0.07, 2),
        ("Склад", 62, -56, -1.947, 41, 19, 7.13, 0.041, 1),
        ("Гараж", -24, -107, -3.04, 24, 15, 6.6, 0.093, 2),
        ("Комплекс", -122, 12, 0.12, 42, 32, 10.4, 0.17, 0),
        ("Спорт", -62, 151, -0.13, 30, 27, 14.4, 0.15, 1),
        ("Квартал", 156, -142, pi, 92, 35, 21, 0.13, 3),
        ("Окраина", 10, -232, pi, 77, 24, 12, 0.03, 0),
    ]:
        hall(*a)
    for i in range(39):
        a = i * tau / 39
        dist = U(226, 319)
        x = dist * cos(a)
        y = dist * sin(a)
        if y < -120 and x > -50 and x < 129:
            continue
        hall("Горизонт", x, y, a - pi * 0.5, U(21, 54), U(15, 26), U(12, 26), 0.095, i % 4)
    for a, b, k in [
        ((52.1, 6.68), (22.3, -56), 1),
        ((-42, -114), (-71, -64), 2),
        ((-22.0, -102.5), (-55, -62.6), 0),
        ((-57.01, -61.91), (-98, -20), 0),
        ((-42, -54), (-76, -15), 2),
        ((51, -96), (24, -94), 2),
        ((-70, 65), (-41, 71), 1),
    ]:
        fence(a, b, k)
    for x, y, rot in [
        (-10.65, -56.5, 0.9),
        (-33.42, -42.9, 2.34),
        (4.54, -55.71, 0.76),
        (4.45, 88, 0.0),
        (-5.7, 70.88, 0.14),
        (-28.6, 69.43, -0.13),
        (-45.4, -37.6, 2.314),
    ]:
        crossing(x, y, rot)
    # Low kerbs, utility cabinets and traffic island
    col = "10 • Окружение / указатели"
    for x, y, a in [
        (-12, -24, 0.35),
        (21.5, -23.7, -0.36),
        (-7.92, -47, 0.5),
        (-30, -38, 0.67),
        (51, 68, 0),
    ]:
        box = G((x, y, 0), a)
        for u in [-0.37, 0.37]:
            box.box(u, 0, 0.57, 0.718, 0.64, 1.173, "air")
            box.box(u, 0.0, 1.18, 0.759, 0.658, 0.078, "rime")
            box.box(u, -0.329, 0.57, 0.641, 0.036, 0.992, "ceramic")
            for j in range(4):
                box.box(u, -0.353, 0.985 - j * 0.027, 0.422, 0.011, 0.009, "grey")
            box.box(u + 0.212, -0.356, 0.57, 0.025, 0.034, 0.09, "steel")
        box.mesh("Распределительный шкаф", col, 0.01)
    status("Street perimeter")
