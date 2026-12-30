"""Small raised lettering and cut vinyl from legible parts of the recordings."""

from core import *


def lettering(g, string, m, center, depth, z, w, h, col, extr=0.017, face="Arial Bold.ttf"):
    fontPath = "/System/Library/Fonts/Supplemental/" + face
    data = D.curves.new("Текст • " + string, "FONT")
    data.body = string
    data.align_x = "CENTER"
    data.align_y = "CENTER"
    data.extrude = extr
    data.bevel_depth = 0.003
    data.bevel_resolution = 2
    data.resolution_u = 7
    if os.path.isfile(fontPath):
        data.font = D.fonts.load(fontPath, check_existing=True)
    tmp = addobj("буквы", data, col)
    deps = bpy.context.evaluated_depsgraph_get()
    mesh = D.meshes.new_from_object(
        tmp.evaluated_get(deps), preserve_all_data_layers=False, depsgraph=deps
    )
    D.objects.remove(tmp, do_unlink=True)
    D.curves.remove(data)
    arr = np.empty(len(mesh.vertices) * 3, dtype="f")
    mesh.vertices.foreach_get("co", arr)
    arr = arr.reshape(-1, 3)
    height = np.ptp(arr[:, 1])
    if height < 0.01:
        return
    arr[:, 0] = (arr[:, 0] - np.mean([arr[:, 0].min(), arr[:, 0].max()])) * w / np.ptp(arr[:, 0])
    arr[:, 1] = (arr[:, 1] - np.mean([arr[:, 1].min(), arr[:, 1].max()])) * h / height
    mesh.vertices.foreach_set("co", arr.ravel())
    mesh.materials.clear()
    mesh.materials.append(M[m])
    obj = addobj("Вывеска • " + string, mesh, col, g.world(center, depth, z), (pi / 2, 0, g.r))
    return obj


def signs():
    a = group("Вывески • объёмные", "02 • Магазины")
    for k, c, l in [
        ("neonMint", "37ffb7", 3.4),
        ("pearlLight", "c2fff0", 2.85),
        ("bakeryLight", "acbaff", 3.37),
        ("logoWarm", "ffe686", 3.23),
        ("paper", "eeeeef", 0.45),
    ]:
        mat(k, c, 0.32, lit=l)
    g = G((-8.70, 0, 0), pi / 2)
    # illuminated light box and the projecting cross
    g.box(3.55, -0.019, 3.277, 4.993, 0.071, 0.526, "forest")
    g.box(3.55, -0.053, 3.275, 4.937, 0.028, 0.478, "sea")

    def cross(x, y, z, l, m):
        for a, b in [(l, 0.317 * l), (0.317 * l, l)]:
            g.box(x, y, z, a, 0.058, b, m)

    cross(3.142, -0.093, 3.273, 0.422, "pearlLight")
    lettering(g, "АПТЕКИ", "pearlLight", 2.135, -0.114, 3.257, 1.405, 0.286, a)
    lettering(g, "ГОРЗДРАВ", "pearlLight", 4.552, -0.114, 3.257, 2.102, 0.294, a)
    g.box(6.687, -0.305, 3.23, 0.074, 0.561, 0.124, "carbon")
    for y, z in [(0.662, 0.21), (0.21, 0.662)]:
        g.box(6.687, -0.575, 3.257, 0.157, y, z, "neonMint")
        g.box(6.687, -0.575, 3.257, 0.173, y * 0.83, z * 0.83, "pearlLight")
    for c in [1.16, 5.97]:
        light(a, "Зелёный рефлекс", "POINT", g.world(c, -0.274, 3.34), 8.5, "31ffb4", 0.37)
    light(a, "Крест • свечение", "POINT", g.world(6.69, -0.433, 3.21), 28, "25ffa8", 0.25)
    g.mesh("Горздрав • световой короб", a, 0.008)
    g = G((8.7, 51.22, 0), -pi / 2)
    center = 51.22 - (7.69 + 13.41) / 2
    g.box(center, -0.039, 3.277, 5.624, 0.079, 0.569, "ink")
    g.box(center, -0.089, 3.277, 4.37, 0.074, 0.513, "bluebox")
    lettering(g, "КАФЕ ПЕКАРНЯ", "bakeryLight", center, -0.141, 3.268, 3.935, 0.323, a)
    # Black aluminium entry plates and hours on the doors.
    for u in [44.256, 9.48, 22.02]:
        g.box(u, -0.05, 1.64, 0.292, 0.057, 0.375, "brass")
        for j in range(4):
            g.box(u, -0.082, 1.721 - 0.051 * j, 0.16, 0.011, 0.012, "silver")
    g.mesh("Пекарня • световой короб", a, 0.006)
    # Brand-independent details behind the window reveal. Each box is recessed
    # between the actual facade uprights, never in front of a structural pier.
    green = G((8.7, 51.22, 0), -pi / 2)
    rnd = random.Random(461)
    for i in range(4):
        u = 51.22 - 6.24 + (i + 0.5) * 1.3125
        green.box(u, 0.049, 0.523, 1.077, 0.146, 0.135, "corten")
        green.box(u, 0.053, 0.584, 1.076, 0.12, 0.027, "cocoa")
        for j in range(63):
            x = u + rnd.uniform(-0.53, 0.53)
            dy = rnd.uniform(0.036, 0.08)
            green.rod(
                (x, dy, 0.568),
                (
                    x + rnd.uniform(-0.051, 0.054),
                    dy + rnd.uniform(-0.042, 0.052),
                    rnd.uniform(0.606, 0.832),
                ),
                0.011,
                rnd.choice(["needles1", "needles2", "needles3", "needles4"]),
                4,
                0.00087,
                False,
                False,
            )
    green.mesh("Пекарня • кашпо у стекла", a)
    for f in list(D.fonts):
        if f.users == 0 and f.filepath and f.filepath != "<builtin>":
            D.fonts.remove(f)
    status("Signage")


def make():
    mat("forest", "033e34", 0.267, 0.26)
    mat("sea", "077862", 0.336, 0.06, lit=0.29)
    mat("bluebox", "182343", 0.239, 0.2)
    signs()
