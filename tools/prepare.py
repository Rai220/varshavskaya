"""Turn the recordings from video/ into sharp frames and overview sheets. Everything stays on this computer.

python tools/prepare.py                     video/ -> work/video/
python tools/prepare.py --every 0.25        more frames, one per quarter of a second
python tools/prepare.py --size 2560         larger frames, the default long side is 1920
python tools/prepare.py --from DIR --to DIR

work/video/inventory.json   size, SHA-256, orientation, frame rate, HDR, duration of every recording
work/video/frames/a/*.jpg   the sharpest frame of every interval, the name holds the time in seconds
work/video/frames.csv       recording, time, sharpness, file
work/video/sheets/a_01.jpg  overview sheets with time stamps
Interlaced tape and DVD copies are deinterlaced, non-square pixels and HDR are corrected.
Location, sound and other metadata are not copied to the frames."""

import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
KINDS = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".3gp", ".mts"}
HDR = {"arib-std-b67": "HLG", "smpte2084": "PQ"}


def probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True, text=True,
    )
    if out.returncode:
        raise SystemExit(f"{path.name}: файл не читается. {out.stderr.strip()[:300]}")
    info = json.loads(out.stdout)
    video = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    if not video:
        raise SystemExit(f"{path.name}: в файле нет видео.")
    turn = next((d["rotation"] for d in video.get("side_data_list", []) if "rotation" in d), 0)
    w, h = video["width"], video["height"]
    x, _, y = video.get("sample_aspect_ratio", "1:1").partition(":")
    if x.isdigit() and y.isdigit() and int(x) and int(y):
        w = round(w * int(x) / int(y))
    if abs(int(turn)) % 180 == 90:
        w, h = h, w
    a, b = map(int, video["avg_frame_rate"].split("/"))
    tags = {k.lower() for k in {**info["format"].get("tags", {}), **video.get("tags", {})}}
    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    return {
        "file": path.name,
        "bytes": path.stat().st_size,
        "sha256": digest,
        "seconds": round(float(info["format"].get("duration") or video.get("duration") or 0), 3),
        "width": w,
        "height": h,
        "orientation": "portrait" if h > w else "landscape",
        "fps": round(a / b, 3) if b else 0,
        "codec": video["codec_name"],
        "interlaced": video.get("field_order", "progressive") not in ("progressive", "unknown"),
        "hdr": HDR.get(video.get("color_transfer")),
        # Only the fact is recorded, never the coordinates.
        "has_location": any("location" in t or "gps" in t for t in tags),
    }


def to_sdr(rgb, kind):
    """HLG or PQ with BT.2020 colours to an ordinary picture. Good enough for measuring and textures."""
    e = rgb.astype(np.float32) / 65535
    if kind == "HLG":
        a, b, c = 0.17883277, 0.28466892, 0.55991073
        light = np.where(e <= 0.5, e * e / 3, (np.exp((e - c) / a) + b) / 12) * 3.6
    else:
        m1, m2, c1, c2, c3 = 0.1593017578125, 78.84375, 0.8359375, 18.8515625, 18.6875
        p = np.power(e, 1 / m2)
        light = np.power(np.maximum(p - c1, 0) / (c2 - c3 * p), 1 / m1) * 10000 / 203
    m = np.array([[1.6605, -0.5876, -0.0728], [-0.1246, 1.1329, -0.0083], [-0.0182, -0.1006, 1.1187]], np.float32)
    light = np.maximum(light @ m.T, 0)
    light = np.where(light < 0.7, light, 0.7 + 0.3 * (1 - np.exp(-(light - 0.7) / 0.3)))
    s = np.where(light <= 0.0031308, light * 12.92, 1.055 * np.power(np.maximum(light, 1e-6), 1 / 2.4) - 0.055)
    return (np.clip(s, 0, 1) * 255 + 0.5).astype(np.uint8)


def frames(path, info, size):
    """Decoded upright frames at a constant rate, so the frame number divided by the rate is the time."""
    k = min(1, size / max(info["width"], info["height"]))
    w, h = (max(2, round(info[s] * k / 2) * 2) for s in ("width", "height"))
    rate = min(info["fps"] or 30, 30)
    deep = bool(info["hdr"])
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-map", "0:v:0", "-vf"]
    cmd += [("bwdif=mode=send_frame," if info["interlaced"] else "") + f"fps={rate},scale={w}:{h}:flags=area"]
    cmd += ["-pix_fmt", "rgb48le" if deep else "bgr24", "-f", "rawvideo", "-"]
    count = w * h * 3 * (2 if deep else 1)
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as p:
        i = 0
        while len(data := p.stdout.read(count)) == count:
            yield i / rate, np.frombuffer(data, "<u2" if deep else "u1").reshape(h, w, 3)
            i += 1
    if p.returncode or not i:
        raise SystemExit(f"{path.name}: ffmpeg не смог прочитать видео.")


def sharpness(img):
    grey = img[:, :, 1] if img.dtype == np.uint8 else (img[:, :, 1] >> 8).astype(np.uint8)
    grey = cv.resize(grey, None, fx=640 / max(grey.shape), fy=640 / max(grey.shape), interpolation=cv.INTER_AREA)
    return float(cv.Laplacian(grey, cv.CV_32F).var())


def sheets(items, folder, letter, columns=8, rows=4):
    for page, start in enumerate(range(0, len(items), columns * rows), 1):
        tiles = []
        for t, _, file in items[start : start + columns * rows]:
            im = cv.imread(str(file))
            k = 232 / max(im.shape[:2])
            im = cv.resize(im, None, fx=k, fy=k, interpolation=cv.INTER_AREA)
            cv.rectangle(im, (0, 0), (86, 20), (20, 20, 20), -1)
            cv.putText(im, f"{letter} {t:.2f}s", (4, 15), cv.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv.LINE_AA)
            tiles.append(im)
        h, w = max(t.shape[0] for t in tiles) + 3, max(t.shape[1] for t in tiles) + 3
        out = np.zeros((h * -(-len(tiles) // columns), w * min(columns, len(tiles)), 3), np.uint8)
        for i, t in enumerate(tiles):
            y, x = i // columns * h, i % columns * w
            out[y : y + t.shape[0], x : x + t.shape[1]] = t
        cv.imwrite(str(folder / f"{letter}_{page:02d}.jpg"), out, [cv.IMWRITE_JPEG_QUALITY, 90])


def main():
    ap = argparse.ArgumentParser(description="Кадры и обзорные листы из видео")
    ap.add_argument("--from", dest="src", type=Path, default=ROOT / "video")
    ap.add_argument("--to", dest="dst", type=Path, default=ROOT / "work/video")
    ap.add_argument("--every", type=float, default=0.5, help="интервал в секундах, из каждого берётся самый чёткий кадр")
    ap.add_argument("--size", type=int, default=1920, help="длинная сторона кадра")
    o = ap.parse_args()
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise SystemExit("Не найден FFmpeg. Запустите python tools/doctor.py")
    films = sorted(p for p in o.src.iterdir() if p.suffix.lower() in KINDS) if o.src.is_dir() else []
    if not films:
        raise SystemExit(f"Положите видео в папку {os.path.relpath(o.src)} и запустите команду снова.")
    if len(films) > 26:
        raise SystemExit("Больше 26 файлов. Выберите самые полезные.")
    for name in ("frames", "sheets"):
        shutil.rmtree(o.dst / name, ignore_errors=True)
    (o.dst / "sheets").mkdir(parents=True)
    inventory, table = [], []
    for letter, path in zip("abcdefghijklmnopqrstuvwxyz", films):
        info = {"letter": letter, **probe(path)}
        folder = o.dst / "frames" / letter
        folder.mkdir(parents=True)
        kept, best, slot = [], None, 0

        def keep():
            t, score, im = best
            im = cv.cvtColor(to_sdr(im, info["hdr"]), cv.COLOR_RGB2BGR) if info["hdr"] else im
            file = folder / f"{letter}_{t:07.2f}.jpg"
            cv.imwrite(str(file), im, [cv.IMWRITE_JPEG_QUALITY, 96])
            kept.append((t, score, file))

        for t, im in frames(path, info, o.size):
            if best and int(t / o.every + 1e-6) != slot:
                keep()
                best = None
            slot, score = int(t / o.every + 1e-6), sharpness(im)
            if not best or score > best[1]:
                best = (t, score, im)
        keep()
        sheets(kept, o.dst / "sheets", letter)
        middle = float(np.median([s for _, s, _ in kept]))
        info["frames"] = len(kept)
        info["blurry"] = sum(s < middle * 0.35 for _, s, _ in kept)
        inventory.append(info)
        table += [(letter, f"{t:.2f}", f"{s:.1f}", f.relative_to(o.dst).as_posix()) for t, s, f in kept]
        print(
            f"{letter}  {path.name}  {info['width']}×{info['height']}  {info['seconds']:.1f} с  "
            f"кадров {len(kept)}, смазанных {info['blurry']}" + (f"  {info['hdr']} переведён в обычные цвета" if info["hdr"] else ""),
            flush=True,
        )
        if info["interlaced"]:
            print("   Чересстрочная запись, полосы на движении убраны.")
        if min(info["width"], info["height"]) < 700:
            print("   Мелкая картинка. Для старой записи это нормально: размеры и детали придётся уточнять у хозяина видео.")
    (o.dst / "inventory.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2))
    with (o.dst / "frames.csv").open("w", newline="") as f:
        csv.writer(f).writerows([("recording", "seconds", "sharpness", "file"), *table])
    if any(i["has_location"] for i in inventory):
        print("В видео записаны координаты съёмки. В кадры они не попали, сами ролики никуда не выкладывайте.")
    print("Готово:", os.path.relpath(o.dst))


if __name__ == "__main__":
    sys.exit(main())
