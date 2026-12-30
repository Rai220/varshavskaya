"""Optional matching plates in the native camera data, switched off at startup."""

from core import *
import re


def attach():
    if not (AS / "references").is_dir():
        # The public project has no source frames. Everything else is unaffected.
        return status("No reference images")
    s = D.scenes["02 • Камеры видео"]
    for marker in s.timeline_markers:
        ob = marker.camera
        match = re.search(r"20261212_(\d+)\.mp4 / кадр (\d+)", ob["Исходник"])
        letter = "abc"[["171753", "171844", "172023"].index(match[1])]
        imfile = AS / "references" / f"{letter}{int(match[2]):04d}.jpg"
        im = D.images.load(str(imfile))
        im.name = f"{marker.frame} • {letter.upper()} / {match[2]}"
        im.pack()
        im.filepath_raw = "//assets/references/" + imfile.name
        bg = ob.data.background_images.new()
        bg.source = "IMAGE"
        bg.image = im
        bg.frame_method = "FIT"
        bg.display_depth = "FRONT"
        bg.alpha = 0.46
        bg.show_background_image = True
        ob.data.show_background_images = False
        ob["Сверка"] = "Включите Фоновые изображения в настройках данных камеры"
    status("11 optional reference images")
