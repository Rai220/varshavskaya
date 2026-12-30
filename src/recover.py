"""Re-extract the visual data in work/recovered using the three original videos.
The delivered textures, scene, and manual camera picks are never overwritten.
Run using the Python packages in requirements.txt, outside Blender.
"""

from pathlib import Path
import os, subprocess, sys, shutil, hashlib, json

base = Path(__file__).resolve().parents[1]
run = base / "work" / "recovered"
if run.exists():
    raise SystemExit("Choose another destination first. The previous recovery folder exists.")
for d in ["work", "assets", "assets/references"]:
    (run / d).mkdir(parents=True, exist_ok=True)
for source in json.load(open(base / "assets/measurements/recordings.json")):
    p = base / source["video"]
    with p.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == source["sha256"]
    (run / p.name).symlink_to(p)


def execute(name, *args):
    subprocess.run([sys.executable, str(base / "src" / (name + ".py")), *args], cwd=run, check=True)


shutil.copyfile(base / "assets/measurements/angles.json", run / "work/ang.json")
execute("extract")
execute("solve")
execute("calibrate")
# The fitted matrices used for projection, with the manual pose refinements.
for src, dest in [
    ("assets/cam.json", "work/cam.json"),
    ("assets/measurements/site_fit.json", "work/site.json"),
]:
    shutil.copyfile(base / src, run / dest)
shutil.copyfile(base / "assets/cam.json", run / "assets/cam.json")
execute("shop_textures")
execute("windows")
execute("ground")
execute("prints")
execute("terrain")
for path in (base / "assets/references").glob("*.jpg"):
    shutil.copyfile(run / "work/frames" / path.name, run / "assets/references" / path.name)
print("Recovered material folder", run / "assets")
manifest = json.load(open(base / "assets/measurements/asset_sha256.json"))
changes = []
for filename, h in manifest.items():
    asset = run / "assets" / filename
    if not asset.is_file() or hashlib.sha256(asset.read_bytes()).hexdigest() != h:
        changes.append(filename)
print(
    len(manifest) - len(changes),
    "of",
    len(manifest),
    "recreated assets match the recorded SHA-256 digests",
)
if changes:
    print("Check for different font or codec versions:", changes)
