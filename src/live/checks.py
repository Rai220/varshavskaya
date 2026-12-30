"""Run the independent live checks as separate processes, a few at a time.

checks.py            everything on work/live/walk.html
checks.py quick      node checks only
checks.py final      everything on the installed varshavskaya.html, with its shortcut
checks.py ui life    only the named ones
Every line reports the time and the last output, full logs are in work/live/checks/.
GPU timings are not measured here, they need an otherwise idle machine."""

import concurrent.futures as pool
import os
import subprocess
import sys
import time
from pathlib import Path

D = Path(__file__).resolve().parent
ROOT = D.parents[1]
LOG = ROOT / "work/live/checks"
PY = [sys.executable]
QUICK = {
    "paths": ["node", D / "test_paths.cjs"],
    "cat": ["node", D / "test_cat.cjs"],
    "play": ["node", D / "test_play.cjs"],
}
FINAL = "final" in sys.argv
PAGE = ROOT / ("varshavskaya.html" if FINAL else "work/live/walk.html")
if not PAGE.is_file():
    sys.exit(f"Build the page first: {PAGE.relative_to(ROOT)} is missing")
FULL = {
    **{"accept-" + m: [*PY, D / "acceptance.py", m, *(["final"] if FINAL else [])] for m in ["stock", "cpu", "touch", "touch-cpu"]},
    **{"vr-" + m: [*PY, D / "test_vr.py", m] for m in ["xr", "desktop", "touch", "touch-cpu"]},
    "resolution": [*PY, D / "test_resolution.py"],
    "ui": [*PY, D / "test_ui.py", PAGE],
    "ui-cpu": [*PY, D / "test_ui.py", PAGE, "cpu"],
    "look": [*PY, D / "test_look.py", PAGE],
    "life": [*PY, D / "test_life.py", PAGE],
    "vr-cat": [*PY, D / "test_vr_cat.py", PAGE],
    "voice": [*PY, D / "test_voice.py", PAGE],
}
if FINAL:  # the shortcut always opens the installed file
    FULL |= {"launch-" + m: [*PY, D / "test_launcher.py", m] for m in ["shortcut", "automatic"]}


ENV = {**os.environ, "SITE": os.environ.get("SITE", PAGE.as_uri())}


def run(item):
    name, cmd = item
    t = time.monotonic()
    with (LOG / (name + ".log")).open("w") as out:
        try:
            code = subprocess.run(list(map(str, cmd)), cwd=ROOT, stdout=out, stderr=subprocess.STDOUT, timeout=170, env=ENV).returncode
        except subprocess.TimeoutExpired:
            code = "timeout"
    lines = (LOG / (name + ".log")).read_text().strip().splitlines() or [""]
    print("ok  " if code == 0 else "FAIL", name, f"{time.monotonic() - t:.0f}s", "" if code == 0 else lines[-1][:300], flush=True)
    return code == 0


if __name__ == "__main__":
    LOG.mkdir(parents=True, exist_ok=True)
    names = [a for a in sys.argv[1:] if a not in ("quick", "full", "final")]
    every = {**QUICK, **FULL}
    jobs = {k: every[k] for k in names} if names else (QUICK if "quick" in sys.argv else every)
    with pool.ThreadPoolExecutor(3) as ex:
        good = list(ex.map(run, jobs.items()))
    print(sum(good), "of", len(good), "passed")
    sys.exit(0 if all(good) else 1)
