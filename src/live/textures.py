"""Pack light maps, reference materials and the colour transform for the local renderer."""

from pathlib import Path
import json
import cv2 as cv
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
W = ROOT / "work/live"
A = ROOT / "assets"
B = W / "bakes"
L = A / "live"
L.mkdir(exist_ok=True)
cv.setNumThreads(3)


def write(name, img, q=93):
    file = L / (name + ".webp")
    cv.imwrite(str(file), img, [cv.IMWRITE_WEBP_QUALITY, q])
    print(file.name, img.shape, round(file.stat().st_size / 1048576, 2), "MiB", flush=True)


def src(file):
    img = cv.imread(str(file), -1)
    if img.ndim == 2:
        return img
    if img.shape[-1] == 3:
        return img
    # Clamped extension into transparent texels is important at the edges of the geometry.
    alpha = img[:, :, 3]
    arr = img[:, :, :3].copy()
    if alpha.min() < 96:
        mask = alpha < 110
        for i in range(4):
            d = cv.dilate(arr, (np.ones((3, 3), "uint8")))
            arr[mask] = d[mask]
    return arr


def atlas():
    coords = {}
    # Two 4k atlases, padded across mip levels.
    size = 4096

    def put(a, key, img, x, y, w, h, which, p=7):
        assert x + w + 2 * p <= size and y + h + 2 * p <= size, (key, x, y, w, h)
        img = cv.resize(img, (w, h), interpolation=cv.INTER_AREA)
        a[y : y + h + 2 * p, x : x + w + 2 * p] = cv.copyMakeBorder(
            img, p, p, p, p, cv.BORDER_REPLICATE
        )
        coords[key] = [
            which,
            (x + p + 0.5) / size,
            (y + p + 0.5) / size,
            (w - 1) / size,
            (h - 1) / size,
        ]

    photo = np.zeros((size, size, 3), np.uint8)
    tower = np.zeros_like(photo)
    for i, name in enumerate(["east", "west", "entry", "end"]):
        im = src(B / (name + ".png"))
        put(photo, name, im, 0, i * 324, round(im.shape[1] * 0.829), 302, 0)
    files = sorted(
        list(A.glob("*_face.jpg"))
        + list(A.glob("*_sign.jpg"))
        + list(A.glob("band*.png"))
        + [A / "rooms.jpg"]
    )
    data = []
    for file in files:
        img = src(file)
        h, w = img.shape[:2]
        maxw = (
            1140
            if file.name.startswith(("bread_", "counter_", "rooms"))
            else (482 if file.name.startswith("band") else 721)
        )
        scale = min(1, maxw / w)
        data.append((file, img, round(w * scale), round(h * scale)))
    for fit in [1, 0.94, 0.88, 0.82, 0.76]:
        free = [(0, 1300, 4096, 2796), (3095, 0, 1001, 1295)]
        done = {}
        for f, img, w, h in sorted(data, key=lambda r: -r[2] * r[3]):
            tw, th = round(w * fit), round(h * fit)
            v = tw + 16
            u = th + 16
            choices = [
                (min(ww - v, hh - u), ww * hh, i)
                for i, (x, y, ww, hh) in enumerate(free)
                if ww >= v and hh >= u
            ]
            if not choices:
                break
            _, _, i = min(choices)
            x, y, ww, hh = free.pop(i)
            done[f] = (img, x, y, tw, th)
            if ww - v > hh - u:
                free.extend([(x + v, y, ww - v, hh), (x, y + u, v, hh - u)])
            else:
                free.extend([(x + v, y, ww - v, u), (x, y + u, ww, hh - u)])
        if len(done) == len(data):
            break
    assert len(done) == len(data)
    print("Texture scaling", fit)
    for f, args in done.items():
        put(photo, f.name, *args, 0)
    names = [
        "east0",
        "east1",
        "east2",
        "east3",
        "west0",
        "west1",
        "west2",
        "west3",
        "north",
        "across0",
        "across1",
    ]
    for i, name in enumerate(names):
        im = src(B / (name + ".png"))
        put(tower, name, im, (i % 6) * 680, (i // 6) * 1708, 650, 1689, 1)
    im = src(B / "block.png")
    put(tower, "block", im, 0, 3420, 2240, 652, 1)
    write("shops", photo, 96)
    write("facades", tower, 94)
    (W / "uv.json").write_text(json.dumps(coords))
    projections = {
        k: json.load((B / (k + ".json")).open())
        for k in list(names) + ["block", "east", "west", "entry", "end"]
    }
    (W / "project.json").write_text(json.dumps(projections))


def surfaces():
    # Wide area baked irradiance includes the shadows of the actual meshes.
    im = src(B / "irradiance.png")
    write("lamps", cv.resize(im, (2048, 3072), interpolation=cv.INTER_AREA), 91)
    # Pack three independent snow signals, avoiding WebP chroma subsampling.
    tr = cv.imread(str(A / "traces.png"))
    tr = cv.resize(tr, (896, 1792), interpolation=cv.INTER_AREA)
    granite = cv.resize(cv.imread(str(A / "granite.png"), 0), (896, 896), interpolation=cv.INTER_AREA)
    coarse = cv.resize(tr[:, :, 0], (896, 896), interpolation=cv.INTER_AREA)
    packed = np.hstack([tr[:, :, 2], tr[:, :, 1], np.vstack([granite, coarse])])
    write("snowdetail", packed, 90)
    # Local environment for the curved ornaments, glazing and metal.
    sky = src(ROOT / "views/360/pano_24.jpg")
    write("reflection", cv.resize(sky, (1024, 512), interpolation=cv.INTER_AREA), 89)
    # Exact colour response of the Cycles workspace.
    im = cv.imread(str(B / "display.png"))
    cv.imwrite(str(L / "display.png"), im)
    d = np.load(A / "ground.npz")
    x, y = d["x"], d["y"]
    height = d["z"]
    sw = d["surface"]
    xx, yy = np.meshgrid(
        np.interp(np.linspace(-48, 48, 1153), x, np.arange(len(x))).astype("f"),
        np.interp(np.linspace(-48, 96, 1729), y, np.arange(len(y))).astype("f"),
    )
    target = cv.remap(np.dstack([sw, height / 1.36]), xx, yy, cv.INTER_LINEAR)
    # Entirely data, with elevation in alpha. Stored as bytes to avoid image alpha premultiplication.
    np.save(W / "field.npy", np.rint(np.clip(target, 0, 1) * 255).astype("uint8"))
    # Cloud radiance is generated in the shader.
    print("Field", target.shape)


if __name__ == "__main__":
    atlas()
    surfaces()
