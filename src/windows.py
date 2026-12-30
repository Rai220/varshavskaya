"""Sample a library of lit and unlit apartment glazing from aligned elevations."""

from elevate import *
from PIL import Image, ImageFont, ImageDraw
from pathlib import Path


def crops(cam):
    data = []

    def store(src, kind, xs, ys, dy, h, rows):
        for i in range(rows):
            y = ys + dy * i
            for j, (x1, x2) in enumerate(xs):
                a, b = x1 if np.isscalar(x1) else x1(i), x2 if np.isscalar(x2) else x2(i)
                im = src[round(y) : round(y + h), round(a) : round(b)]
                if not im.size or np.percentile(im, 9) < 4 or np.mean(im) < 12:
                    continue
                m = cv.resize(im, (112, 112), interpolation=cv.INTER_CUBIC)
                data.append((kind, j, i, m))

    # Fixed wall rectification for the crop coordinates below. The final
    # camera pose in the Blender scene was fitted separately to the roofline.
    rectification = [
        4.414374353395424,
        -38.46294376809448,
        1.5802430159369425,
        -132.7144973687365,
        27.97165949423003,
        -1.838574132003396,
        1653.9752450473613,
    ]
    src = draw("a0195", rectification, (-25.7, -86.25), (-44.22, -66.48), 0, 83.6, 900)
    store(
        src,
        "N",
        [(124, 178), (266, 317), (366, 436), (476, 548), (597, 649), (739, 790)],
        85,
        105.55,
        55,
        22,
    )
    # The two towers, visible through the approach
    src = draw("a0051", cam["a0051"], [-38, 21.17], [-11.92, 21.17], 5, 79, 920)
    store(
        src,
        "A",
        [(82, 142), (211, 298), (346, 404), (461, 516), (567, 650), (724, 780)],
        138,
        112.0,
        46,
        22,
    )
    src = draw("c0000", pose("c0000", -0.23, 44.7, 1.58), [-25, 94.1], [27, 94.1], 0, 38, 1300)
    store(src, "B", [(266, 307), (342, 382), (417, 463)], 61, 75.9, 39, 10)
    store(
        src,
        "C",
        [(499, 550), (588, 626), (664, 711), (742, 783), (817, 866), (894, 943), (981, 1018)],
        224,
        74.8,
        38,
        8,
    )
    src = draw("c0030", pose("c0030", -0.5, 45.0), [-7, 94], [40, 94], 0, 39, 1300)
    store(src, "D", [(934, 976), (1017, 1060), (1103, 1155), (1203, 1244)], 228, 82.25, 41, 9)
    # upper rows of the return facade
    src = draw("a0393", cam["a0393"], [12.1, 21.4], [38.1, 21.4], 5, 33, 630)
    store(src, "R", [(2, 27), (82, 120), (169, 224), (334, 372), (410, 434)], 290, 77.2, 43, 4)
    step = 120
    w = 20
    rows = (len(data) + w - 1) // w
    tex = np.zeros((step * rows, w * step, 3), np.uint8)
    out = {}
    for n, (id, j, i, m) in enumerate(data):
        x, y = n % w * step, n // w * step
        m = cv.GaussianBlur(m, (3, 3), 0.85)
        tex[y : y + step, x : x + step] = cv.copyMakeBorder(m, 4, 4, 4, 4, cv.BORDER_REPLICATE)
        out["%s_%d_%d" % (id, j, i)] = [
            round(a, 7)
            for a in [
                (x + 5) / (w * step),
                1 - (y + 115) / (rows * step),
                (x + 115) / (w * step),
                1 - (y + 5) / (rows * step),
            ]
        ] + [int(np.mean(m))]
    cv.imwrite("assets/rooms.jpg", tex, [cv.IMWRITE_JPEG_QUALITY, 98])
    json.dump(out, open("assets/rooms.json", "w"), indent=0)
    print(
        len(data),
        "reference windows",
        np.percentile([v[-1] for v in out.values()], [5, 50, 75, 90, 98]),
    )


def signage():
    # Real motif of the eight green boards at the foot of the tree.
    for i, txt in enumerate(["LIFE Варшавская", "PIONEER", "С Новым\nгодом!"]):
        im = Image.new("RGB", (1400, 805), (52, 96, 85))
        d = ImageDraw.Draw(im)
        font = (
            "/System/Library/Fonts/Supplemental/"
            + ["Arial Bold.ttf", "Arial.ttf", "Times New Roman Italic.ttf"][i]
        )
        size = [140, 154, 242][i]
        f = ImageFont.truetype(font, size)
        c = (239, 239, 223)
        if i == 1:
            for j, H in enumerate([112, 190, 214, 265, 220, 170, 116]):
                d.rectangle((99 + j * 26, 487 - H, 111 + j * 26, 487), fill=c)
            txt = "P I O N E E R"
        bb = d.multiline_textbbox((0, 0), txt, font=f, spacing=-26, align="center")
        d.multiline_text(
            (round([700, 813, 700][i] - (bb[0] + bb[2]) / 2), round(402 - (bb[1] + bb[3]) / 2)),
            txt,
            font=f,
            fill=c,
            spacing=-26,
            align="center",
        )
        im.resize((1050, 604), Image.Resampling.LANCZOS).save(f"assets/band{i}.png")


if __name__ == "__main__":
    cam = json.load(open("work/cam.json"))
    crops(cam)
    signage()
