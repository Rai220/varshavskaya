"""Rectify the film onto world-space walls before sampling glass, signs, stone or snow."""

from sitefit import *


def surface(key, world, size, cam, im=None):
    if im is None:
        im = get(key)
    xx, yy = size
    src = np.float32(project(world, cam))
    dst = np.float32([[0, 0], [xx, 0], [xx, yy], [0, yy]])
    return cv.warpPerspective(im, cv.getPerspectiveTransform(src, dst), size, flags=cv.INTER_CUBIC)


def vertical(key, normal, dist, org, ht, x0, x1, z0, z1, ppm=120, f=1638, ang=None):
    # org is the projection of the optical centre in local u; normal is the yaw looking at the wall.
    R, U, V = axes((normal, 0, 0))
    cam = [0, 0, ht, *(ang or angles[key]), f]
    world = np.array(
        [V * dist + (x - org) * R + z * U for x, z in [(x0, z1), (x1, z1), (x1, z0), (x0, z0)]]
    )
    return surface(key, world, (round(ppm * (x1 - x0)), round(ppm * (z1 - z0))), cam)


def grid(im, ext, p, label=""):
    x0, x1, z0, z1 = ext
    out = im.copy()
    for i in range(int(np.ceil(x0)), int(x1) + 1):
        col = round((i - x0) * p)
        cv.line(out, (col, 0), (col, im.shape[0]), (0, 205, 190), 1)
        cv.putText(
            out, str(i), (col + 2, 15), cv.FONT_HERSHEY_SIMPLEX, 0.45, (50, 255, 255), 1, cv.LINE_AA
        )
    for z in range(int(np.ceil(z0)), int(z1) + 1):
        row = round((z1 - z) * p)
        cv.line(out, (0, row), (im.shape[1], row), (226, 131, 39), 1)
        cv.putText(
            out, str(z), (3, row + 12), cv.FONT_HERSHEY_SIMPLEX, 0.47, (249, 220, 68), 1, cv.LINE_AA
        )
    out[22:-24] = cv.addWeighted(out[22:-24], 0.33, im[22:-24], 0.67, 0)
    cv.putText(
        out, label, (15, im.shape[0] - 5), cv.FONT_HERSHEY_SIMPLEX, 0.58, (16, 255, 255), 1, cv.LINE_AA
    )
    return out


def survey(keys, normal, dist, org, ht, ext, p):
    tile = []
    for key in keys.split():
        tile.append(grid(vertical(key, normal, dist, org, ht, *ext, ppm=p), ext, p, key))
    return np.vstack(tile)


def save(name, im):
    cv.imwrite("work/" + name + ".jpg", im, [cv.IMWRITE_JPEG_QUALITY, 95])


if __name__ == "__main__":
    save(
        "C1", survey("c0207 c0222 c0240 c0258 c0276 c0306", -90, 8.55, 44.7, 1.58, [10, 53, -1, 7], 32)
    )
    save(
        "C2",
        survey("c0087 c0105 c0117 c0132 c0147 c0159", 90, 8.95, -44.7, 1.58, [-53, -10, -1, 7], 32),
    )
    save("B1", survey("b1245 b0900 b0966 b0987 b0138 b0150", -90, 14.2, 3.2, 1.58, [-1, 31, -1, 7], 38))
    save("B2", survey("b1050 b1065 b1086 b1104", 90, 3.35, -5, 1.58, [-15, 0, -1, 6], 68))
    save("B3", survey("b0810 b0801 b0795 b0759", 0, 4.2, 6.5, 1.58, [6, 23, -1, 6], 68))
