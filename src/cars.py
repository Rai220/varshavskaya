"""Small fleet for the two parking lanes, modelled here for the scene.
Local front is -Y. Bodies are shared instances, with separate profile families."""

from core import *
from street import ground

rnd = random.Random(87)
pick = rnd.choice
U = rnd.uniform


def material():
    for i, shade in enumerate(
        [
            "1f242b",
            "383e49",
            "adaaa7",
            "e6e7e6",
            "4f5962",
            "ece9de",
            "38383a",
            "64272c",
            "f2b91e",
            "d2d1d0",
            "262f40",
            "998369",
            "4b5358",
        ]
    ):
        m = mat(f"paint{i}", shade, 0.26, 0.53)
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        val(b.inputs["Coat Weight"], 0.5)
        val(b.inputs["Coat Roughness"], 0.112)
    mat("wind", "1d2937", 0.164, 0.44, spec=0.66)
    mat("tread", "121316", 0.72)
    mat("redtail", "a20e18", 0.27, 0.31, lit=0.63)
    mat("darkplate", "515968", 0.24, 0.83)
    mat("lenses", "bcd2d7", 0.23, 0.67, lit=0.16)
    mat("lightred", "ef3318", 0.22, 0.34, lit=5.72)


def contour(z, f, r, w, c, dymax=0.5):
    # counterclockwise outline with soft quartic transitions
    c = min(c, w * 0.86, (r - f) * 0.36)
    vs = []
    for k, (x, y) in enumerate([(w - c, f + c), (w - c, r - c), (-w + c, r - c), (-w + c, f + c)]):
        for j in range(5):
            a = pi * ((k - 1) + j * 0.25) / 2
            vs.append((x + c * cos(a), y + c * sin(a), z))
    return vs


def loft(g, rows, m, smooth=True, top=True, cap=False):
    last = None
    for i, line in enumerate(rows):
        ring = contour(*line)
        idx = len(g.v)
        g.v.extend(ring)
        N = len(ring)
        if last is not None:
            for j in range(N):
                k = (j + 1) % N
                g.f((last + j, last + k, idx + k, idx + j), m, smooth)
        elif cap:
            g.f(tuple(range(idx + N - 1, idx - 1, -1)), m)
        last = idx
    if top:
        g.f(tuple(range(idx, idx + N)), m)


def tyre(g, x, y, z, r, sign):
    def ax(off):
        return (x + off * sign, y, z)

    g.rod(ax(-0.138), ax(0.099), r, "tread", 20)
    g.rod(ax(0.097), ax(0.114), r * 0.927, "rubber", 20, r2=r * 0.849)
    g.rod(ax(0.111), ax(0.118), r * 0.689, "air", 20)
    g.rod(ax(0.119), ax(0.121), r * 0.575, "darkplate", 20)
    g.rod(ax(0.122), ax(0.138), r * 0.16, "aluminium", 10)
    for a in range(7):
        u = a * tau / 7
        g.rod(
            ax(0.123),
            (x + 0.121 * sign, y + 0.604 * r * cos(u), z + 0.604 * r * sin(u)),
            0.024,
            "silver",
            5,
            0.014,
            False,
        )


def model(kind, paint, snow, col, on=False):
    g = G()
    big = kind in ("SUV", "van", "box")
    tint = "paint" + str(paint)
    extra = 0.075 if big else 0
    wf = 0.956 if big else 0.904
    fw = -2.338 if big else -2.25
    bw = {"SUV": 2.248, "van": 2.46, "box": 2.73, "sedan": 2.286, "city": 1.828}[kind]
    apex = {"SUV": 1.716, "sedan": 1.457, "city": 1.49, "van": 2.21, "box": 2.31}[kind]
    belt = 0.967 + extra
    loft(
        g,
        [
            (0.18, fw + 0.187, bw - 0.173, wf - 0.10, 0.296),
            (0.255, fw + 0.021, bw - 0.033, wf - 0.049, 0.358),
            (0.416, fw, bw, wf - 0.013, 0.395),
            (0.66 + extra, fw + 0.046, bw - 0.026, wf, 0.471),
            (0.818 + extra, fw + 0.19, bw - 0.064, wf - 0.018, 0.484),
            (0.839 + extra, fw + 0.23, bw - 0.119, wf - 0.038, 0.36),
            (belt, fw + 0.905, bw - 0.242, wf - 0.091, 0.25),
        ],
        tint,
        True,
        cap=True,
    )
    for sg in (-1, 1):
        for yy in (fw + 0.94, bw - (0.61 if kind == "city" else 0.98)):
            x = wf * sg
            r = 0.356 if big else 0.32
            tyre(g, x * 0.909, yy, r - 0.009, r, sg)
            pts = [
                (
                    (wf + 0.004) * sg,
                    yy + cos(j * pi / 16) * (r + 0.043),
                    r - 0.01 + sin(j * pi / 16) * (r + 0.049),
                )
                for j in range(17)
            ]
            g.tube(pts, 0.027, "rubber" if big else tint, 5)
        g.box(sg * wf, -0.05, 0.38, 0.048, 1.933, 0.064, "carbon")
    fb = fw + (0.45 if kind in ("van", "box") else 0.987)
    rb = bw - (0.119 if kind in ("SUV", "van", "city", "box") else 0.606)
    ft = fb + (0.705 if kind not in ("van", "box") else 0.498)
    rt = rb - (0.742 if kind == "sedan" else 0.2)
    if kind == "box":
        rb = 0.08
        rt = -0.036
    winbase = wf - 0.062
    capw = wf - (0.128 if kind in ("van", "box") else 0.213)
    loft(
        g,
        [
            (belt - 0.075, fb - 0.066, rb + 0.069, winbase, 0.197),
            (belt + 0.026, fb, rb, winbase, 0.211),
            (apex - 0.112, ft, rt, capw, 0.173),
            (apex - 0.035, ft + 0.16, rt - 0.12, capw - 0.03, 0.211),
        ],
        "wind",
        True,
    )
    loft(
        g,
        [
            (apex - 0.093, ft - 0.022, rt + 0.015, capw + 0.024, 0.246),
            (apex - 0.023, ft + 0.089, rt - 0.104, capw - 0.017, 0.214),
            (apex, ft + 0.23, rt - 0.16, capw - 0.157, 0.128),
        ],
        tint,
        True,
    )
    for s in [-1, 1]:
        for a, b, ra, m in [
            (fb + 0.19, ft + 0.143, 0.054, tint),
            ((fb + rb) * 0.5, (ft + rt) * 0.5, 0.06, "black"),
            (rb - 0.21, rt - 0.16, 0.097, tint),
        ]:
            g.rod((winbase * s, a, belt - 0.062), (capw * s, b, apex - 0.054), ra, m, 8)
        g.box(
            (winbase + 0.003) * s, 0.5 * (fb + rb), belt - 0.003, 0.029, rb - fb - 0.32, 0.032, "silver"
        )
        for v in [-0.22, min(1.054, rb - 0.23)]:
            if v >= rb:
                continue
            g.box((wf - 0.017) * s, v, 0.852 + extra, 0.027, 0.17, 0.029, "air")
            g.rod(
                ((wf - 0.04) * s, v + 0.162, 0.792 + extra),
                ((wf - 0.045) * s, v + 0.135, 0.456),
                0.007,
                "dark",
                4,
            )
        g.rod(
            ((winbase - 0.065) * s, fb + 0.286, belt - 0.006),
            ((wf + 0.051) * s, fb + 0.31, belt + 0.035),
            0.037,
            "rubber",
            6,
        )
        g.orb((wf + 0.072) * s, fb + 0.203, belt + 0.069, (0.134, 0.077, 0.073), tint, 10, 6)
        g.orb((wf + 0.072) * s, fb + 0.256, belt + 0.073, (0.105, 0.021, 0.05), "silver", 9, 5)
        g.orb(
            s * 0.579,
            fw + 0.116,
            0.695 + extra,
            (0.237, 0.097, 0.093),
            "diode" if on else "lenses",
            12,
            6,
        )
        g.orb(
            s * 0.585,
            bw - 0.074,
            0.736 + extra,
            (0.197, 0.09, 0.081),
            "lightred" if on else "redtail",
            12,
            5,
        )
        g.box(s * 0.57, fw + 0.074, 0.402, 0.143, 0.09, 0.049, "air")
    g.box(0, fw + 0.04, 0.563 + extra, 0.767, 0.086, 0.245, "black")
    g.box(0, fw + 0.07, 0.681 + extra, 0.78, 0.093, 0.014, "silver")
    for i in range(5):
        g.box(0, fw - 0.008, 0.461 + extra + i * 0.045, 0.731, 0.017, 0.013, "steel")
    for k in [-1, 1]:
        y = fw - 0.032 if k < 0 else bw + 0.003
        g.box(0, y, 0.464, 0.519, 0.019, 0.11, "stone")
        g.box(0, y + k * 0.011, 0.463, 0.343, 0.005, 0.036, "grey")
    if kind == "box":
        g.box(0, 1.404, 1.661, 2.09, 2.66, 2.28, "ribbon")
        for s in [-1, 1]:
            g.box(1.043 * s, 1.404, 1.672, 0.016, 2.56, 2.16, "ceramic")
            for h in [0.58, 2.773]:
                g.box(1.055 * s, 1.4, h, 0.034, 2.674, 0.054, "aluminium")
            g.box(0.54 * s, 2.757, 1.69, 0.032, 0.026, 2, "air")
    if snow > 0.0:
        depth = U(0.018, 0.066) * snow
        loft(
            g,
            [
                (apex - 0.029, ft + 0.054, rt - 0.093, capw + 0.011, 0.22),
                (apex + depth, ft + 0.12, rt - 0.154, capw - 0.013, 0.21),
                (apex + depth + 0.019, ft + 0.242, rt - 0.239, capw - 0.186, 0.25),
            ],
            "drift",
            True,
        )
        # Slushy bonnet and ice at the base of the windscreen
        g.orb(0, fw + 0.69, 0.865 + extra, (0.688, 0.381, 0.078 * snow), "rime", 12, 6)
        for j in range(13):
            x = U(-0.77, 0.77)
            g.orb(
                x,
                fb + 0.045 - U(0, 0.041),
                belt + 0.036,
                (U(0.04, 0.145), 0.084, U(0.022, 0.074) * snow),
                "rime",
                7,
                4,
            )
        if snow > 0.72:
            for s in [-1, 1]:
                g.rod(
                    ((winbase - 0.114) * s, fb + 0.097, belt + 0.048),
                    ((capw - 0.065) * s, ft + 0.108, apex - 0.043),
                    0.052,
                    "drift",
                    6,
                )
            if kind not in ("van", "box"):
                g.orb(0, rb + 0.069, belt + 0.038, (0.622, 0.116, 0.087), "rime", 12, 5)
    if kind == "SUV":
        for s in [-1, 1]:
            g.rod(
                (s * 0.612, ft + 0.294, apex + 0.057),
                (s * 0.612, rt - 0.146, apex + 0.057),
                0.024,
                "steel",
            )
    return g.mesh("Автомобиль • " + kind, col)


def parking():
    material()
    c = group("09 • Парковка")
    instances = {}

    def car(x, y, yaw, kind=None, color=None, lit=False):
        k = kind or pick(["sedan", "sedan", "SUV", "SUV", "city", "sedan", "SUV", "van", "city"])
        paint = color if color is not None else pick([0, 1, 2, 3, 4, 5, 5, 2, 1, 6, 7, 10, 11, 12])
        s = pick([0.46, 0.88, 1.0, 0]) if kind not in ("van", "box") else 0.32
        key = (k, paint, round(s), lit)
        if key in instances:
            o = addobj("Автомобиль • " + k, instances[key], c)
        else:
            o = model(k, paint, s, c, lit)
            instances[key] = o.data
        z = min(ground(x, y), 0.24)
        o.location = (x, y, z - 0.042)
        o.rotation_euler.z = yaw
        a = U(0.964, 1.061)
        o.scale = (a, a, a * U(0.964, 1.04))
        if lit:
            for side in [-1, 1]:
                px = x + 2.23 * sin(yaw) + side * 0.595 * cos(yaw)
                py = y - 2.23 * cos(yaw) + side * 0.595 * sin(yaw)
                light(
                    c,
                    "Фары",
                    "SPOT",
                    (px, py, 0.747),
                    63,
                    "e6edff",
                    0.098,
                    (sin(yaw), -cos(yaw), -0.216),
                    62,
                    0.7,
                )

    # Taxis out front and visitor parking along the block.
    for i in range(20):
        if i in (9, 10, 14):
            continue
        x = -27.3 + i * 2.92
        car(x, 87.8 + U(-0.35, 0.35), pick([0, pi]) + U(-0.065, 0.066))
    for x, k, p in [
        (-20.5, "SUV", 5),
        (-15.22, "sedan", 8),
        (-10.14, "sedan", 0),
        (-4.63, "box", 5),
        (1.38, "city", 6),
        (6.4, "SUV", 10),
        (13.1, "sedan", 4),
        (18.25, "sedan", 1),
        (23.4, "city", 5),
        (28.67, "sedan", 3),
    ]:
        car(x, 83.08 + U(-0.35, 0.33), pi / 2 + U(-0.056, 0.051), k, p)
    # Keep the shared street clear at the south crossing.
    for j in [-10, -8, -7, -6, -5, -4, -3, -2, -1, 3, 4, 5, 6, 7, 8]:
        car(
            j * 4.82 + U(-0.11, 0.11),
            73.18 + U(-0.27, 0.27),
            pi / 2 + U(-0.023, 0.023),
            "city" if j % 3 else "sedan",
        )
    # Diagonal forecourt and the other side of the road
    phi = atan2(19.77, -18.52)
    for j in range(-3, 13):
        if j in [4, 6, 11]:
            continue
        u = 2.81 * j + 1.52
        car(
            -25.7 + cos(phi) * u + sin(phi) * 7.32,
            -86.25 + sin(phi) * u - cos(phi) * 7.32,
            phi + pick([0, pi]) + U(-0.041, 0.041),
            lit=j in (0, 8),
        )
    for j in range(-3, 15):
        u = j * 2.95
        if j in [6, 9, 14]:
            continue
        car(
            -25.7 + cos(phi) * u + sin(phi) * 13.41,
            -86.25 + sin(phi) * u - cos(phi) * 13.41,
            phi + pick([0, pi]) + U(-0.05, 0.05),
            "SUV" if j % 2 else "sedan",
        )
    car(-34.1, -68.45, 0.849, "van", 3)
    car(-36.3, -37.05, phi - pi / 2, "SUV", 6, True)
    car(-20.3, -54.8, phi + pi / 2, "sedan", 8, True)
    for k in range(13):
        x = 36.2 + 2.574 * k
        y = -33.3 + 5.39 * k
        car(x, y, -0.456 + pick([0, pi]), "SUV" if k % 2 else "city")
    for k in range(22):
        car(
            -54 + k * 4.96,
            -110 + U(-0.9, 0.9),
            pi / 2,
            "city" if k % 3 else "sedan",
            lit=k in (7, 12, 17),
        )
    status("Parking • %s shared meshes" % len(instances))
