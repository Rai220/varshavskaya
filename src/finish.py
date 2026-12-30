from core import *


def flurries():
    # A thin fall of snow visible against the darker facades, as in B.
    mat("speck", "f8f7f0", 0.78, lit=0.27)
    mat("speckDark", "e5e3df", 0.7, lit=0.11)
    rnd = random.Random(179)
    U = rnd.uniform
    g = G()
    cams = [V(o.location) for o in S.objects if o.type == "CAMERA"]
    for i in range(14616):
        p = V((U(-23, 24), U(-48, 59), U(0.28, 13.62)))
        if abs(p.x) > 8.63 and -0.46 < p.y < 51.25:
            continue
        if any((p - c).length < 1.55 for c in cams):
            continue
        a = U(0.00085, 0.00305)
        dz = U(0.008, 0.030)
        q = p + V((U(-0.31, 0.21) * dz, U(-0.35, 0.27) * dz, -dz))
        g.rod(p, q, a, "speck" if i % 6 == 0 else "speckDark", 3, a * 0.43, False, False)
    obj = g.mesh("Редкий снег в свете фонарей", "11 • Снег в воздухе")
    obj.visible_shadow = False
    obj.visible_diffuse = False
    obj.visible_glossy = False
    obj.display_type = "BOUNDS"


def panorama():
    points = [
        (5.39, -31.62, 1.626, -6, "У входа"),
        (1.5, -9.61, 1.628, -6, "Перед ёлкой"),
        (5.7, 2.17, 1.613, -119, "У пекарни"),
        (-0.12, 16.8, 1.625, 182, "Середина аллеи"),
        (-0.17, 44.58, 1.59, 181, "У кофеен"),
    ]
    for j, (x, y, z, a, name) in enumerate(points, 1):
        c = D.cameras.new("360° • " + name)
        c.type = "PANO"
        c.panorama_type = "EQUIRECTANGULAR"
        c.clip_start = 0.046
        c.clip_end = 910
        c.display_size = 0.37
        o = addobj("360° • " + name, c, "00 • Ракурсы", (x, y, z), (pi * 0.5, 0, -radians(a)))
        o["Формат"] = "2:1"
        o["Направление"] = float(a)
        S.timeline_markers.new(o.name, frame=21 + j).camera = o
    S.frame_end = 26
