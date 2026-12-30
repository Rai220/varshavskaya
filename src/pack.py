"""Organise three views of the same geometry and write the self-contained .blend."""

from core import *
import stage, optics

use = """LIFE ВАРШАВСКАЯ     /     12 ДЕКАБРЯ 2026

Пешеходный бульвар и площадь зимой. Москва.

Файл открывается в ракурсе у ёлки. Нажмите F12 для итогового изображения в Cycles.
В рабочем пространстве Rendering сохранён первый рендер.
В сценах 01–03 каждый кадр шкалы времени переключает камеру. Для движения откройте сцену 04.
В верхнем списке сцен доступны четыре сцены. Геометрия у них общая.

01   Бульвар                 1–10      горизонтальные виды
02   Камеры видео           11–21     вертикальные виды под исходные ролики
03   Панорамы               22–26     полная сфера 360° для просмотра в VR
04   Прогулка               1–432     плавное движение по бульвару, 18 секунд

В каждой из 11 вертикальных камер можно включить сравнение с видео.
Выберите камеру в списке объектов, откройте её свойства, включите «Фоновые
изображения» и наложения. Изменяйте прозрачность. Привязанное фото
отображается только в окне просмотра. На рендере его нет.

Для свободного осмотра выйдите из камеры клавишей Num 0 либо через меню «Вид».
Наложения включаются кнопкой двух окружностей справа вверху. Коллекции в Outliner
разделяют снег, фасады, ёлку, уличный свет, посадки, транспорт и окружение.

В качестве основы использованы три ролика 20261212_171753, 171844 и 172023.
Буквы A, B и C соответствуют файлам в этом порядке. В свойствах вертикальных
камер записаны файл и номер кадра от нуля. Фрагменты остекления и снега
получены из съёмки. Модель рассчитана на обзор с улицы. Интерьеры магазинов
и квартир показаны текстурами за переплётами. Заходить в них нельзя.

Сцена в метрах. Пропорции восстановлены по перспективе и открытой карте.
Абсолютные размеры оценочные. Фасады с обратной стороны, дальние корпуса,
неразличимые вывески и часть объектов благоустройства воссозданы приближённо.
Это статичный вид без прохожих. Текстуры упакованы. Внешние модули не нужны.

Картографические данные © OpenStreetMap contributors, ODbL.
https://www.openstreetmap.org/copyright
"""


def organize():
    stage.device()
    configs = [
        ("01 • Бульвар", 1, 10, 2400, 1600, 72),
        ("02 • Камеры видео", 11, 21, 1080, 1920, 64),
        ("03 • Панорамы", 22, 26, 6144, 3072, 48),
    ]
    points = {m.frame: m.camera for m in S.timeline_markers}
    for m in list(S.timeline_markers):
        S.timeline_markers.remove(m)
    S.name = configs[0][0]
    for n, (name, first, last, w, h, sp) in enumerate(configs):
        if n == 0:
            s = S
        else:
            s = D.scenes.new(name)
            for c in S.collection.children:
                s.collection.children.link(c)
            s.world = S.world
            s.render.engine = "CYCLES"
            s.unit_settings.system = "METRIC"
            s.view_settings.view_transform = S.view_settings.view_transform
            s.view_settings.look = S.view_settings.look
            s.view_settings.exposure = S.view_settings.exposure
            for key in (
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
            ):
                setattr(s.cycles, key, getattr(S.cycles, key))
            optics.compose(s)
            if n == 2:
                t = s.compositing_node_group
                ld = next(v for v in t.nodes if v.type == "LENSDIST")
                ld.inputs["Dispersion"].default_value = 0
                for node in t.nodes:
                    if node.type == "GLARE" and node.inputs["Type"].default_value == "Bloom":
                        node.inputs["Strength"].default_value = 0.133
                optics.periodic(t)
        for k in range(first, last + 1):
            o = points[k]
            s.timeline_markers.new(o.name, frame=k).camera = o
            o["Кадр"] = k
            o["Сцена"] = name
        s.frame_start = first
        s.frame_end = last
        s.frame_set(first)
        s.camera = points[first]
        s.render.resolution_x = w
        s.render.resolution_y = h
        s.render.resolution_percentage = 100
        s.render.image_settings.file_format = "PNG"
        s.render.image_settings.color_mode = "RGB"
        s.render.image_settings.color_depth = "8"
        s.render.image_settings.compression = 23
        s.render.filepath = "//views/" + ["still_", "video_", "pano_"][n]
        s.cycles.samples = sp
        s.cycles.use_denoising = True
        s.cycles.seed = 4827
        s.render.fps = 24
        s["Объект"] = "LIFE Варшавская • зимний бульвар"
        s["Съёмка"] = "12.12.2026 • три видео"
        s["Карта"] = "© OpenStreetMap contributors • ODbL • openstreetmap.org/copyright"
        s["Подсказка"] = (
            "Меняйте кадр стрелками. F12 для рендера. Справка находится в блоке текста «О проекте»."
        )
    S.frame_set(1)
    S.camera = points[1]
    for obj in D.objects:
        if obj.type == "LIGHT" and hasattr(obj.data, "show_cone"):
            obj.data.show_cone = False
    readme = D.texts.new("О проекте")
    readme.write(use)
    for m in D.materials:
        if not m.node_tree:
            continue
        image_node = next((i for i in m.node_tree.nodes if i.type == "TEX_IMAGE"), None)
        if image_node and m.name not in ("Снег • следы с трёх видео / гранит",):
            m.node_tree.nodes.active = image_node
    for sc in D.screens:
        for ar in sc.areas:
            space = ar.spaces.active
            if ar.type == "VIEW_3D":
                space.overlay.show_overlays = False
                space.show_gizmo = False
                space.clip_start = 0.035
                space.clip_end = 1050
                space.shading.type = "SOLID"
                space.shading.light = "STUDIO"
                space.shading.color_type = "TEXTURE"
                space.shading.show_specular_highlight = True
                space.shading.show_cavity = True
                space.shading.cavity_type = "WORLD"
                space.shading.curvature_ridge_factor = 1.35
                space.shading.curvature_valley_factor = 1.24
                space.shading.background_type = "WORLD"
                rv = space.region_3d
                rv.view_location = V((0.65, -0.76, 2.45))
                rv.view_distance = 12
                rv.view_rotation = S.camera.rotation_euler.to_quaternion()
                rv.view_perspective = "CAMERA"
                rv.view_camera_zoom = 11
                space.camera = S.camera
                if sc.name == "Layout":
                    space.shading.type = "SOLID"
                    if hasattr(space.shading, "use_compositor"):
                        space.shading.use_compositor = "CAMERA"
            elif ar.type == "TEXT_EDITOR":
                space.text = readme
                space.show_word_wrap = True
    for area in bpy.context.screen.areas:
        if area.type == "PROPERTIES":
            area.spaces.active.context = "OUTPUT"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.use_file_compression = True
    for img in list(D.images):
        if img.source == "FILE":
            if not img.packed_file:
                img.pack()
            img.filepath_raw = "//assets/" + Path(img.filepath).name
    status("Packed %d textures" % len([im for im in D.images if im.packed_file]))


def save(filename):
    organize()
    import camera_refs, walk

    camera_refs.attach()
    walk.build()
    bpy.context.window.scene = S
    S.frame_set(1)
    if os.getenv("PREVIEW"):
        im = D.images.load(os.getenv("PREVIEW"))
        im.pack()
        im.filepath_raw = "//views/01_avenue.png"
        im.use_fake_user = True
        im.name = "Варшавская • первый ракурс"
        for ar in D.screens["Rendering"].areas:
            if ar.type == "IMAGE_EDITOR":
                ar.spaces.active.image = im
    import sys

    sys.path.insert(0, str(ROOT / "src/live"))
    import blender_weather

    blender_weather.install()
    status("Saving " + filename)
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / filename), compress=True, relative_remap=False)
