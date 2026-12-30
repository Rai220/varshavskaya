from unwrap import *

sol = json.load(open("work/site.json"))


def draw(k, cam, start, end, z0, z1, w, overlay=0, src=None):
    l1 = np.array([*start, z1])
    l2 = np.array([*end, z1])
    height = round(w * (z1 - z0) / np.linalg.norm(l2 - l1))
    pts = [l1, l2, [*end, z0], [*start, z0]]
    out = surface(k, pts, (w, height), cam, src)
    if overlay:
        out = grid(out, [0, np.linalg.norm(l2 - l1), z0, z1], w / np.linalg.norm(l2 - l1), k)
    return out


def test():
    c = sol["cameras"]["a0051"]
    save(
        "Aupper",
        np.hstack(
            (
                draw("a0051", c, [-38, 21.17], [-11.92, 21.17], 5, 79, 460),
                draw("a0051", c, [-11.92, 21.17], [-11.92, 47], 5, 79, 456)[:1305],
            )
        ),
    )
    c = sol["cameras"]["a0393"]
    save("Ar", draw("a0393", c, [12.1, 21.4], [38.1, 21.4], 5, 33, 630))
    save("Aback", draw("c0000", pose("c0000", -0.23, 44.7, 1.58), [-25, 94.1], [27, 94.1], 0, 38, 1300))
    c = pose("a0195", 5, -39, 1.6, -134.65)
    # x axis a@213.79, tangent -19.56,-18.3 points right to left if facing NE?
    for v in [-135, -136, -134]:
        c[3] = v
        print(
            pred(
                c, [(-25.7, -86.25, 82), (-44.22, -66.48, 82), (-44.22, -66.48, 0), (-25.7, -86.25, 0)]
            )
        )
    c = pose("b0444", 5, -2, 1.6, -153.86)
    print(pred(c, [(-25.7, -86.25, 82), (-44.22, -66.48, 82), (-44.22, -66.48, 0), (-25.7, -86.25, 0)]))


if __name__ == "__main__":
    test()
