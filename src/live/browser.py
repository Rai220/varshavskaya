"""One place to start an isolated headless browser for every check.

The bundled Chromium Headless Shell runs with the real GPU. Installed Chrome is never tried by
default: in a sandboxed profile it aborts on start and macOS shows a crash report every time.
Outside such a sandbox set CHROME to the path of an installed browser to use it."""

import os

SOFT = ["--enable-unsafe-swiftshader", "--disable-gpu", "--use-angle=swiftshader"]
METAL = ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"]


def launch(p, webgl=True, args=()):
    flags = ["--no-first-run", "--disable-background-networking", *args]
    if not webgl:
        flags += ["--disable-webgl", "--disable-webgl2"]
    # Local and public addresses are reached through the proxy of the profile, if there is one.
    more = {"proxy": {"server": os.environ["HTTPS_PROXY"]}} if os.environ.get("HTTPS_PROXY") else {}
    wanted = os.environ.get("CHROME", "")
    if wanted and wanted != "shell":
        return p.chromium.launch(headless=True, executable_path=wanted, args=flags, ignore_default_args=SOFT, timeout=20000, **more)
    return p.chromium.launch(headless=True, args=flags + (METAL if webgl else []), ignore_default_args=SOFT, **more)
