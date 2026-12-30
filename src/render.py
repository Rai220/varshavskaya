import sys, os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import *
import stage


def go():
    stage.device()
    for index in os.getenv("RUNRENDER", "1").split(","):
        frame = int(index)
        S.frame_set(frame)
        mk = next(m for m in S.timeline_markers if m.frame == frame)
        cam = S.camera = mk.camera
        tag = os.getenv("TAG", "p")
        x = int(os.getenv("W", "768"))
        ispor = cam.get("Формат") == "9:16"
        S.render.resolution_x = round(x * 9 / 16) if ispor else x
        S.render.resolution_y = (
            x if ispor else (x // 2 if cam.data.type == "PANO" else round(x * 2 / 3))
        )
        S.render.resolution_percentage = 100
        S.cycles.samples = int(os.getenv("SPP", 8))
        S.cycles.use_denoising = True
        S.render.filepath = str(ROOT / (os.getenv("OUT", "work")) / ("%s%02d.png" % (tag, frame)))
        status(f"Rendering {cam.name}, {S.cycles.device}, {S.cycles.samples}")
        bpy.ops.render.render(write_still=True)
        status(S.render.filepath)


if __name__ == "__main__":
    go()
