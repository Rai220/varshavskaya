from unwrap import *

CAMS = json.load(open("work/cam.json"))


def floor_patch(key, x0, x1, y0, y1, zcam=1.56, extra=0, ppm=170):
    cam = (CAMS[key] if key in CAMS else pose(key, 0, 0).tolist()).copy()
    cam[:3] = [0, 0, zcam]
    R, Z, F = axes((cam[3] + extra, 0, 0))
    return surface(
        key,
        [R * x + F * y for x, y in [(x0, y1), (x1, y1), (x1, y0), (x0, y0)]],
        (round((x1 - x0) * ppm), round((y1 - y0) * ppm)),
        cam,
    )


def refs():
    rows = []
    for k in "a0393 a0012 a0570 a0471 b0648 b0519 b0567 b0375 b0210 b0915 c0180 c0390".split():
        img = floor_patch(k, -2.25, 2.25, 1.5, 8.5, ppm=70)
        cv.putText(img, k, (110, 480), 0, 0.55, (0, 255, 255), 1, cv.LINE_AA)
        rows.append(img)
    save("floors", np.vstack([np.hstack(rows[i : i + 4]) for i in range(0, len(rows), 4)]))


if __name__ == "__main__":
    refs()


def detail_tile():
    rng = np.random.default_rng(2259)
    H, W = 3072, 1536  # 6 x 12 m

    def gray(im):
        return cv.cvtColor(im, cv.COLOR_BGR2GRAY).astype(np.float32) / 255

    def norm(im):
        bg = cv.GaussianBlur(cv.resize(im, None, fx=0.25, fy=0.25), (0, 0), 18)
        return im / cv.resize(bg, im.shape[::-1]).clip(0.18)

    # Supply patches indexed by plane, not by screen area.
    src = [
        floor_patch("a0393", -0.655, 0.72, 3.18, 6.35, 1.52, -5.4, 256),
        floor_patch("a0012", -0.59, 0.78, 3.93, 7.05, 1.61, 4, 256),
        floor_patch("b0210", -0.66, 0.61, 3.35, 5.65, 1.55, -5, 256),
        floor_patch("b0375", -0.73, 0.77, 4.24, 7.74, 1.55, -6, 256),
        floor_patch("c0180", -0.93, 0.63, 3.26, 6.26, 1.55, -1.47, 256),
        floor_patch("b0648", -0.98, 0.37, 3.25, 4.75, 1.54, 0, 256),
        floor_patch("a0471", -0.8, 0.8, 2.9, 6.9, 1.54, 0, 256),
    ]
    for i, a in enumerate(src):
        m = gray(a)
        print(i, np.percentile(m, [0.01, 10, 50, 90, 99]).round(2), (m < 0.03).mean().round(4))
        src[i] = m

    def noise(sx, sy=None):
        sy = sy or sx
        return cv.resize(
            rng.standard_normal((int(H / sy) + 1, int(W / sx) + 1), dtype=np.float32),
            (W, H),
            interpolation=cv.INTER_CUBIC,
        )

    def layers(ids):
        tile = np.zeros((H, W), np.float32)
        weight = tile.copy()
        size = 318
        step = 192
        for ix in range(0, W, step):
            for iy in range(0, H, step):
                n = rng.choice(ids)
                s = src[n]
                y = rng.integers(0, s.shape[0] - size)
                x = rng.integers(0, s.shape[1] - size)
                t = s[y : y + size, x : x + size]
                if rng.random() < 0.5:
                    t = t[:, ::-1]
                if rng.random() < 0.5:
                    t = t[::-1]
                if np.mean(t < 0.02) > 0.0001:
                    t = src[0][240 : 240 + size, 38 : 38 + size]
                t = t.copy()
                avg = cv.resize(cv.GaussianBlur(cv.resize(t, (80, 80)), (0, 0), 15), (size, size))
                val = (t - avg) / (np.std(t - avg) + 0.015)
                wid = 4 + rng.random() * 6
                ramp = np.minimum(np.arange(size), np.arange(size)[::-1]).astype("f") / 60
                blend = np.minimum(ramp[:, None], ramp).clip(0, 1) ** 2
                blend *= np.minimum(
                    1, 0.85 + cv.resize(rng.random((14, 14)).astype("f"), t.shape) * 0.3
                )
                indices = np.ix_(np.arange(iy, iy + size) % H, np.arange(ix, ix + size) % W)
                weight[indices] += blend
                tile[indices] += val * blend
        return tile / np.maximum(0.001, weight)

    def edge(t, s):
        for arr in [t, t.T]:
            alpha = np.linspace(0.5, 0, s)[:, None]
            diff = alpha * (arr[:s] - arr[: -s - 1 : -1])
            arr[:s] -= diff
            arr[: -s - 1 : -1] += diff
        return t

    path = (
        layers([0, 0, 0, 0, 0, 1, 2, 3]) * 0.18
        + noise(14) * 0.047
        + noise(88) * 0.04
        + noise(4) * 0.055
        + noise(2) * 0.042
        + noise(1) * 0.032
        + noise(19, 290) * 0.025
        + 0.718
    )
    chips = (
        layers([4, 4, 4, 4, 5, 5, 3, 0, 0]) * 0.28
        + noise(41) * 0.11
        + noise(190) * 0.075
        + noise(10) * 0.074
        + noise(2) * 0.08
        + noise(1) * 0.056
        + 0.575
    )
    powder = (
        layers([0, 6, 6, 6, 6, 3]) * 0.085
        + noise(39) * 0.038
        + noise(10) * 0.053
        + noise(2) * 0.052
        + noise(1) * 0.071
        + 0.577
    )
    stack = np.stack([edge(x, 92) for x in [powder, chips, path]], axis=-1)
    cv.imwrite(
        "assets/traces.png",
        (np.clip(stack, 0, 1) * 255).astype("uint8"),
        [cv.IMWRITE_PNG_COMPRESSION, 3],
    )
    save(
        "foot-detail",
        (np.hstack([x[128:670, 100:615] for x in [path, chips, powder]]).clip(0, 1) * 255).astype(
            "uint8"
        ),
    )
    # 4.8 m field of 100 x 200 mm blocks
    y, x = np.indices((1536, 1536), dtype="f")
    rows = y // 32
    u = x + 32 * (rows % 2)
    j = (u // 64).astype(int)
    shade = rng.random((49, 26)).astype("f")[rows.astype(int), j]
    d = np.minimum.reduce([u % 64, 63 - u % 64, y % 32, 31 - y % 32])
    grain = rng.standard_normal(y.shape, dtype="f")
    joint = (1 - (d + grain * 0.42) / 1.7).clip(0, 1)
    v = (
        0.59 + shade * 0.32 + grain * 0.055 - 0.35 * joint + rng.uniform(-0.03, 0.045, size=y.shape)
    ).clip(0, 1)
    cv.imwrite("assets/granite.png", (v * 255).astype("uint8"))


if __name__ == "__main__":
    detail_tile()
