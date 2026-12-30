"""Planar rectification of the real storefront bays into individual texture maps.
Only areas behind the window reveals are sampled. All piers, flashings, shades
and lighting are built in 3D. Sampling coordinates refer to the unwarped frame."""

from unwrap import *
import functools

jobs = {}


def add(group, d, o, r, pp, zmax, items):
    for i, u in items:
        jobs[i] = [d, o, r, 1.58, u, zmax, pp, group]


add(
    "left",
    -90,
    14.2,
    3.2,
    55,
    4.6,
    [("b1245", -0.4), ("b0900", 9), ("b0966", 13), ("b0987", 22), ("b0150", 25), ("b0996", 25)],
)
add(
    "endleft",
    -90,
    8.55,
    44.7,
    49,
    5.35,
    [
        ("c0222", 21),
        ("c0234", 28),
        ("c0249", 35),
        ("c0258", 35),
        ("c0276", 42.5),
        ("c0294", 43.7),
        ("c0306", 48),
        ("c0318", 49),
    ],
)
add(
    "endright",
    90,
    8.95,
    -44.7,
    53,
    5.05,
    [
        ("c0087", -49),
        ("c0099", -49),
        ("c0117", -42.6),
        ("c0132", -36.1),
        ("c0147", -29.8),
        ("c0159", -22.1),
    ],
)
add(
    "right",
    90,
    3.35,
    -5,
    61,
    4.4,
    [("b1044", -11), ("b1056", -11), ("b1071", -11), ("b1086", -11), ("b1104", -11)],
)
add(
    "front",
    0,
    4.2,
    6.5,
    62,
    4.35,
    [("b0810", 6.8), ("b0801", 6.8), ("b0795", 6.8), ("b0786", 6.8), ("b0759", 13), ("b0747", 20)],
)
add(
    "street",
    90,
    3.4,
    -5,
    61,
    4.6,
    [
        ("b1029", -18.6),
        ("b1023", -18.6),
        ("b0222", -16.7),
        ("b0210", -22),
        ("b0195", -29),
        ("b0192", -24),
    ],
)
add(
    "far",
    0,
    38,
    5.5,
    58,
    4.95,
    [("a0393", 14.5), ("a0420", 20.3), ("a0432", 26), ("a0051", -22), ("a0069", -21), ("a0090", -26)],
)


def strip(k, x0=0, y0=0, x1=432, y1=300, sc=1):
    ang, d, o, h, u, z, p, _ = jobs[k]
    im = vertical(k, ang, d, o, h, u + x0 / p, u + x1 / p, z - y1 / p, z - y0 / p, ppm=sc * p)
    return im


def sheet(groups, name):
    rows = []
    for group in groups:
        for k, j in jobs.items():
            if j[-1] != group:
                continue
            im = strip(k)
            g = im.copy()
            for i in range(0, 432, 50):
                cv.line(g, (i, 0), (i, 299), (3, 245, 243))
                cv.putText(g, str(i), (i + 2, 14), 0, 0.42, (3, 245, 253), 1, cv.LINE_AA)
            for i in range(50, 300, 50):
                cv.line(g, (0, i), (431, i), (244, 181, 44))
                cv.putText(g, str(i), (4, i + 13), 0, 0.42, (244, 205, 44), 1, cv.LINE_AA)
            g[18:275, 30:] = cv.addWeighted(g[18:275, 30:], 0.34, im[18:275, 30:], 0.66, 0)
            cv.putText(g, k, (35, 293), 0, 0.5, (70, 241, 255), 1, cv.LINE_AA)
            rows.append(cv.copyMakeBorder(g, 0, 0, 0, 3, cv.BORDER_CONSTANT))
    while len(rows) % 3:
        rows.append(np.zeros_like(rows[0]))
    save(name, np.vstack([np.hstack(rows[i : i + 3]) for i in range(0, len(rows), 3)]))


if __name__ == "__main__" and len(sys.argv) > 1:
    sheet(["left", "endleft"], "S1")
    sheet(["endright", "right", "front"], "S2")
    sheet(["street", "far"], "S3")

# Each group samples the same physical part of the facade. Sign fascia and
# glazing are kept separate so the glass can sit in an actual recess.
A = Path("assets")
A.mkdir(exist_ok=True)


def write(n, im):
    im = cv.addWeighted(im, 1.2, cv.GaussianBlur(im, (0, 0), 1.25), -0.2, 0)
    cv.imwrite(str(A / (n + ".jpg")), im, [cv.IMWRITE_JPEG_QUALITY, 97])


def patch(k, x0, z0, x1, z1, s=3):
    return strip(k, x0, z0, x1, z1, s)


def pair(n, key, l, r, top, join, base, s=3):
    # base means the visible bottom edge of the glazing
    write(n + "_face", patch(key, l, join, r, base, s))
    write(n + "_sign", patch(key, l, top, r, join, s))


def mosaic(n, strips, s=3):
    def one(part):
        ims = []
        for k, x, y, w, h, t in strips:
            i = patch(k, x, y if part else y + t, x + w, y + t if part else y + h, s)
            ims.append(
                cv.resize(
                    i, (i.shape[1], int(s * (t if part else h - t))), interpolation=cv.INTER_CUBIC
                )
            )
        hh = round(np.mean([i.shape[0] for i in ims]))
        return np.hstack([cv.resize(i, (i.shape[1], hh), interpolation=cv.INTER_CUBIC) for i in ims])

    write(n + "_face", one(False))
    write(n + "_sign", one(True))


def generate():
    add("g", -90, 8.55, 44.7, 49, 5.35, [("c0288", 43.35)])
    add("g", 90, 8.95, -44.7, 53, 5.05, [("c0093", -49)])
    add("g", 90, 3.35, -5, 61, 4.4, [("b1080", -11)])
    # Pharmacy, parcel shop and shops on the east side
    pair("city", "b1245", 125, 384, 114, 145, 270, 2)
    pair("cross", "b0900", 102, 301, 93, 119, 234, 2)
    pair("ozon", "b0966", 119, 432, 82, 116, 256, 2)
    pair("amber", "b0987", 96, 346, 89, 122, 273, 2)
    pair("clinic", "c0234", 89, 330, 61, 97, 245, 2)
    pair("stol", "c0249", 89, 347, 59, 94, 253, 3)
    pair("sushi", "c0288", 25, 275, 53, 91, 255, 3)
    pair("pink", "c0318", 61, 174, 52, 90, 258, 3)
    # Other side
    pair("cofix", "c0093", 68, 319, 63, 96, 244, 3)
    pair("red", "c0117", 71, 300, 63, 96, 239, 3)
    add("g", 90, 8.95, -44.7, 53, 5.05, [("c0141", -29.8)])
    pair("wine", "c0141", 67, 249, 57, 96, 222, 3)
    pair("surf", "c0132", 56, 311, 63, 100, 235, 2)
    pair("cafe", "b1029", 105, 410, 77, 125, 282, 2)
    pair("garland", "c0159", 77, 346, 67, 97, 213, 2)
    pair("meat", "a0432", 7, 288, 98, 146, 274, 2)
    pair("entry", "b0759", 126, 232, 67, 129, 258, 3)
    # Join on glazing bars. No sky or foreground is retained.
    mosaic(
        "counter",
        [
            ("b0810", 50.5, 60, 69.1, 198, 48.8),
            ("b0801", 104.5, 65, 139.1, 191, 46.3),
            ("b0795", 238.6, 66.1, 141.4, 189, 46.5),
        ],
        5,
    )
    mosaic(
        "bread",
        [
            ("b1056", 110, 69, 162, 201, 46.5),
            ("b1071", 272.7, 71, 79.5, 200, 46),
            ("b1104", 348, 65.4, 79, 200, 46.6),
        ],
        5,
    )
    ims = []
    for file in sorted(A.glob("*_face.jpg")):
        p = file.stem[:-5]
        iw = 260
        im = cv.resize(cv.imread(str(file)), (iw, 141), interpolation=cv.INTER_AREA)
        sign = cv.resize(cv.imread(str(A / (p + "_sign.jpg"))), (iw, 34), interpolation=cv.INTER_AREA)
        ttl = np.full((22, iw, 3), 20, np.uint8)
        cv.putText(ttl, p, (6, 16), 0, 0.49, (200, 205, 212), 1, cv.LINE_AA)
        ims.append(np.vstack((ttl, sign, im)))
    while len(ims) % 4:
        ims.append(np.zeros_like(ims[0]))
    save("bays", np.vstack([np.hstack(ims[i : i + 4]) for i in range(0, len(ims), 4)]))


if __name__ == "__main__" and len(sys.argv) == 1:
    generate()
