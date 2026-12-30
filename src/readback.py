"""Blender -b scene.blend -P src/readback.py. Always render through saved cameras."""

from pathlib import Path
import sys, os, math, json, collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import *
import stage

S = D.scenes["01 • Бульвар"]
from bpy_extras.object_utils import world_to_camera_view


def inspect_scene():
    assert not D.libraries and len(D.scenes) in (4, 5)
    if bpy.context.screen:
        for a in bpy.context.screen.areas:
            if a.type == "VIEW_3D":
                sp = a.spaces.active
                print(
                    "VIEW",
                    sp.shading.type,
                    sp.region_3d.view_perspective,
                    sp.camera.name,
                    sp.overlay.show_overlays,
                )
    report = {}
    cams = []
    for screen in D.screens:
        if screen.name == "Rendering":
            pics = [area.spaces.active.image for area in screen.areas if area.type == "IMAGE_EDITOR"]
            print("Preview on Rendering tab", [(im.name, tuple(im.size)) for im in pics if im])
            assert any(im and im.packed_file and tuple(im.size) == (2400, 1600) for im in pics)
    for s in D.scenes:
        if s.name.startswith("05"):
            assert s.frame_end == 1536 and s.render.fps == 24
            bpy.context.window.scene = s
            snow = next(o for o in s.objects if o.name.startswith("01 • Снегопад"))
            assert snow.name not in S.objects
            s.frame_set(1)
            cloud = snow.evaluated_get(bpy.context.evaluated_depsgraph_get()).evaluated_geometry()
            count = len(cloud.pointcloud.points)
            assert count > 70000
            assert all(link.is_valid for link in s.compositing_node_group.links)
            report[s.name] = dict(
                frames=s.frame_end,
                fps=s.render.fps,
                width=s.render.resolution_x,
                height=s.render.resolution_y,
                points=count,
                camera=s.camera.name,
                plants=sum(o.name.startswith("Ветер • ") for o in s.objects),
            )
            print("Native winter scene", report[s.name])
            bpy.context.window.scene = S
            continue
        if s.name.startswith("04"):
            assert s.camera.animation_data and s.camera.animation_data.action
            assert s.frame_start == 1 and s.frame_end == 432 and s.render.fps == 24
            assert all(
                o.name in s.objects
                for o in S.objects
                if o.type == "MESH" and not o.name.startswith("Редкий снег")
            )
            bpy.context.window.scene = s
            path = []
            for j in range(s.frame_start, s.frame_end + 1):
                s.frame_set(j)
                path.append([*s.camera.location, *s.camera.rotation_euler])
            a = np.array(path)
            v = np.linalg.norm(np.diff(a[:, :3], axis=0), axis=1)
            w = np.linalg.norm(np.diff(a[:, 3:], axis=0), axis=1)
            assert np.isfinite(a).all()
            # Measure the actual view positions against the snow mesh at every frame.
            snow = next(o for o in s.objects if o.name.startswith("Снежный покров"))
            depths = []
            for x, y, z in a[:, :3]:
                hit, co, normal, face = snow.ray_cast((x, y, z), (0, 0, -1), distance=3)
                assert hit
                depths.append(z - co.z)
            print("Camera clearance above surface", np.round([min(depths), max(depths)], 3))
            assert min(depths) > 1.32
            print(
                "Route",
                s.name,
                "metres",
                round(float(sum(v)), 2),
                "speed",
                np.round(np.percentile(v * 24, [0, 50, 100]), 3),
                "deg/s",
                round(math.degrees(max(w)) * 24, 2),
            )
            assert max(v) < 0.126 and max(w) < math.radians(1.12) and np.all(np.diff(a[:, 1]) > 0)
            s.frame_set(1)
            bpy.context.window.scene = S
            report[s.name] = dict(
                frames=432,
                fps=24,
                width=s.render.resolution_x,
                height=s.render.resolution_y,
                path_metres=round(float(sum(v)), 2),
                camera=s.camera.name,
            )
            continue
        before = s.camera.name
        cs = []
        frames = {m.frame: m.camera for m in s.timeline_markers}
        for k in range(s.frame_start, s.frame_end + 1):
            s.frame_set(k)
            assert s.camera == frames[k], (s.camera.name, frames[k].name, k)
            assert not s.camera.hide_render
            ob = s.camera
            if s.name.startswith("02"):
                assert len(ob.data.background_images) == 1 and not ob.data.show_background_images
                im = ob.data.background_images[0].image
                assert im.packed_file and tuple(im.size) == (1080, 1920)
            f = [k, ob.name, ob.get("Исходник", "")]
            cams.append(f)
            cs.append(f)
        s.frame_set(s.frame_start)
        print(
            s.name,
            len(s.objects),
            before,
            s.frame_start,
            s.frame_end,
            s.render.resolution_x,
            s.render.resolution_y,
            len(cs),
        )
        assert len(s.objects) == len(S.objects)
        assert s.compositing_node_group
        assert (
            len([n for n in s.compositing_node_group.nodes if n.type == "R_LAYERS" and n.scene == s])
            == 1
        )
        assert all(link.is_valid for link in s.compositing_node_group.links)
        assert all(o.name in S.objects for o in s.objects)
        report[s.name] = dict(cameras=cs, width=s.render.resolution_x, height=s.render.resolution_y)
    assert len(cams) == 26
    imgs = [im for im in D.images if im.source == "FILE"]
    print("Packed:", len([im for im in imgs if im.packed_file]), "of", len(imgs))
    assert all(im.packed_file and im.packed_file.size > 0 and im.size[0] > 0 for im in imgs)
    assert all(not ob.library for ob in D.objects)
    print("Textures:", sum(i.packed_file.size for i in imgs), "bytes")
    print("Counts", collections.Counter(o.type for o in D.objects))
    print("Materials", len(D.materials), "meshes", len(D.meshes))
    print(
        "Polygons unique",
        sum(len(m.polygons) for m in D.meshes),
        "with instances",
        sum(len(o.data.polygons) for o in S.objects if o.type == "MESH"),
    )
    bad = []
    fix = []
    empty = []
    mix = collections.Counter()
    for m in D.meshes:
        if len(m.vertices) == 0:
            empty.append(m.name)
            continue
        xyz = np.empty(len(m.vertices) * 3, dtype=np.float32)
        m.vertices.foreach_get("co", xyz)
        if not np.isfinite(xyz).all():
            bad.append(m.name)
        if os.getenv("VALIDATE") and m.validate(verbose=False, clean_customdata=False):
            fix.append(m.name)
        if "UVMap" in m.uv_layers:
            u = m.uv_layers["UVMap"]
            uv = np.empty(2 * len(m.loops), "f")
            u.uv.foreach_get("vector", uv)
            if not np.isfinite(uv).all():
                bad.append(m.name + " UV")
    print("invalid coordinates", bad[:10], "repairs", len(fix), fix[:16], "empty", empty[:12])
    assert not bad and not empty and not fix
    if os.getenv("MANIFEST"):
        report["metrics"] = {
            "textures": len(imgs),
            "meshes": len(D.meshes),
            "object_types": dict(collections.Counter(o.type for o in D.objects)),
            "unique_polygons": sum(len(m.polygons) for m in D.meshes),
        }
        json.dump(report, open(ROOT / os.environ["MANIFEST"], "w"), ensure_ascii=False, indent=2)
    print("OK / readback", flush=True)


def renderall():
    stage.device()
    for tag in os.environ.get("BATCH", "").split(","):
        if not tag:
            continue
        f = int(tag)
        s = next(
            s
            for s in D.scenes
            if not s.name.startswith(("04", "05")) and s.frame_start <= f <= s.frame_end
        )
        bpy.context.window.scene = s
        s.frame_set(f)
        assert s.camera == next(m.camera for m in s.timeline_markers if m.frame == f)
        s.cycles.device = S.cycles.device
        s.cycles.samples = int(os.getenv("SPP", s.cycles.samples))
        s.cycles.adaptive_threshold = float(os.getenv("NOISE", s.cycles.adaptive_threshold))
        if os.getenv("W"):
            k = float(os.getenv("W")) / max(s.render.resolution_x, s.render.resolution_y)
            s.render.resolution_x = round(s.render.resolution_x * k)
            s.render.resolution_y = round(s.render.resolution_y * k)
        s.render.resolution_percentage = 100
        fmt = os.getenv("FMT", "PNG")
        s.render.image_settings.file_format = fmt
        s.render.image_settings.quality = 98
        loc = ROOT / os.getenv("OUT", "work")
        fn = loc / (os.getenv("TAG", "check") + f"{f:02d}" + (".jpg" if fmt == "JPEG" else ".png"))
        s.render.filepath = str(fn)
        status(
            f"{s.name} | {s.camera.name} | {s.cycles.device} | {s.render.resolution_x}×{s.render.resolution_y} | {s.cycles.samples}"
        )
        bpy.ops.render.render(scene=s.name, write_still=True)
        assert fn.is_file() and fn.stat().st_size > 3000
        status("Written " + fn.name)


if not os.environ.get("SKIPVERIFY"):
    inspect_scene()
renderall()
