"""Recover camera focal lengths from rotations between matched, distant objects."""

import cv2 as cv, numpy as np, sys, os
from extract import get
from scipy.optimize import least_squares

cv.setNumThreads(3)


def track(key, ids):
    frames = []
    for i in ids:
        im = cv.cvtColor(get(key + "%04d" % i, 0.5), cv.COLOR_BGR2GRAY)
        frames.append(im)
    opts = dict(
        winSize=(23, 23), maxLevel=4, criteria=(cv.TERM_CRITERIA_EPS | cv.TERM_CRITERIA_COUNT, 45, 0.01)
    )
    pa = cv.goodFeaturesToTrack(frames[0], 900, 0.005, 10)
    pb = pa.copy()
    ok0 = np.ones(len(pa), bool)
    for a, b in zip(frames, frames[1:]):
        pb, ok, err = cv.calcOpticalFlowPyrLK(a, b, pb, None, **opts)
        ok0 &= (ok[:, 0] > 0) & (err[:, 0] < 29)
    if np.count_nonzero(ok0) < 30:
        return
    pa = pa[ok0, 0] - [270, 480]
    pb = pb[ok0, 0] - [270, 480]
    H, inl = cv.findHomography(pa, pb, cv.RANSAC, 1.8)
    if H is None:
        return
    pa = pa[inl[:, 0] > 0]
    pb = pb[inl[:, 0] > 0]
    if len(pa) < 30 or (np.ptp(pa, axis=0) < [170, 215]).any():
        return

    def err(x):
        f = x[0]
        R = cv.Rodrigues(x[1:])[0]
        v = np.column_stack((pa, np.full(len(pa), f))) @ R.T
        return (v[:, :2] / v[:, 2, None] * f - pb).ravel()

    xy = np.mean(pb - pa, axis=0)
    r = least_squares(
        err, [720, -xy[1] / 720, xy[0] / 720, 0], loss="soft_l1", f_scale=1.2, x_scale="jac"
    )
    if np.linalg.norm(xy) < 29 or r.x[0] < 360 or r.x[0] > 1200:
        return
    return [
        ids[0],
        ids[-1],
        round(r.x[0] * 2),
        round(np.linalg.norm(xy)),
        round(np.mean(np.abs(r.fun)), 3),
        len(pa),
    ]


if __name__ == "__main__":
    for key, n in zip("abc", [602, 1316, 396]):
        rows = [row for i in range(0, n - 12, 9) if (row := track(key, range(i, i + 13, 3)))]
        print(key, rows, flush=True)
        sel = np.array([r[2] for r in rows if r[4] < 1.5 and r[3] > 60])
        if len(sel):
            print(key, np.percentile(sel, [10, 25, 50, 75, 90]), flush=True)
