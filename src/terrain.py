"""Metric height field and three continuous winter surface weights.
The path network was laid out from ground-plane intersections at A, B and C.
Outside the promenade the mesh gets progressively coarser."""

import cv2 as cv, numpy as np
from pathlib import Path

cv.setNumThreads(3)


def axis(points):
    return np.concatenate(
        [
            np.linspace(a, b, n, endpoint=False, dtype=np.float32)
            for (a, n), (b, _) in zip(points, points[1:])
        ]
        + [np.array([points[-1][0]], dtype=np.float32)]
    )


def create():
    rng = np.random.default_rng(7521)
    xv = axis(
        [
            (-390, 18),
            (-88, 35),
            (-38, 96),
            (-14, 70),
            (-8.7, 300),
            (9, 60),
            (14, 92),
            (38, 47),
            (92, 25),
            (390, 0),
        ]
    )
    yv = axis(
        [
            (-450, 22),
            (-156, 49),
            (-70, 90),
            (-42, 392),
            (-15, 310),
            (1, 315),
            (20, 405),
            (50, 60),
            (59, 108),
            (105, 23),
            (260, 0),
        ]
    )
    x, y = np.meshgrid(xv, yv)

    def noisy(ax, bx=0, offset=0):
        if not bx:
            bx = ax
        a = rng.standard_normal((937, 763), np.float32)
        return cv.remap(
            a, (x + offset) / ax + 254, y / bx + 415, cv.INTER_CUBIC, borderMode=cv.BORDER_WRAP
        )

    def sat(a):
        return np.clip(a, 0.0, 1.0)

    def smooth(a):
        t = sat(a)
        return t * t * (3.0 - 2.0 * t)

    def circ(cx, cy, wx, wy):
        return np.sqrt(((x - cx) / wx) ** 2 + ((y - cy) / wy) ** 2)

    def rect(cx, cy, rx, ry):
        a = np.abs(x - cx) - rx
        b = np.abs(y - cy) - ry
        return np.minimum(0, np.maximum(a, b)) + np.sqrt(np.maximum(a, 0) ** 2 + np.maximum(b, 0) ** 2)

    def track(x1, y1, x2, y2, r):
        t = sat(((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / ((x2 - x1) ** 2 + (y2 - y1) ** 2))
        return np.sqrt((x - (x1 + t * (x2 - x1))) ** 2 + (y - (y1 + t * (y2 - y1))) ** 2) - r

    nlong = noisy(3.15)
    n2 = noisy(1.05)
    n3 = noisy(0.45)
    n4 = noisy(0.195)
    n5 = noisy(0.088)
    n6 = noisy(0.05)
    b = 0.095 * n2 + 0.079 * n3 + 0.055 * n4 + 0.038 * n5
    outer = np.minimum.reduce(
        [
            track(5.5, -70, 5.6, -6, 1.53),
            track(5.6, -6, 5.5, 69, 1.69),
            track(-6.6, -3.2, -6.25, 73, 1.80),
            track(-57.5, -2.89, 35.3, -2.9, 2.35),
            track(-7.1, -2.6, -45.4, 37, 2.48),
            track(32.8, -3.1, 60.2, 51, 2.35),
            track(11, -52, 32, -4, 2.25),
            track(11, -52, -51, 16, 1.84),
            track(-43, -43, 43, -43, 1.34),
            track(0, -3, 0, 92, 2.53),
        ]
    )
    # Clear all the shopfronts and pedestrian approaches.
    for shape in [
        rect(0, 25.3, 9, 26),
        rect(0, -1.2, 35, 2.47),
        rect(0, 53.1, 29, 3.15),
        rect(0.2, -7.7, 7.5, 3.39),
        rect(3, 83, 62, 12),
    ]:
        outer = np.minimum(outer, shape)
    street = np.minimum.reduce(
        [
            track(42, -91, -11, -61, 7.3),
            track(-11, -61, -120, 40, 7.6),
            rect(1, 79, 82, 7.5),
            rect(0, -106, 80, 5.4),
        ]
    )
    outer = np.minimum(outer, street)
    foot = outer + b
    snow = smooth((foot + 0.26) / 0.54)
    crest = np.exp(-(((foot - 0.39) / 0.416) ** 2))
    far = smooth((np.maximum(np.abs(x) - 30, abs(y - 7) - 57)) / 35)
    height = (
        0.008
        + 0.003 * n5
        + 0.003 * n6
        + snow * (0.178 + 0.023 * nlong + 0.02 * n2 + 0.019 * n3 + 0.011 * n4 + 0.006 * n5)
    )
    height += crest * (0.201 + 0.033 * n2 + 0.046 * n3 + 0.029 * n4 + 0.019 * n5)
    # Snow kicked up to the sides of ploughed walks.
    height += (1 - snow) * (0.006 * n4 + 0.004 * n3 + 0.003 * n2 + 0.009)
    height += np.maximum(0, n4 - 0.62) * 0.061 * np.exp(-(((foot + 0.09) / 0.51) ** 2))
    mask = sat(0.52 + 0.21 * n2 + 0.094 * n3 + 0.12 * n4 + 0.081 * nlong)
    attr0 = sat((1 - snow) * (0.65 + mask * 0.33))
    attr1 = 0 * x

    def added(cx, cy, dx, dy, h, rough=0.08):
        nonlocal height
        m = smooth(1.05 - np.maximum(0, circ(cx, cy, dx, dy) + b * 0.45) ** 1.95)
        height += m * (h + rough * n3 + rough * 0.5 * n4 + 0.016 * n5)

    # Snow banks framing the green tree boards and the central planting beds.
    for n in [
        (-2.88, 1.7, 1.47, 2.6, 0.44),
        (-1.93, -0.86, 1.18, 1.32, 0.24),
        (2.91, 2.84, 1.19, 2.34, 0.362),
        (3.43, 3.61, 1.12, 2.11, 0.19),
        (1.8, 1.2, 0.93, 1.76, 0.13),
        (6.1, -11.4, 0.85, 1.32, 0.36),
        (10.4, -17.7, 1.68, 1.2, 0.3),
        (9.25, -25, 1.62, 2.45, 0.26),
        (-5.22, -8.3, 1.8, 1.45, 0.28),
        (4.7, 6.8, 1.1, 2.05, 0.19),
        (-6, 15, 1.2, 1.6, 0.27),
        (2.9, 47, 1.4, 3.4, 0.26),
        (-2, 51, 1.65, 2.4, 0.33),
        (4.7, 63, 3, 5, 0.58),
        (-5.3, 62, 5, 7, 0.57),
    ]:
        added(*n)
    for sign in [-1, 1]:
        for X, Y, R, D, H in [
            (3.35, 11.45, 1.08, 7.4, 0.243),
            (3.24, 30.5, 0.85, 6.2, 0.186),
            (3.5, 41, 0.79, 3.51, 0.155),
        ]:
            m = rect(X * sign, Y, R - 0.42, D - 0.24) + b
            h = (1 - smooth((m + 0.11) / 0.81)) * (
                H + 0.026 * n2 + 0.044 * n3 + 0.025 * n4 + 0.016 * n5
            ) + 0.14 * np.exp(-(((m - 0.18) / 0.38) ** 2))
            height += h
            attr0 *= smooth((m + 0.28) / 0.72)
    # Reduced snow cover near gritty paving and the exposed light/dark stone cross bands.
    cross = sat(
        np.maximum.reduce(
            [
                smooth((3.3 - abs(y + 3.35)) / 1.75),
                smooth((3.82 - abs(y - 44.2)) / 2.02),
                smooth((4.8 - abs(y - 52)) / 3.5),
                smooth((2.51 - abs(y - 23.5)) / 1.2),
            ]
        )
    )
    band = (
        (abs(y + 3.5) < 0.69)
        | (abs(y - 44.25) < 0.73)
        | (abs(y - 51) < 0.72)
        | (abs(x - 2.25) < 0.61)
        | (abs(x + 1.35) < 0.88)
        | (abs(x) - 7.86 > 0.05)
    )
    axial = sat(1 - abs(x) / 10)
    frontage = (
        smooth((abs(x) - 7.46) / 0.63)
        * smooth((8.95 - abs(x)) / 0.4)
        * smooth((y - 0.3) / 0.45)
        * smooth((51.1 - y) / 0.7)
    )
    around = smooth((y + 1) / 1) * smooth((52 - y) / 2) * smooth((7 - abs(x)) / 2)
    attr1 = sat(
        (
            cross * (0.34 + 0.72 * axial)
            + frontage * 0.74
            + around * 0.255
            + (0.11 * n2 + 0.08 * n3 + 0.07 * nlong)
            - 0.02
        )
        * smooth((0.23 - (height - 0.03)) / 0.17)
        * (1 - snow)
    )
    attr1 = np.maximum(attr1, 0.51 * smooth((-street + 2) / 3))
    attr0 = sat(attr0 + smooth((1.83 - abs(x - 5.55)) / 0.67) * smooth((-6 - y) / 3) * 0.38)
    attr0 *= smooth((0.3 - height) / 0.23)
    attr2 = np.where(band, 0.14, 0.62).astype("f")
    # The outer step, slightly higher than the public sidewalk.
    height = np.maximum(0.002, height) * (1 - 0.76 * frontage)
    height += 0.11 * smooth((y - 58) / 32)
    # Smoothly fade relief beyond the footage, with coarser patches of snow.
    height = (height + far * 0.055 * nlong).clip(0.001, 1.35)
    for cy in [68.4, 86.6, -56]:
        height += (
            np.exp(-(((y - cy + b) / 1.05) ** 2))
            * (0.38 + n2 * 0.058 + nlong * 0.105 + n4 * 0.038)
            * (1 - smooth((3 - abs(x)) / 2))
        )
    # rounded-down footprints just below the level of loose snow
    im = cv.imread("assets/traces.png")[:, :, 2].astype("f") / 255.0
    sampled = cv.remap(
        im, (x + 0.04 * n2) * 256, (-y + 0.036 * n2) * 256, cv.INTER_LINEAR, borderMode=cv.BORDER_WRAP
    )
    height += 0.085 * smooth((2.33 - circ(0.656, -0.767, 1, 1)) / 0.76) * (1 + 0.5 * n4)
    height += attr0 * ((sampled - 0.72) * 0.033 + n6 * 0.002)
    # Two narrow pairs of wheel grooves, visible along the approach.
    ds = abs(x - 5.706 - 0.0021 * (y + 26) - 0.045 * np.sin(y * 0.37) - 0.007 * n2)
    trench = np.exp(-(((ds - 0.263) / 0.056) ** 2)) * smooth((-y - 3) / 3) * smooth((y + 56) / 12)
    height -= 0.013 * trench
    attr1 = sat(attr1 + 0.57 * trench)
    attr0 = sat(attr0 + 0.32 * trench)
    for cx, cy in [
        (5.14, 44.97),
        (-5.41, 44.4),
        (8.18, -25.18),
        (7.86, -14.42),
        (4.22, 18.61),
        (3.72, 27.85),
        (-4.19, 16.45),
        (-4.45, 26.0),
    ]:
        height *= 1 - 0.727 * smooth(1.08 - np.maximum(0, rect(cx, cy, 0.4, 0.986) + b * 0.426) / 0.417)
    height += 0.003 * n6 * attr0
    # Shop windows meet the swept paving. The roof drip line forms a light edge.
    sill = (
        smooth((abs(x) - 8.0) / 0.61)
        * smooth((9.4 - abs(x)) / 0.45)
        * smooth((y + 0.34) / 0.28)
        * smooth((51.25 - y) / 0.35)
    )
    height = height * (1 - 0.93 * sill) + sill * (0.006 + 0.004 * n6)
    height = np.maximum(0.001, height)
    attr1 = sat(attr1 + sill * 0.16)
    attr0 = sat(attr0 - 0.52 * trench)
    print("field", height.shape, np.percentile(height, [0, 10, 50, 90, 100]))
    assert np.isfinite(height).all()
    np.savez(
        "assets/ground.npz",
        x=xv,
        y=yv,
        z=height.astype("f"),
        surface=np.stack([attr0, attr1, attr2], axis=-1).astype("f"),
    )
    out = np.dstack([np.minimum(height * 1.88, 1), attr0, attr1])
    cv.imwrite("work/height.png", np.clip(out[::-1] * 255, 0, 255).astype("uint8"))


if __name__ == "__main__":
    create()
