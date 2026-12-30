"""Index samples by true ordinal in a portrait phone recording. Work locally, audio and GPS metadata excluded."""

import cv2 as cv, numpy as np, pathlib, json, os, sys
from pathlib import Path

cv.setNumThreads(3)
samples = Path("work/frames")
samples.mkdir(exist_ok=True, parents=True)
sources = sorted(Path(".").glob("20261212_17*.mp4"))


def decode():
    for key, fn in zip("abc", sources):
        info = []
        cap = cv.VideoCapture(str(fn))
        i = 0
        while True:
            read, frame = cap.read()
            if not read:
                break
            if frame.shape[1] > frame.shape[0]:
                frame = cv.rotate(frame, cv.ROTATE_90_CLOCKWISE)
            gy = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
            small = cv.resize(gy, (360, 640), interpolation=cv.INTER_AREA)
            sharp = cv.Laplacian(small, cv.CV_32F).var()
            info.append((i, round(cap.get(cv.CAP_PROP_POS_MSEC) / 1000, 4), round(float(sharp), 1)))
            if i % 3 == 0:
                cv.imwrite(str(samples / f"{key}{i:04d}.jpg"), frame, [cv.IMWRITE_JPEG_QUALITY, 97])
            i += 1
        json.dump(info, open("work/" + key + ".json", "w"))
        print(key, i, flush=True)
        cap.release()


def get(label, scale=1):
    im = cv.imread(str(samples / (label + ".jpg")))
    if scale != 1:
        im = cv.resize(im, None, fx=scale, fy=scale, interpolation=cv.INTER_AREA)
    return im


def contact(labels, file, w=189, n=7):
    h = round(w * 16 / 9)
    out = np.zeros(((h + 2) * ((len(labels) + n - 1) // n), n * (w + 2), 3), np.uint8)
    for i, label in enumerate(labels):
        f = cv.resize(get(label), (w, h), interpolation=cv.INTER_AREA)
        cv.rectangle(f, (0, 0), (61, 20), (20, 20, 20), -1)
        cv.putText(f, label, (4, 15), cv.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 255), 1, cv.LINE_AA)
        y, x = (i // n) * (h + 2), (i % n) * (w + 2)
        out[y : y + h, x : x + w] = f
    cv.imwrite(file, out, [cv.IMWRITE_JPEG_QUALITY, 94])


if __name__ == "__main__":
    if not len(sys.argv) > 1:
        decode()
    for label in "abc":
        maxN = len(json.load(open("work/" + label + ".json")))
        step = 15
        for j, beg in enumerate(range(0, maxN, step * 32)):
            contact(
                [f"{label}{i:04d}" for i in range(beg, min(beg + step * 32, maxN), step)],
                f"work/{label}{j}.jpg",
                180,
                8,
            )
