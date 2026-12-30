"""Assemble the walk: a site in docs/ and one standalone HTML file.

python src/live/build.py          docs/ and work/live/walk.html
python src/live/build.py single   only the standalone file
Only the files listed here can get into the site. Change the constants for your own world."""

from hashlib import sha256
from pathlib import Path
import base64
import gzip
import json
import re
import struct
import sys

import numpy as np

TITLE = "Варшавская · Зимний бульвар"
DESCRIPTION = "Пройдите по заснеженному бульвару от новогодней ёлки до пекарни. Поддерживается Sony PS VR2 на ПК."
# Address of the published world, with a trailing slash. Leave it empty until you know it.
PUBLIC = "https://krestnikov.org/vr_worlds/worlds/moscow_home/"

D = Path(__file__).resolve().parent
ROOT = D.parents[1]
L = ROOT / "assets/live"
W = ROOT / "work/live"
WEB = ROOT / "docs"
MODULES = ["shaders", "weather", "renderer", "quality", "cpu", "navigation", "sound"]
# The companion is optional: without his files the walk works the same.
MODULES += [m for m in ["cat", "cat_gl", "cat_fx", "cat_talk", "cat_play"] if (Path(__file__).parent / (m + ".js")).is_file()]
MODULES += ["looking", "vr", "app"]
IMAGES = ["display.png", "facades.webp", "lamps.webp", "shops.webp", "snowdetail.webp", "reflection.webp"]
COMPANION = {k: n for k, n in {"cat": "sberkot.bin", "voice": "sberkot_voice.bin"}.items() if (L / n).is_file()}
PRIVATE = re.compile(r"/Users/|/home/\w|[A-Z]:\\\\Users|file://|\w\.(?:mp4|mov|vrm)\b|\w\.blend[\"']|github_pat_|ghp_|sk-[A-Za-z0-9]{20}")


def clean():
    """The page and the code without the archive viewer that only the author's local build has."""
    page = (D / "walk.html").read_text()
    page = re.sub(r' *<button [^\n]*id="(mediaBtn|fallback)"[^\n]*?</button>', "", page)
    page = re.sub(r' *<section [^\n]*id="(media|archive)".*?</section>', "", page, flags=re.S)
    page = re.sub(r'<script id="archiveData".*?</script>', "", page)
    code = {m: (D / (m + ".js")).read_text() for m in MODULES}
    app = re.sub(r"function openArchive\(mode\).*?(?=function fit\(\))", "", code["app"], flags=re.S)
    app = re.sub(r"  if \(overlay && e.code === \"Escape\"\).*?\n  }", "", app, flags=re.S)
    app = re.sub(r'  if\s*\(\$\("#fallback"\)\)\s*\{.*?\n  }', "", app, flags=re.S)
    drop = ["openArchive(", "closeArchive;", 'id="archiveData"']
    code["app"] = "\n".join(l for l in app.splitlines() if not any(k in l for k in drop)) + "\n"
    return page, code


def mesh():
    # Neighbouring triangles share vertices, so differences compress far better. The page restores them.
    raw = bytearray(gzip.decompress((L / "streets.bin.gz").read_bytes()))
    (size,) = struct.unpack_from("<I", raw, 0)
    h = json.loads(raw[4 : 4 + size])
    offset, n, w, shuffle = h["streams"]["indices"]
    assert not shuffle and w == 4
    start = 4 + size + offset
    v = np.frombuffer(raw, dtype="<u4", count=n, offset=start)
    diffs = np.diff(v, prepend=np.uint32(0))
    assert np.array_equal(diffs.cumsum(dtype=np.uint32), v)
    h["streams"]["indices"][3] = True
    h["delta"] = True
    raw[start : start + n * w] = diffs.view("u1").reshape(n, w).T.tobytes()
    header = json.dumps(h, separators=(",", ":"), ensure_ascii=False).encode()
    header += b" " * (-len(header) % 4)
    return gzip.compress(struct.pack("<I", len(header)) + header + raw[4 + size :], compresslevel=7, mtime=0)


def fill(page, payload, cover):
    page = page.replace("[[COVER]]", cover).replace("[[PAYLOAD]]", json.dumps(payload, separators=(",", ":")))
    return re.sub(r"<title>.*?</title>", f"<title>{TITLE}</title>", page, count=1, flags=re.S)


def site():
    page, code = clean()
    files = {}

    def put(name, data):
        data = data.encode() if isinstance(data, str) else data
        path = WEB / name
        path.parent.mkdir(parents=True, exist_ok=True)
        assert not path.is_symlink(), path
        path.write_bytes(data)
        files[name] = len(data)
        return f"{name}?v={sha256(data).hexdigest()[:12]}"

    scripts = [f'<script defer src="{put(f"app/{m}.js", s)}"></script>' for m, s in code.items()]
    css = put("app/walk.css", (D / "walk.css").read_text())
    images = {Path(n).stem: put("assets/" + n, (L / n).read_bytes()) for n in IMAGES}
    street, soft = mesh(), (L / "walk.wasm").read_bytes()
    payload = {
        "web": True,
        **images,
        "transfer": len(street) + len(soft),
        "mesh": put("assets/streets.bin", street),
        "software": put("assets/walk.wasm", soft),
        # The model arrives after the first frame, the speech when the visitor switches the sound on.
        **{k: put("assets/" + n, (L / n).read_bytes()) for k, n in COMPANION.items()},
    }
    cover = put("assets/cover.jpg", (ROOT / "views/cover.jpg").read_bytes())
    head = [f'<link rel="stylesheet" href="{css}">', '<meta property="og:type" content="website">']
    head += [f'<meta property="og:title" content="{TITLE}">', f'<meta property="og:description" content="{DESCRIPTION}">']
    if PUBLIC:
        head += [f'<link rel="canonical" href="{PUBLIC}">', f'<meta property="og:url" content="{PUBLIC}">']
        head += [f'<meta property="og:image" content="{PUBLIC}{cover}">']
    # The engine reads these with fetch(). Any other "as" would download them twice.
    early = [payload["mesh"], payload["software"], *(images[n] for n in ["lamps", "facades", "shops", "snowdetail", "display"])]
    head += [f'<link rel="preload" as="fetch" crossorigin href="{u}">' for u in early]
    page = page.replace("<style>[[STYLE]]</style>", "\n".join(head))
    page = page.replace("<script>\n[[ENGINE]]\n</script>", "\n".join(scripts))
    page = fill(page, payload, cover)
    assert "[[" not in page and "archiveData" not in page
    put("index.html", page)
    put(".nojekyll", "")
    disk = {p.relative_to(WEB).as_posix() for p in WEB.rglob("*") if p.is_file()}
    assert disk == set(files), f"Unexpected files in docs/: {sorted(disk - set(files))}"
    for name in files:
        if name.endswith((".js", ".html", ".css")):
            found = PRIVATE.search((WEB / name).read_text())
            assert not found, (name, found[0])
    print("docs/", len(files), "files", round(sum(files.values()) / 1e6, 1), "MB")


def single():
    page, code = clean()
    b64 = lambda p: base64.b64encode(p.read_bytes()).decode()
    payload = {Path(n).stem: f"data:image/{Path(n).suffix[1:]};base64," + b64(L / n) for n in IMAGES}
    payload |= {"software": b64(L / "walk.wasm"), "mesh": b64(L / "streets.bin.gz")}
    payload |= {k: b64(L / n) for k, n in COMPANION.items()}
    page = page.replace("[[STYLE]]", (D / "walk.css").read_text()).replace("[[ENGINE]]", "\n".join(code.values()))
    cover = ROOT / "views/cover.jpg"
    page = fill(page, payload, "data:image/jpeg;base64," + b64(cover) if cover.is_file() else "data:,")
    W.mkdir(parents=True, exist_ok=True)
    (W / "walk.html").write_text(page)
    print("work/live/walk.html", round(len(page) / 1e6, 1), "MB")


if __name__ == "__main__":
    single()
    if "single" not in sys.argv:
        site()
