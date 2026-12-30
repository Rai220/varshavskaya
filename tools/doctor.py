"""Check that this computer has everything the project needs. Nothing is installed or changed.
Runs with any Python 3.9+, before the packages from src/requirements.txt are installed."""

import glob
import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAC = sys.platform == "darwin"


def run(*cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return (r.stdout + r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def version(text):
    m = re.search(r"(\d+)\.(\d+)", text)
    return (int(m[1]), int(m[2])) if m else (0, 0)


def blender():
    places = ["/Applications/Blender.app/Contents/MacOS/Blender", *sorted(glob.glob(r"C:\Program Files\Blender Foundation\*\blender.exe"))[::-1]]
    return shutil.which("blender") or next((p for p in places if os.path.exists(p)), None)


bad = 0


def line(name, ok, found, fix, need=True):
    global bad
    bad += need and not ok
    print(("  есть  " if ok else "  НЕТ   " if need else "  можно без него  ") + name + (f" · {found}" if found else ""))
    if not ok:
        print("        " + fix)


def main():
    py = sys.version_info
    line("Python 3.12+", py >= (3, 12), sys.version.split()[0], "uv venv --python 3.12   или установщик с python.org")
    names = {"numpy": "numpy", "scipy": "scipy", "cv2": "opencv-python-headless", "PIL": "Pillow", "defusedxml": "defusedxml", "playwright": "playwright"}
    lost = [v for k, v in names.items() if not importlib.util.find_spec(k)]
    line("Пакеты Python", not lost, "", "не хватает: " + ", ".join(lost) + ".  uv pip install -r src/requirements.txt")
    b = blender()
    v = version(run(b, "--version")) if b else (0, 0)
    line("Blender 5.0+", v >= (5, 0), "%d.%d" % v if b else "", "https://www.blender.org/download/")
    for name in ("ffmpeg", "ffprobe"):
        line(name, bool(shutil.which(name)), "", "brew install ffmpeg" if MAC else "https://ffmpeg.org/download.html")
    n = version(run("node", "--version")) if shutil.which("node") else (0, 0)
    line("Node.js 20+", n >= (20, 0), "%d.%d" % n if n[0] else "", "brew install node" if MAC else "https://nodejs.org/")
    line("Git", bool(shutil.which("git")), "", "https://git-scm.com/downloads")
    if "playwright" not in lost:
        home = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or (Path.home() / ("Library/Caches" if MAC else "AppData/Local" if os.name == "nt" else ".cache") / "ms-playwright"))
        line("Chromium для проверок", any(home.glob("chromium*")), "", "python -m playwright install chromium")
    line("Codex", bool(shutil.which("codex")), run("codex", "--version") if shutil.which("codex") else "", "https://developers.openai.com/codex   нужен терминал или приложение Codex", need=False)
    line("clang и rustc", bool(shutil.which("clang++") and shutil.which("rustc")), "", "нужны, только если менять software.cpp, режим без WebGL", need=False)
    free = shutil.disk_usage(ROOT).free / 1e9
    line("20 ГБ на диске", free > 20, f"свободно {free:.0f} ГБ", "освободите место: рендеры и кадры занимают несколько гигабайт")
    films = [p for p in (ROOT / "video").glob("*") if p.suffix.lower() in {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".3gp", ".mts"}]
    print(f"\nВидео в папке video/: {len(films)}" if films else "\nПапка video/ пока пустая.")
    print("Всё готово." if not bad else f"Нужно исправить: {bad}.")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
