from measure import *

# landmark coordinates are in 540x960 overview images
angles = json.load(open("work/ang.json"))


def pose(k, x, y, z=1.60, az=None, el=None, tw=None):
    a, b, c = angles[k]
    return np.array(
        [x, y, z, a if az == None else az, b if el == None else el, c if tw == None else tw, F], float
    )


def measure(cam, pts, along=2, val=0):
    return (unproj(np.array(pts) * 2, cam, along, val)).round(2)


def pred(cam, pts):
    return (project(pts, cam) * 0.5).round(1)


if __name__ == "__main__":
    for k, x, y, p in [
        ("a0024", 2.0, -40, [(96, 710), (466, 696), (295, 705), (300, 804), (132, 824), (388, 693)]),
        ("a0018", 2.0, -40, [(82, 653), (452, 645), (266, 650), (276, 740), (115, 759)]),
        ("a0051", 2.0, -40, [(153, 862), (357, 848), (370, 970)]),
        ("a0393", 2.0, -38, [(252, 370), (65, 372), (24, 472), (432, 509)]),
        ("b0015", 4.0, -2, [(275, 542), (355, 594)]),
        ("c0180", -1.0, 47.0, [(94, 554), (398, 568), (233, 550), (49, 575)]),
    ]:
        c = pose(k, x, y)
        print(k, c[3:6], measure(c, p))
        print(
            "corners + tree + roof",
            pred(
                c,
                [
                    (-8.6, 0, 5.5),
                    (8.6, 0, 5.5),
                    (-3, 6, 6),
                    (-12.4, 21, 76),
                    (-12.4, 46.6, 76),
                    (12.4, 21, 76),
                ],
            ),
        )
