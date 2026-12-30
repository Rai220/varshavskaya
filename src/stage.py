from core import *


def snow():
    mt = mat("snow", "e9eef6", 0.69, spec=0.31, title="Снег • следы с трёх видео / гранит")
    t = mt.node_tree
    b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    xyz = N(t, "ShaderNodeTexCoord", (-2280, -140)).outputs["Object"]
    mask = N(t, "ShaderNodeVertexColor", (-2180, 640), "Пешеходы • мощение • гранит")
    mask.layer_name = "Зима"
    split = N(t, "ShaderNodeSeparateColor", (-1930, 620))
    val(split.inputs[0], mask.outputs[0])
    wear, pave, stone = split.outputs[:3]

    def sc(v, k, loc):
        n = N(t, "ShaderNodeVectorMath", loc)
        n.operation = "MULTIPLY"
        val(n.inputs[0], v)
        val(n.inputs[1], k)
        return n.outputs[0]

    coords = sc(xyz, (1 / 6, 1 / 12, 1), (-1940, 180))
    patches = tex(t, "traces.png", (-1700, 170), coords, True)
    sep = N(t, "ShaderNodeSeparateColor", (-1400, 160))
    val(sep.inputs[0], patches)
    track, edge, fine = sep.outputs[:3]
    rock = tex(t, "granite.png", (-1710, -380), sc(xyz, (1 / 4.8, 1 / 4.8, 1), (-1950, -380)), True)
    na = noise(t, xyz, 3.7, (-1930, -730), 4)
    micro = noise(t, xyz, 121, (-1680, -770), 2, 0.6)
    path = ramp(
        t,
        track,
        [(0.0, "474747"), (0.32, "82786a"), (0.59, "c5c5bc"), (0.8, "e7e5df"), (1, "fbfbfa")],
        (-1100, 410),
    )
    clean = ramp(t, fine, [(0.08, "bec5cf"), (0.61, "e6ebf2"), (0.96, "fcfdff")], (-1100, 45))
    top = mix(t, clean, path, wear, (-810, 450))
    bcolor = mix(t, color("494748"), color("bdad98"), stone, (-1100, 730))
    road = mix(t, bcolor, rock, 0.91, (-850, 725), "MULTIPLY")

    def mul(a, b, l):
        return mathnode(t, "MULTIPLY", a, b, l)

    def plus(a, b, l):
        return mathnode(t, "ADD", a, b, l)

    rim = plus(mul(pave, 1.27, (-1090, 1070)), mul(edge, -0.92, (-1070, 900)), (-770, 1000))
    show = mul(plus(rim, -0.33, (-555, 975)), 2.42, (-360, 921))
    show.node.use_clamp = True
    val(b.inputs["Base Color"], mix(t, top, road, show, (-125, 516)))
    val(b.inputs["Roughness"], plus(mul(show, -0.37, (-205, 782)), 0.736, (2, 751)))
    terrain = mix(t, fine, track, wear, (-805, -140))
    bank = mix(t, terrain, edge, pave, (-599, -188))
    height = mix(t, bank, rock, show, (-373, -221))
    v = plus(mul(height, 0.9, (-333, -420)), mul(micro, 0.25, (-1056, -680)), (-134, -387))
    bump(t, b, v, 0.016, 0.55, (65, -360))


def palette():
    for key, h, r, m in [
        ("carbon", "202530", 0.38, 0.42),
        ("aluminium", "64676a", 0.39, 0.76),
        ("black", "111318", 0.48, 0.22),
        ("brass", "b99256", 0.34, 0.57),
        ("steel", "36383a", 0.33, 0.75),
        ("grey", "55595f", 0.78, 0.12),
        ("metal", "949895", 0.27, 0.78),
        ("sill", "353539", 0.42, 0.44),
        ("glass", "263045", 0.22, 0.40),
        ("dark", "22232a", 0.52, 0.15),
        ("warmdark", "474143", 0.68, 0.19),
        ("stone", "aba499", 0.74, 0.0),
        ("recess", "38363a", 0.67, 0.12),
        ("air", "7c8085", 0.36, 0.54),
        ("airt", "565860", 0.54, 0.48),
        ("ochre", "c19e6d", 0.63, 0),
        ("bronze", "b86528", 0.43, 0.26),
        ("gold", "c39859", 0.54, 0.35),
        ("ribbon", "e6dfd0", 0.45, 0.16),
        ("pine", "594736", 0.73, 0),
        ("cocoa", "554439", 0.74, 0.0),
        ("wall", "dfd6c8", 0.55, 0.14),
        ("cap", "e1e2db", 0.47, 0.18),
        ("ink", "0e1015", 0.39, 0.16),
        ("silver", "a4aaa9", 0.24, 0.83),
        ("screen", "272e31", 0.63, 0.08),
        ("mute", "676569", 0.61, 0.0),
        ("iron", "302f2c", 0.38, 0.63),
        ("clay", "91715b", 0.70, 0),
        ("ceramic", "bbbbb5", 0.66, 0.03),
        ("rubber", "161618", 0.66, 0),
    ]:
        mat(key, h, r, m)
    for i, h in enumerate(["bfb9ae", "bcb6ab", "b9b4ae", "c4bfb8", "bdb5ab", "c6bfb3", "bababa"]):
        mat("lime" + str(i), h, 0.52, 0.07, texnoise=(2.8, 0.075))
    for i, h in enumerate(
        [
            "aaa197",
            "979492",
            "c4bcb0",
            "bdb8b0",
            "9b8773",
            "ccc4bb",
            "b4a798",
            "bcb39e",
            "91826b",
            "887566",
            "6f655b",
            "aa906f",
            "b9a887",
            "83715c",
            "a58f75",
            "958268",
        ]
    ):
        mat("brick" + str(i), h, 0.69, 0.06)
    mat("drift", "edf2fa", 0.73, texnoise=(3, 0.09), depth=(98, 0.004, 0.54), title="Снег • свежий")
    mat("rime", "dee3e9", 0.81, texnoise=(7, 0.15), depth=(58, 0.007, 0.4))
    mat("flake", "f2f4fa", 0.63)
    mat("bark", "65554b", 0.89, texnoise=(11, 0.68), depth=(36, 0.007, 0.55))
    mat("twig", "574638", 0.78, texnoise=(22, 0.33))
    mat("ash", "938070", 0.86, texnoise=(34, 0.51))
    mat("shale", "474341", 0.84, texnoise=(2, 0.66), depth=(7, 0.085, 0.72))
    mat("corten", "755749", 0.46, 0.16, texnoise=(6, 0.48), depth=(22, 0.003, 0.4))
    mat("wood", "786054", 0.66, texnoise=(4, 0.56), depth=(16, 0.004, 0.52))
    mat("ice", "e8e9eb", 0.36, 0.0, texnoise=(3, 0.11), depth=(110, 0.004, 0.4))
    for name, c, v in [
        ("diode", "fff2d1", 19),
        ("lemon", "ffe590", 10),
        ("lamp", "fff0ce", 42),
        ("pale", "e5edff", 28),
        ("mist", "f2d6ad", 3.6),
        ("skyblue", "c8e8fa", 4),
        ("split", "ffe0a2", 27),
        ("tip", "fb1e15", 13),
        ("glow", "ffb867", 8),
        ("gilt", "ffdf9a", 23),
        ("dimlit", "ecdbb9", 1.55),
    ]:
        mat(name, c, 0.36, 0, lit=v)
    image_mat("rooms", "rooms.jpg", "505158", 0.24, 0.14, 0.50, 1.49, 0.19, 0.33, 0.05)
    image_mat("offices", "rooms.jpg", "4a4a4c", 0.31, 0.16, 0.43, 1.49, 0.19, 0.28, 0.03)
    for f in sorted(AS.glob("*_face.jpg")):
        n = f.stem[:-5]
        strength = {
            "city": 0.87,
            "cross": 0.49,
            "ozon": 1.12,
            "amber": 1.2,
            "clinic": 0.92,
            "stol": 1.12,
            "counter": 1.08,
            "bread": 0.96,
            "cafe": 0.68,
            "red": 0.79,
            "garland": 0.89,
            "surf": 0.76,
            "pink": 0.66,
            "entry": 0.59,
            "cofix": 0.87,
            "meat": 0.88,
            "sushi": 0.82,
        }.get(n, 0.8)
        image_mat("face_" + n, f.name, "735745", 0.15, 0.105, strength, 0.78, 0.54, 0.6, 0.11)
        powr = {
            "entry": 0,
            "cross": 0.1,
            "city": 4.4,
            "bread": 6.7,
            "counter": 6.1,
            "stol": 4.9,
            "clinic": 2.2,
            "amber": 3.7,
            "surf": 6.2,
            "ozon": 5.1,
            "sushi": 6.25,
            "cofix": 2.88,
        }.get(n, 4.8)
        image_mat("sign_" + n, n + "_sign.jpg", "3a3d4c", 0.27, 0.08, 0.56, powr, 0.29, 0.38)
    for i in range(3):
        image_mat("print" + str(i), "band%d.png" % i, "356255", 0.62, 0.84, 0.16, 0, spec=0.24)
    snow()


def terrain():
    a = np.load(AS / "ground.npz")
    u, v = a["x"], a["y"]
    h, w = len(v), len(u)
    xx, yy = np.meshgrid(u, v)
    vs = np.stack((xx, yy, a["z"]), axis=-1).reshape(-1, 3)
    k = np.arange(w * h, dtype=np.int32).reshape(h, w)[:-1, :-1].ravel()
    fs = np.stack((k, k + 1, k + w + 1, k + w), axis=1)
    o = array_geo(
        "Снежный покров • дорожки, сугробы и следы",
        "01 • Бульвар / снег",
        vs,
        fs,
        ["snow"],
        smooth=True,
    )
    layer = o.data.color_attributes.new("Зима", "BYTE_COLOR", "POINT")
    mask = np.ones((len(vs), 4), dtype="f")
    mask[:, :3] = a["surface"].reshape(-1, 3)
    layer.data.foreach_set("color", mask.ravel())
    o["Материал"] = "R  следы   G  открытая брусчатка   B  оттенок камня"
    status("Snow surface %d quads" % len(fs))


def night():
    w = D.worlds.new("Декабрь • свет города")
    S.world = w
    w.use_nodes = True
    t = w.node_tree
    t.nodes.clear()
    out = N(t, "ShaderNodeOutputWorld", (460, 120))
    cam = N(t, "ShaderNodeLightPath", (-980, 440))
    tc = N(t, "ShaderNodeTexCoord", (-1520, -400))
    v = tc.outputs["Normal"]
    nz = noise(t, v, 2.7, (-1210, -405), 6, 0.63)
    cloud = ramp(t, nz, [(0.2, "5a5145"), (0.48, "433a35"), (0.77, "393532")], (-925, -420))
    vert = N(t, "ShaderNodeSeparateXYZ", (-1230, -790))
    val(vert.inputs[0], v)
    angle = mathnode(t, "MULTIPLY", vert.outputs[2], -2, (-1020, -660), True)
    vis = mix(t, color("584d43"), cloud, angle, (-481, -290))
    sky = N(t, "ShaderNodeBackground", (-143, 60))
    val(sky.inputs[0], vis)
    val(sky.inputs[1], 0.97)
    amb = N(t, "ShaderNodeBackground", (-135, 270))
    val(amb.inputs[0], color("e7e8eb"))
    val(amb.inputs[1], 0.497)
    select = N(t, "ShaderNodeMixShader", (181, 195))
    path = mathnode(
        t, "MAXIMUM", cam.outputs["Is Camera Ray"], cam.outputs["Is Glossy Ray"], (-522, 342)
    )
    for x, y in zip(select.inputs, [path, amb.outputs[0], sky.outputs[0]]):
        val(x, y)
    val(out.inputs["Surface"], select.outputs[0])


def setup():
    S.name = "Варшавская • зимний вечер"
    S.render.engine = "CYCLES"
    S.cycles.max_bounces = 5
    S.cycles.diffuse_bounces = 2
    S.cycles.glossy_bounces = 3
    S.cycles.transparent_max_bounces = 5
    S.cycles.transmission_bounces = 3
    S.cycles.sample_clamp_indirect = 3.0
    S.cycles.use_light_tree = True
    S.cycles.samples = 80
    S.cycles.preview_samples = 16
    S.cycles.use_denoising = True
    S.cycles.use_preview_denoising = True
    S.cycles.adaptive_threshold = 0.015
    S.cycles.seed = 4827
    S.render.resolution_percentage = 100
    S.render.resolution_x = 1920
    S.render.resolution_y = 1280
    S.render.image_settings.file_format = "PNG"
    S.render.image_settings.color_mode = "RGB"
    S.render.film_transparent = False
    S.render.image_settings.color_depth = "8"
    S.render.fps = 24
    S.unit_settings.system = "METRIC"
    S.unit_settings.scale_length = 1.0
    S.view_settings.view_transform = "AgX"
    S.view_settings.look = "AgX - Medium High Contrast"
    S.view_settings.exposure = 0.45
    S.render.use_file_extension = True
    S.render.filepath = "//views/"
    night()
    import optics

    optics.compose(S)


def device():
    p = bpy.context.preferences.addons["cycles"].preferences
    try:
        p.compute_device_type = "METAL"
        devices = p.get_devices_for_type("METAL")
        if any(d.type == "METAL" for d in devices):
            for d in devices:
                d.use = d.type == "METAL"
            S.cycles.device = "GPU"
            return
    except (RuntimeError, TypeError):
        pass
    S.cycles.device = "CPU"


def cameras():
    data = json.load(open(AS / "cam.json"))

    def cam(name, loc, view, lens, fmt="3:2", frame=None, source=None):
        c = D.cameras.new(name)
        c.type = "PERSP"
        c.lens = lens
        c.sensor_width = 36
        c.sensor_height = 36
        c.sensor_fit = "AUTO"
        c.clip_start = 0.04
        c.clip_end = 980
        c.display_size = 0.42
        c.passepartout_alpha = 1
        o = addobj(name, c, "00 • Ракурсы", loc)
        o.rotation_euler = view
        o["Формат"] = fmt
        if source:
            o["Исходник"] = source
        if frame:
            mk = S.timeline_markers.new(name, frame=frame)
            mk.camera = o
        return o

    def shot(key, name, num):
        x, y, z, a, h, t, f = data[key]
        file = {"a": "171753", "b": "171844", "c": "172023"}[key[0]]
        return cam(
            name,
            (x, y, z),
            Euler((pi / 2 + radians(h), 0, -radians(a)))
            .to_matrix()
            .__matmul__(Matrix.Rotation(radians(t), 3, "Z"))
            .to_euler(),
            f * 36 / 1920,
            "9:16",
            num,
            "20261212_" + file + ".mp4 / кадр " + str(int(key[1:])),
        )

    def wide(name, co, target, lens, frame):
        return cam(
            name, co, (V(target) - V(co)).to_track_quat("-Z", "Y").to_euler(), lens, "3:2", frame
        )

    wide("01 • Аллея", (0.78, -11.59, 1.59), (0.71, 1.2, 3.37), 21.8, 1)
    wide("02 • У пекарни", (-2.25, 15.6, 1.56), (5.2, 1.84, 2.53), 25, 2)
    wide("03 • Вечерний проход", (1.13, 41.7, 1.6), (0.05, 13, 4.6), 24, 3)
    wide("04 • Площадь", (5.68, 4.86, 1.51), (-0.11, -2.85, 3.15), 22.4, 4)
    wide("05 • От ёлки", (5.52, 1.16, 1.63), (7.33, 7.71, 2.27), 24, 5)
    wide("06 • Кофейни", (-1.84, 48.19, 1.58), (5.81, 36.3, 2.43), 25.6, 6)
    wide("07 • Под башнями", (5.59, -33.8, 1.59), (-0.65, 3.3, 18.96), 17.12, 7)
    wide("08 • Со стороны аптеки", (-7.08, -3.71, 1.57), (3.77, 1.29, 2.91), 21.5, 8)
    wide("09 • Зимние огни", (5.86, 37.0, 1.61), (4.8, 14.1, 3.41), 27.3, 9)
    wide("10 • Бульвар", (6.14, -21.78, 1.69), (-0.31, 4.34, 4.26), 28.8, 10)
    for k, n, fr in [
        ("a0012", "A • 00.40 / аллея", 11),
        ("a0051", "A • 01.70 / башни", 12),
        ("a0195", "A • 06.50 / через дорогу", 13),
        ("a0393", "A • 13.10 / к булочной", 14),
        ("b0015", "B • 00.50 / ёлка", 15),
        ("b0444", "B • 14.80 / север", 16),
        ("b0648", "B • 21.60 / площадь", 17),
        ("b1290", "B • 43.00 / украшения", 18),
        ("c0180", "C • 06.00 / назад", 19),
        ("b0216", "B • 07.20 / пекарня", 20),
        ("c0093", "C • 03.10 / Cofix", 21),
    ]:
        shot(k, n, fr)
    S.frame_start = 1
    S.frame_end = 21
    S.frame_set(1)
    S.camera = D.objects["01 • Аллея"]
