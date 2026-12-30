"""Add a native editable winter scene. Run on the original .blend or from pack.py.
No frame callbacks, add-ons, text scripts or trusted auto-run settings are needed at playback.
"""

import os, sys, math
from pathlib import Path
import bpy, numpy as np
from mathutils import Vector as V

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from core import D, addobj, mat, status
import optics, stage

FPS = 24
CYCLE = 64 * FPS
SOURCE = D.scenes["01 • Бульвар"]


class Graph:
    def __init__(self, name):
        t = self.tree = D.node_groups.new(name, "GeometryNodeTree")
        self.inputs = {}
        self.levels = {}
        self.h = {}
        t.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        t.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        t.is_modifier = True
        self.inp = t.nodes.new("NodeGroupInput")
        self.out = t.nodes.new("NodeGroupOutput")
        self.inp.location = (-400, 0)
        self.geo = self.inp.outputs["Geometry"]

    def slider(self, n, value, mn=0.0, mx=3.0, desc=""):
        a = self.tree.interface.new_socket(name=n, in_out="INPUT", socket_type="NodeSocketFloat")
        a.min_value = mn
        a.max_value = mx
        a.default_value = value
        a.description = desc
        self.inputs[n] = a.identifier
        return self.inp.outputs[n]

    def val(self, s, v):
        if hasattr(v, "node"):
            self.tree.links.new(v, s)
        else:
            s.default_value = v

    def node(self, ty, **kw):
        n = self.tree.nodes.new(ty)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def math(self, op, *args):
        n = self.node("ShaderNodeMath", operation=op)
        n.hide = True
        for k, v in enumerate(args):
            self.val(n.inputs[k], v)
        return n.outputs[0]

    def mul(self, a, b):
        return self.math("MULTIPLY", a, b)

    def add(self, *args):
        val = args[0]
        for b in args[1:]:
            val = self.math("ADD", val, b)
        return val

    def sin(self, t, cycles, phase=0.0):
        angle = self.mul(t, cycles)
        if phase != 0.0:
            angle = self.add(angle, phase)
        return self.math("SINE", angle)

    def vec(self, *args):
        n = self.node("ShaderNodeCombineXYZ")
        for k, v in enumerate(args):
            self.val(n.inputs[k], v)
        return n.outputs[0]

    def parts(self, vec):
        n = self.node("ShaderNodeSeparateXYZ")
        self.val(n.inputs[0], vec)
        return n.outputs[:3]

    def attr(self, key, kind="FLOAT"):
        n = self.node("GeometryNodeInputNamedAttribute", data_type=kind)
        self.val(n.inputs["Name"], key)
        return n.outputs["Attribute"]

    def clock(self):
        n = self.node("GeometryNodeInputSceneTime")
        sec = self.mul(self.add(n.outputs["Frame"], -1), 1 / FPS)
        return sec, self.mul(sec, math.tau / 64.0)

    def done(self, v):
        self.val(self.out.inputs["Geometry"], v)

        def rank(n):
            if n not in self.levels:
                self.levels[n] = 1 + max([rank(l.from_node) for i in n.inputs for l in i.links] or [-1])
            return self.levels[n]

        for n in self.tree.nodes:
            col = rank(n)
            count = self.h.get(col, 0.0)
            n.location = (216 * col, -count)
            self.h[col] = count + (83 if n.hide else 336)
        return self

    def apply(self, o, name, settings=None):
        m = o.modifiers.new(name, "NODES")
        m.node_group = self.tree
        for n, v in (settings or {}).items():
            getattr(m.properties.inputs, self.inputs[n]).value = float(v)
        return m


def blizzard():
    g = Graph("Варшавская • Снегопад в объёме")
    density = g.slider("Плотность", 0.74, 0.0, 1.0, "Доля видимых частиц")
    wind = g.slider(
        "Ветер", 1.0, -2.0, 2.0, "Горизонтальный перенос. Отрицательное значение разворачивает поток."
    )
    gust = g.slider("Порывы", 1.0, 0.0, 2.0)
    size = g.slider("Размер", 1.0, 0.2, 2.8)
    speed = g.slider("Скорость падения", 1.0, 0.12, 2.0)
    seconds, t = g.clock()
    x, y, z = g.parts(g.node("GeometryNodeInputPosition").outputs[0])
    phase, rate, radius = g.parts(g.attr("Разброс", "FLOAT_VECTOR"))
    selected = g.math("LESS_THAN", g.attr("Выбор"), density)
    a = g.mul(g.sin(t, 5, 0.6), 0.74)
    b = g.mul(g.sin(t, 12, 1.13), 0.198)
    drift = g.add(g.mul(seconds, 1.5), g.mul(g.add(a, b), gust))
    dx = g.mul(wind, g.add(drift, g.mul(g.sin(t, 18, phase), 0.106)))
    dy = g.add(
        g.mul(g.mul(g.sin(t, 3, 1.2), 1.63), wind),
        g.mul(g.sin(t, 17, phase), 0.141),
        g.mul(g.sin(t, 11), 0.263),
    )
    xx = g.add(g.math("FLOORED_MODULO", g.add(x, 48.0, dx), 96.0), -48.0)
    yy = g.add(y, dy)
    dz = g.mul(g.mul(rate, speed), seconds)
    zz = g.math("FLOORED_MODULO", g.add(z, g.mul(-1.0, dz), g.mul(g.sin(t, 21, phase), 0.044)), 18.0)
    under = g.mul(
        g.math("GREATER_THAN", g.math("ABSOLUTE", xx), 8.22), g.math("GREATER_THAN", yy, -0.46)
    )
    under = g.mul(under, g.math("LESS_THAN", yy, 51.6))
    under = g.mul(under, g.math("LESS_THAN", zz, 5.93))
    active = g.mul(selected, g.math("LESS_THAN", under, 0.5))
    # Conversion and selection evaluate in the seed domain. Particle centres wrap
    # continuously and one Cycles point cloud replaces individual mesh instances.
    flake = mat("native snow", "eff7ff", 0.73, lit=0.69, title="Снежинка • рассеянный свет")
    cloud = g.node("GeometryNodeMeshToPoints", mode="VERTICES")
    g.val(cloud.inputs["Mesh"], g.geo)
    g.val(cloud.inputs["Selection"], active)
    g.val(cloud.inputs["Position"], g.vec(xx, yy, zz))
    g.val(cloud.inputs["Radius"], g.mul(g.mul(radius, size), 1.062))
    material = g.node("GeometryNodeSetMaterial")
    g.val(material.inputs["Geometry"], cloud.outputs["Points"])
    g.val(material.inputs["Material"], flake)
    return g.done(material.outputs["Geometry"])


def windtree():
    g = Graph("Варшавская • Гибкие стволы и кроны")
    strength = g.slider("Ветер", 1.0, -2.4, 2.4)
    vx = g.slider("Местная X", 0.1, -1.0, 1.0)
    vy = g.slider("Местная Y", 0.1, -1.0, 1.0)
    h = g.slider("Высота растения", 4.0, 0.12, 7.0)
    delay = g.slider("Фаза", 0.0, -180.0, 180.0)
    _, t = g.clock()
    px, py, z = g.parts(g.node("GeometryNodeInputPosition").outputs[0])
    u = g.math("DIVIDE", g.math("MAXIMUM", g.add(z, -0.145), 0.0), h)
    flex = g.mul(u, u)
    exposed = g.add(0.72, g.mul(0.36, g.sin(t, 5, 2.16)), g.mul(0.19, g.sin(t, 12, 2.71)))
    s = g.mul(flex, strength)
    sway = g.mul(
        g.add(
            exposed,
            g.mul(0.35, g.sin(t, 19, delay)),
            g.mul(0.17, g.sin(t, 31, g.add(delay, g.mul(z, 1.45), px, py))),
        ),
        s,
    )
    twist = g.mul(s, g.mul(0.32, g.sin(t, 11, delay)))
    bend = g.vec(
        g.add(g.mul(sway, vx), g.mul(-1.0, g.mul(twist, vy))),
        g.add(g.mul(sway, vy), g.mul(twist, vx)),
        g.mul(-0.012, g.mul(sway, sway)),
    )
    n = g.node("GeometryNodeSetPosition")
    g.val(n.inputs["Geometry"], g.geo)
    g.val(n.inputs["Offset"], bend)
    return g.done(n.outputs[0])


def spawn(s, col):
    count = 163840
    rng = np.random.default_rng(1940)
    xyz = rng.uniform([-48.0, -52.0, 0], [48.0, 75.0, 18.0], size=(count, 3)).astype("f")
    me = D.meshes.new("Снег • исходные точки")
    me.vertices.add(count)
    me.vertices.foreach_set("co", xyz.ravel())
    at = me.attributes.new("Разброс", "FLOAT_VECTOR", "POINT")
    spread = np.column_stack(
        [
            rng.uniform(0, math.tau, count),
            rng.choice([18 / 64 * 2, 18 / 64 * 3, 18 / 64 * 4, 18 / 64 * 5], count),
            0.0025 + 0.0071 * rng.uniform(size=count) ** 2,
        ]
    ).astype("f")
    at.data.foreach_set("vector", spread.ravel())
    choose = me.attributes.new("Выбор", "FLOAT", "POINT")
    choose.data.foreach_set("value", rng.random(count, dtype="f"))
    me.update()
    snow = addobj("01 • Снегопад — настройки в модификаторе", me, col)
    snow.visible_shadow = False
    snow.visible_glossy = False
    snow.visible_diffuse = False
    g = blizzard()
    g.apply(snow, "Погода")
    snow["Период"] = "64 с • непрерывный цикл при исходных параметрах"
    return snow


def plants(s, col):
    g = windtree()
    num = 0
    for c in SOURCE.collection.children:
        if not c.name.startswith(("08 • Посадки / деревья", "08 • Посадки / кусты")):
            continue
        isTree = "деревья" in c.name
        for src in c.objects:
            o = src.copy()
            o.name = "Ветер • " + src.name
            col.objects.link(o)
            h = max(float(pt[2]) for pt in o.bound_box)
            # Convert world wind to local object axes while respecting the mesh instance scale.
            w = V((1.0, -0.22, 0.0)) * (0.209 if isTree else 0.114)
            v = src.matrix_world.inverted().to_3x3() @ w
            g.apply(
                o,
                "Порывы ветра",
                {
                    "Местная X": v.x,
                    "Местная Y": v.y,
                    "Высота растения": h,
                    "Фаза": -0.291 * src.location.x + 0.094 * src.location.y,
                },
            )
            num += 1
    status("Bending stems " + str(num))


def twinkle(s, col):
    orig = D.collections["05 • Новогодняя ель"]
    # Static supporting geometry is shared. Only the garlands need different materials.
    for o in orig.objects:
        col.objects.link(o)
    for ch in orig.children:
        if not ch.name.startswith("Электрогирлянды"):
            col.children.link(ch)
            continue
        for src in ch.objects:
            if not src.name.startswith("Тёплые лампочки"):
                col.objects.link(src)
                continue
            o = src.copy()
            o.data = src.data.copy()
            o.name = "Освещение • огни на ели"
            col.objects.link(o)
            for i, old in enumerate(list(o.data.materials)):
                m = old.copy()
                m.name = "Мерцание • " + old.name
                o.data.materials[i] = m
                bs = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
                node = bs.inputs["Emission Strength"]
                origin = node.default_value
                for k in range(0, CYCLE + 1, 12):
                    phi = math.tau * k / CYCLE
                    node.default_value = origin * (
                        0.89
                        + 0.27 * math.cos((8 + 2 * i) * phi + i * 1.3)
                        + 0.10 * math.sin((17 + i) * phi + i * 0.85)
                    )
                    node.keyframe_insert(data_path="default_value", frame=k + 1)


def vehicles(col):
    for j, (typ, y, travel) in enumerate([("sedan", 76.6, 1), ("SUV", 79.9, -1)]):
        car = next(o for o in D.collections["09 • Парковка"].objects if typ in o.name)
        for i in range(2):
            ob = car.copy()
            ob.name = "Проезд • " + typ
            col.objects.link(ob)
            ob.rotation_euler = (0, 0, math.pi * travel / 2)
            # Cars are on separate lanes beyond the pedestrian part.
            for f in [0, 32 * FPS, 64 * FPS]:
                ob.location = (travel * (-143 + f * 286 / CYCLE + i * 154), y, 0.093)
                ob.keyframe_insert("location", frame=f + 1)
            action = ob.animation_data.action
            for layer in action.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        for fc in bag.fcurves:
                            for point in fc.keyframe_points:
                                point.interpolation = "LINEAR"


def install():
    assert not any(q.name.startswith("05 • Живой") for q in D.scenes)
    s = D.scenes.new("05 • Живой бульвар")
    for c in SOURCE.collection.children:
        if not c.name.startswith(
            (
                "11 • Снег",
                "08 • Посадки / кусты",
                "08 • Посадки / деревья",
                "05 • Новогодняя",
                "00 • Ракурсы",
            )
        ):
            s.collection.children.link(c)
    s.render.engine = "CYCLES"
    s.unit_settings.system = "METRIC"
    s.world = SOURCE.world
    s.render.fps = FPS
    s.frame_start = 1
    s.frame_end = CYCLE
    s.view_settings.view_transform = SOURCE.view_settings.view_transform
    s.view_settings.look = SOURCE.view_settings.look
    s.view_settings.exposure = SOURCE.view_settings.exposure
    for tag in [
        "max_bounces",
        "diffuse_bounces",
        "glossy_bounces",
        "transmission_bounces",
        "transparent_max_bounces",
        "use_preview_denoising",
        "preview_samples",
        "use_light_tree",
        "sample_clamp_indirect",
        "adaptive_threshold",
        "device",
    ]:
        setattr(s.cycles, tag, getattr(SOURCE.cycles, tag))
    s.render.resolution_x = 1920
    s.render.resolution_y = 1200
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    s.render.filepath = "//views/weather/"
    s.cycles.samples = 48
    s.cycles.preview_samples = 8
    s.cycles.use_denoising = True
    s.cycles.use_preview_denoising = True
    s.render.use_motion_blur = False
    s.sync_mode = "FRAME_DROP"
    optics.compose(s)

    def group(name):
        col = D.collections.new(name)
        s.collection.children.link(col)
        return col

    col = group("00 • Живой бульвар")
    co = (0.78, -10.1, 1.607)
    cam = D.cameras.new("Обзор • площадь")
    cam.lens = 19.57
    cam.clip_start = 0.043
    cam.clip_end = 980
    ob = addobj("Взгляд • перед ёлкой", cam, col, co, (math.radians(98.68), 0, math.radians(0.27)))
    s.camera = ob
    movable = group("13 • Погода / ветер")
    plants(s, movable)
    snow = spawn(s, col)
    twinkle(s, group("14 • Ель / гирлянды"))
    vehicles(group("15 • Проезд / движение"))
    s["Навигация"] = "Запустите воспроизведение и выберите View > Navigation > Walk Navigation."
    s["Рендер"] = "F12 • по умолчанию вид с площади"
    notes = D.texts.get("О проекте")
    prefix = """ЖИВОЙ БУЛЬВАР   /   сцена 05

Пробел запускает снег, порывы ветра и движение огней.
Для свободного осмотра наведите указатель на область 3D и выберите
View > Navigation > Walk Navigation. Ходьба — WASD, направление — мышь.
Запустите время до входа в режим ходьбы. ЛКМ подтверждает позицию,
Esc возвращает исходный вид. F12 показывает изображение из активной камеры.

У объекта «01 • Снегопад» настройте модификатор «Погода».
Коллекция 13 отвечает за движение деревьев и кустов, 14 — за огни.
Обычные сцены и исходная прогулка 01–04 сохранены.
Для интерактивной прогулки с обходом препятствий и звуком откройте
varshavskaya.html в браузере с WebGL 2.

"""
    if notes:
        prior = (
            notes.as_string()
            .replace(
                "В верхнем списке сцен доступны четыре сцены.", "В верхнем списке доступны пять сцен."
            )
            .replace("Начальный режим Solid", "Режим Solid")
        )
        notes.clear()
        notes.write(prefix + prior)
    s.frame_set(1)
    bpy.context.window.scene = s
    bpy.context.view_layer.objects.active = snow
    for ar in bpy.context.screen.areas:
        if ar.type == "VIEW_3D":
            v = ar.spaces.active
            v.camera = s.camera
            v.overlay.show_overlays = False
            v.show_gizmo = False
            v.clip_start = 0.045
            v.clip_end = 970.0
            v.shading.type = "SOLID"
            v.shading.color_type = "TEXTURE"
            v.shading.show_cavity = False
            v.region_3d.view_perspective = "CAMERA"
            v.region_3d.view_rotation = ob.rotation_euler.to_quaternion()
            v.region_3d.view_distance = 9.4
            v.region_3d.view_location = V(co) + v.region_3d.view_rotation @ V((0.0, 0.0, -9.4))
            v.region_3d.view_camera_zoom = 9.0
        if ar.type == "PROPERTIES":
            ar.spaces.active.context = "MODIFIER"
    bpy.context.view_layer.update()
    print("Weather installed", s.name, len(s.objects), len(snow.data.vertices), flush=True)
    return s


if __name__ == "__main__":
    s = install()
    bpy.context.preferences.filepaths.save_version = 0
    destination = ROOT / os.environ.get("WEATHER_FILE", "work/live/weather.blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(destination), compress=True, relative_remap=False)
