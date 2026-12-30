from sitefit import *
from collections import defaultdict

# Corner at the top of the coping, bottom of the wall, end of the vertical return, and light centres.
# Units for the image measurements are 1/2 of the sensor pixels. The first recording is a panorama, C faces back up the promenade.
init = {
    "a0012": (5.3, -39),
    "a0024": (5.3, -39),
    "a0051": (5.3, -39),
    "a0393": (4.9, -37),
    "b0015": (7.8, -2.5),
    "c0180": (-1.6, 46.0),
    "c0174": (-1.6, 46.0),
}
# name, screen x/y, expected uncertainty. A dash (None) skips one component.
click = {
    "a0012": [
        ("L", 56, 481, 4),
        ("R", 405, 470, 3),
        ("LB", 59, 602, 4),
        ("RB", 425, 592, 7),
        ("lamp", 246, 301, 2),
        ("pole", 254, 679, 2),
        ("t0", 119, 491, 5),
        ("t1", 183, 517, 6),
        ("t2", 405, 469, 6),
        ("end1", 265, 354, 4),
        ("end2", 282, 391, 4),
        ("fir", 246, 591, 5),
        ("sap", 95, 695, 3),
    ],
    "a0024": [
        ("L", 96, 592, 4),
        ("R", 450, 571, 3),
        ("LB", 98, 712, 4),
        ("RB", 472, 692, 6),
        ("lamp", 286, 408, 2),
        ("pole", 301, 802, 2),
        ("t0", 154, 600, 4),
        ("t1", 218, 620, 6),
        ("t2", 448, 570, 5),
        ("end1", 305, 460, 4),
        ("end2", 322, 495, 4),
        ("fir", 289, 701, 4),
        ("sap", 131, 824, 3),
    ],
    "a0051": [
        ("L", 162, 726, 4),
        ("LB", 155, 857, 5),
        ("t0", 219, 737, 5),
        ("t1", 278, 761, 6),
        ("T0", 221, 43, 2),
        ("T1", 277, 215, 4),
        ("T2", 445, 62, 14),
        ("lamp", 347, 534, 2),
        ("end1", 371, 587, 5),
        ("end2", 390, 622, 5),
        ("fir", 360, 849, 4),
    ],
    "a0393": [
        ("R", 244, 241, 3),
        ("RB", 263, 370, 5),
        ("t2", 249, 239, 4),
        ("t3", 210, 272, 9),
        ("pole", 24, 472, 2),
        ("fir", 70, 370, 4),
        ("star", 64, 232, 3),
        ("end1", 104, 103, 4),
        ("end2", 121, 151, 4),
    ],
    "b0015": [
        ("L", 274, 305, 2),
        ("star", 335, 149, 2),
        ("fir", 356, 592, 7),
        ("sL", 250, 563, 5),
        ("sR", 470, 550, 5),
        ("shopL", 521, 542, 4),
    ],
    "c0180": [
        ("L", 399, 458, 4),
        ("R", 92, 449, 4),
        ("LB", 399, 565, 5),
        ("RB", 87, 558, 6),
        ("fir", 233, 549, 3),
        ("star", 234, 452, 3),
        ("sk1", 405, 54, 4),
        ("northL", 331, 217, 4),
        ("northR", 218, 216, 4),
    ],
    "c0174": [
        ("L", 474, 454, 5),
        ("R", 165, 459, 5),
        ("LB", 475, 569, 5),
        ("RB", 159, 559, 6),
        ("fir", 302, 551, 3),
        ("star", 306, 452, 3),
        ("sk1", 478, 43, 4),
        ("northL", 402, 218, 4),
        ("northR", 289, 218, 4),
    ],
}
prior = dict(
    w=(8.64, 0.27),
    H=(5.35, 0.32),
    e=(0.36, 0.2),
    X=(12.40, 0.43),
    y1=(21.25, 0.7),
    depth=(25.6, 0.38),
    ht=(76.8, 2.0),
    ex=(-9.5, 2.0),
    ey=(94, 0.8),
    eh=(37, 2),
    eh2=(30.9, 2),
    fx=(0, 1.0),
    fy=(-0.6, 1.0),
    fh=(6.25, 1),
    fr=(1.42, 0.42),
    px=(4.0, 2.0),
    py=(-28, 2.5),
    ph=(5.5, 0.7),
    sx=(1, 2),
    sy=(-29, 2.5),
    nh=(76, 2),
    nx=(-4.0, 1.2),
    ny=(-143.2, 1.0),
    F=(1640, 20),
)


def landmarks(q):
    w, H, e, X, y1, dep, ht, ex, ey, eh, eh2, fx, fy, fh, fr, px, py, ph, sx, sy, nh, nx, ny, f = q
    return dict(
        sk1=(-25.7, -86.25, 82),
        L=(-w + e, -e, H),
        R=(w - e, -e, H),
        LB=(-w, 0, 0),
        RB=(w, 0, 0),
        t0=(-X, y1, H),
        t1=(-X, y1 + dep, H),
        t2=(X, y1, H),
        t3=(X, y1 + dep, H),
        T0=(-X, y1, ht),
        T1=(-X, y1 + dep, ht),
        T2=(X, y1, ht),
        lamp=(px, py, ph),
        pole=(px, py, 0.12),
        sap=(sx, sy, 0.18),
        star=(fx, fy, fh),
        fir=(fx, fy, 0.14),
        sL=(fx, fy - fr, 0.68),
        sR=(fx, fy + fr, 0.68),
        shopL=(-w - 0.14, 5, 0),
        end1=(ex, ey, eh),
        end2=(ex, ey, eh2),
        northL=(nx - 13.15, ny, nh),
        northR=(nx + 13.15, ny, nh),
    )


def state(x):
    d = x[: len(prior)]
    cs = x[len(prior) :].reshape(-1, 6)
    return d, dict(zip(init, np.column_stack((cs, np.full(len(cs), d[-1])))))


def residual(x, show=False):
    d, cs = state(x)
    pts = landmarks(d)
    out = list((d - mu) / sig)
    for k, cam in cs.items():
        b = pose(k, *init[k])
        a = cam[:6] - b[:6]
        out.extend(a / [2, 3, 0.12, 0.75, 0.55, 0.4])
        if k in ["a0024", "a0051"]:
            out.extend((cam[:3] - cs["a0012"][:3]) / [0.11, 0.1, 0.06])
        if k in ["c0174"]:
            out.extend((cam[:3] - cs["c0180"][:3]) / [0.1, 0.1, 0.05])
        pred0 = project([pts[v] for v, *_ in click[k]], cam) * 0.5
        err = pred0 - np.array([r[1:3] for r in click[k]])
        if show:
            print(
                k,
                cam[:6].round(3),
                "err",
                ", ".join(
                    "%s %.1f %.1f" % (r[0], *e) for r, e in zip(click[k], err) if max(abs(e)) > 3
                ),
            )
        for e, r in zip(err, click[k]):
            if r[0] in ("t0", "t1", "t2", "t3", "T2", "end2"):
                if r[0] in ["t2", "t3", "T2"]:
                    continue
                if r[0] == "end2":
                    out.append(e[1] / r[-1])
                else:
                    p = pts[r[0]]
                    predx = unproj(np.array(r[1:3]) * 2, cam, 1, p[1])[0]
                    out.append((predx - p[0]) * 820 / abs(cam[1] - p[1]) / r[-1])
            elif r[0] == "shopL":
                out.append(e[1] / r[-1])
            else:
                out.extend(e / r[-1])
    return np.array(out)


mu, sig = np.array(list(prior.values())).T
x0 = np.concatenate((mu, *[pose(k, *p)[:6] for k, p in init.items()]))


def fit():
    r = least_squares(residual, x0, loss="soft_l1", f_scale=2.0, max_nfev=50)
    d, cs = state(r.x)
    residual(r.x, True)
    print(" ".join(f"{k}={v:.3f}" for k, v in zip(prior, d)))
    print(
        " ".join(
            f"{k}={np.asarray(v).round(2)}"
            for k, v in landmarks(d).items()
            if k in ["L", "t0", "star", "fir", "lamp", "pole", "sap"]
        )
    )
    data = dict(site=dict(zip(prior, d)), cameras={k: cam.tolist() for k, cam in cs.items()})
    json.dump(data, open("work/site.json", "w"), indent=2)


if __name__ == "__main__":
    fit()
