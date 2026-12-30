"""Camera convention. Full frames are portrait, Blender looks along local -Z. Coordinates in metres."""

from extract import *
from scipy.optimize import least_squares
from math import cos, sin, radians, atan2, degrees

F = 1640
XY = np.array([540.0, 960.0])


def axes(rot):
    a, h, t = map(radians, rot)
    fwd = np.array([sin(a) * cos(h), cos(a) * cos(h), sin(h)])
    right = np.array([cos(a), -sin(a), 0])
    up = np.cross(right, fwd)
    return np.array([cos(t) * right + sin(t) * up, -sin(t) * right + cos(t) * up, fwd])


def project(pt, cam):
    loc = cam[:3]
    v = (np.array(pt) - loc) @ axes(cam[3:6]).T
    return v[..., :2] / v[..., 2, None] * [cam[6], -cam[6]] + XY


def unproj(xy, cam, axis=2, value=0):
    xy = np.asarray(xy)
    v = (xy - XY) / [cam[6], -cam[6]]
    v = np.concatenate((v, np.ones(v.shape[:-1] + (1,))), axis=-1) @ axes(cam[3:6])
    return cam[:3] + v * ((value - cam[axis]) / v[..., axis, None])


def lines(key):
    path = Path("work/lines")
    path.mkdir(exist_ok=True)
    ff = path / (key + ".npy")
    if not ff.exists():
        im = cv.imread(str(samples / (key + ".jpg")), 0)
        a = cv.createLineSegmentDetector(cv.LSD_REFINE_STD, 0.65).detect(im)[0].reshape(-1, 4)
        np.save(ff, a)
    return np.load(ff)


def estimate(key, angles, f=F, crop=None):
    l = lines(key)
    l0 = l[:, :2]
    l1 = l[:, 2:]
    norm = np.linalg.norm(l0 - l1, axis=1)
    sel = norm > 44
    if crop:
        x, y = (l0 + l1).T / 2
        sel &= (x > crop[0]) & (x < crop[2]) & (y > crop[1]) & (y < crop[3])
    l0 = l0[sel]
    l1 = l1[sel]
    norm = norm[sel]
    a = np.column_stack(((l0 - XY) / [f, -f], np.ones(len(l0))))
    b = np.column_stack(((l1 - XY) / [f, -f], np.ones(len(l1))))
    eq = np.cross(a, b)
    eq = eq / np.linalg.norm(eq, axis=1, keepdims=True)
    weights = np.minimum(norm, 580) ** 0.74
    r0 = np.array(angles)

    def residual(x):
        return abs(eq @ axes(x))

    if not len(l0):
        return angles

    def score(x, angle, ax=None):
        vr = residual(x)
        err = vr[:, ax] if ax is not None else vr.min(axis=1)
        return np.sum(weights**2 / (1 + (err / radians(angle)) ** 2))

    x = np.array(angles, float)
    for ri, rp in [(1.5, 4), (0.36, 0.9)]:
        u = [
            x + [0, t, k]
            for t in np.arange(-4 * rp, 4 * rp + 0.1, rp)
            for k in np.arange(-4 * ri, 4 * ri + 0.1, ri)
        ]
        x = max(u, key=lambda q: score(q, ri, 2))
    cand = [x + [t, 0, 0] for t in np.arange(-44, 45, 1)]
    x = max(cand, key=lambda q: score(q, 1))
    for width in [2, 1.1, 0.55, 0.36, 0.23]:
        for _ in range(3):
            errors = residual(x)
            axis = np.argmin(errors, axis=1)
            mag = errors.min(axis=1)
            good = mag < radians(width * 2.6)
            w = weights[good] / (1 + (mag[good] / radians(width)) ** 2)

            def loss(q):
                return np.concatenate(
                    (
                        ((eq[good] @ axes(q))[np.arange(len(w)), axis[good]]) * w,
                        (q - r0) * [0.0001, 0.001, 0.004],
                    )
                )

            if len(w) > 4:
                x = least_squares(loss, x).x
    E = residual(x)
    return [round(float(v), 3) for v in x] + [
        int(norm[(E[:, k] < radians(0.5))].sum()) for k in range(3)
    ]


def series(commands):
    out = {}
    for cmd in commands.split(";"):
        ks, yaw, pitch, *rs = cmd.split()
        for k in ks.split(","):
            rr = estimate(k, [float(yaw), float(pitch), float(rs[0]) if rs else 0])
            out[k] = rr[:3]
            print(k, rr)
    return out


if __name__ == "__main__":
    res = series(sys.argv[1])
    dest = Path("work/ang.json")
    base = json.load(open(dest)) if dest.exists() else {}
    json.dump(base | res, open(dest, "w"), indent=1)
