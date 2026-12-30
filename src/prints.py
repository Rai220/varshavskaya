"""Detail maps for the compacted layer on top of the larger snow field.
All dimensions below are in centimetres or pixels per metre."""

import cv2 as cv, numpy as np, random, math

r = random.Random(63139)
U = r.uniform
P = 256


def shoe(variant):
    a = np.zeros((99, 57), np.uint8)
    poly = np.array(
        [
            [21, 9],
            [30, 8],
            [36, 10],
            [41, 16],
            [43, 23],
            [42, 34],
            [38, 47],
            [37, 58],
            [38, 65],
            [39, 79],
            [34, 85],
            [23, 86],
            [18, 84],
            [15, 80],
            [14, 72],
            [15, 55],
            [12, 45],
            [11, 32],
            [13, 18],
        ],
        np.int32,
    )
    cv.fillPoly(a, [poly], 208)
    cv.polylines(a, [poly], True, 242, 1)
    b = a.copy()
    if variant == 0:
        for y in [17, 23, 28, 35, 41, 49, 61, 67, 73, 79]:
            cv.line(b, (11, y), (27, y + 2), 113, 2)
            cv.line(b, (28, y + 2), (43, y), 116, 2)
        cv.line(b, (26, 11), (27, 81), 152, 2)
    elif variant == 1:
        for y in range(18, 83, 9):
            for x in range(16, 44, 8):
                cv.rectangle(b, (x, y), (x + 3, y + 4), 97, -1)
            cv.line(b, (9, y - 2), (44, y - 2), 134, 1)
        cv.ellipse(b, (28, 30), (7, 11), 0, 0, 360, 175, -1)
    elif variant == 2:
        for x in (19, 24, 31, 35):
            cv.line(b, (x, 15), (x - 1, 82), 122, 2)
        cv.ellipse(b, (27, 23), (8, 10), 0, 0, 360, 108, -1)
    else:
        for y in range(16, 81, 6):
            cv.line(b, (14, y), (42, y - 4), 98, 2)
    cv.ellipse(b, (37, 54), (14, 7), -18, 0, 360, 33, -1)
    cv.line(b, (15, 61), (40, 60), 47, 2)
    b[a == 0] = 0
    return b.astype(np.float32) / 255.0


def make():
    im = cv.imread("assets/traces.png").astype("f") / 255
    h, w = im.shape[:2]
    stamps = [shoe(i) for i in range(4)]
    weight = np.zeros((h + 240, w + 240), np.float32)
    random = np.random.default_rng(421)

    def stamp(x, y, ang, foot, scale, m, variant):
        a = stamps[variant]
        if foot == -1:
            a = a[:, ::-1]
        M = cv.getRotationMatrix2D((28, 49), ang, scale)
        M[0, 2] += 33
        M[1, 2] += 11
        v = cv.warpAffine(a, M, (120, 120), flags=cv.INTER_LINEAR)
        v = cv.GaussianBlur(v, (0, 0), U(0.54, 1.28))
        xx = round(x * P) % w + 60
        yy = round(y * P) % h + 60
        weight[yy : yy + 120, xx : xx + 120] = np.maximum(weight[yy : yy + 120, xx : xx + 120], v * m)

    for i in range(27):
        x, y = U(0, 6), U(0, 12)
        v = r.randrange(4)
        s = U(0.72, 1.13)
        step = U(0.416, 0.72)
        ang = U(-0.36, 0.36) + r.choice([0, math.pi])
        if i > 19:
            ang = U(0, 6.28)
        for j in range(24):
            foot = 1 if j % 2 else -1
            x += step * math.sin(ang)
            y += step * math.cos(ang)
            sx = x + foot * 0.081 * math.cos(ang) + U(-0.044, 0.043)
            sy = y - foot * 0.081 * math.sin(ang) + U(-0.023, 0.023)
            if r.random() < 0.71:
                stamp(sx, sy, math.degrees(ang) + U(-13, 13) - foot * 7, foot, s, U(0.32, 1.02), v)
            ang += U(-0.053, 0.053)
    a = weight[120:-120, 120:-120]
    a[:120] = np.maximum(a[:120], weight[-120:, 120:-120])
    a[-120:] = np.maximum(a[-120:], weight[:120, 120:-120])
    a[:, :120] = np.maximum(a[:, :120], weight[120:-120, -120:])
    a[:, -120:] = np.maximum(a[:, -120:], weight[120:-120, :120])
    v = cv.resize(random.standard_normal((615, 307)).astype("f"), (w, h), interpolation=cv.INTER_CUBIC)
    relief = (a - 0.22 * cv.GaussianBlur(a, (0, 0), 4)) * (1 + 0.23 * v + 0.41 * (im[:, :, 1] - 0.46))
    im[:, :, 2] = np.clip(im[:, :, 2] * 1.019 - relief * 0.785, 0, 1)
    im[:, :, 1] = np.clip(im[:, :, 1] - 0.256 * a, 0, 1)
    cv.imwrite("assets/traces.png", np.rint(im * 255).astype("uint8"), [cv.IMWRITE_PNG_COMPRESSION, 3])
    cv.imwrite("work/soles.jpg", np.rint(im[100:710, 100:997, 2] * 255).astype("uint8"))


if __name__ == "__main__":
    make()
