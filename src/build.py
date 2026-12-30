import bpy, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
bpy.ops.wm.read_factory_settings(use_empty=True)
from core import *
import stage

stage.setup()
stage.palette()
stage.cameras()
stage.terrain()
status("Stage ready")
import build_parts

build_parts.make()
status(f"{len(S.objects)} objects")
if os.getenv("RUNRENDER"):
    import render

    render.go()
if os.getenv("SAVE"):
    import pack

    pack.save(os.getenv("SAVE"))
