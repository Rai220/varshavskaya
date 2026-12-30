"""SberKot's recorded lines. The speech model runs in Codex (Sound plugin), nothing is synthesised here.

cat_voice.py plan             split the line bank into timed batches, only for lines that have no clip yet
cat_voice.py ask [n ...]      let Codex render the planned batches (six sessions at a time) and download the takes
cat_voice.py match [rounds]   keep the take closest to the reference voice, render the others again with new seeds
cat_voice.py lead n ...       plan these batches anew
cat_voice.py best n           render one batch six times and keep the best reading of every line
cat_voice.py cut              cut the takes into single lines on the silences between them
cat_voice.py hear             transcribe every clip with a speech recogniser and compare the words with the text
cat_voice.py same             check that one and the same speaker reads every clip (voice print and pitch)
cat_voice.py redo             set aside the clips that failed "hear" or "same", plan and ask again for those lines
cat_voice.py pack             normalise, encode and write assets/live/sberkot_voice.bin

Takes and clips stay in work/sberkot/voice/. A clip is tied to its exact text, so an edited line is rendered again."""

import concurrent.futures as pool
import difflib
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
W = ROOT / "work/sberkot/voice"
RATE = 48000
# {"voice_id": ..., "manner": ..., "seed": ...}. The voice id alone does not hold the speaker: without a fixed
# seed every take came out as somebody else. The manner must not describe the timbre, that is what the id is for.
CAST = W / "cast.json"
REFERENCE = W / "reference.wav"  # an approved take of the chosen speaker


def bank():
    out = subprocess.run(["node", str(ROOT / "src/live/cat_lines.cjs")], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def tag(text):
    return hashlib.sha256(text.encode()).hexdigest()[:10]


def spoken(text):
    # The bubble keeps the usual spelling, the reader gets the stress of the name.
    for written, said in [("СберКот", "СберКо́т"), ("Cofix", "Кофикс"), ("Ozon", "Озон"), ("«", ""), ("»", "")]:
        text = text.replace(written, said)
    return text


def length(text):
    letters = len(re.sub(r"[^\w]", "", text))
    stops = len(re.findall(r"[.!?…]+\s", text)) + 0.5 * len(re.findall(r"[,:—]", text))
    return round(0.3 + letters / 15 + 0.15 * stops, 1)


def arrange(lines, calm=3):
    """Write the batches for {text: id}. The start of a take sets its speaker, and purring or shouting there gives
    somebody else. So every batch opens with calm lines of the reference take, and "cut" drops them. In a short
    batch such lines also stand between the new ones."""
    cast = json.loads(CAST.read_text()) if CAST.is_file() else {}
    source = W / f"batch-{cast.get('calm', -1):03}.json"
    rows = json.loads(source.read_text())["rows"] if source.is_file() else []
    quiet = [(r["text"], r["id"], True) for r in rows if r["text"] not in lines]
    batches, at = [], 99
    for text, k in lines.items():
        if at + length(text) > 56:
            batches.append(quiet[:calm])
            at = sum(length(t) + 1.1 for t, *_ in batches[-1])
        batches[-1].append((text, k, False))
        at += length(text) + 1.1
    if batches and len(batches[-1]) < 8 + calm:
        new = batches[-1][calm:] if quiet else batches[-1]
        spare = quiet[calm:]
        batches[-1] = quiet[:calm] + [x for i, r in enumerate(new) for x in (r, *spare[i : i + 1])]
    old = [int(p.stem[6:9]) for p in [*W.glob("batch-*.json"), *(W / "rejected").glob("batch-*.json")]]
    first = max(old, default=-1) + 1
    for n, items in enumerate(batches, first):
        rows, at = [], 0.3
        for text, k, skip in items:
            d = length(text)
            rows.append(dict(id=k, text=text, start=round(at, 1), end=round(at + d, 1), **(dict(skip=True) if skip else {})))
            at += d + 1.1
        (W / f"batch-{n:03}.json").write_text(json.dumps(dict(seconds=round(at, 1), rows=rows), ensure_ascii=False, indent=1))
    print(len(lines), "lines in batches", list(range(first, first + len(batches))))


def plan():
    W.mkdir(parents=True, exist_ok=True)
    arrange({t: k for k, t in bank().items() if not (W / f"clips/{tag(t)}.wav").is_file()})


def lead(numbers):
    """Plan these batches anew."""
    lines = {}
    for n in numbers:
        lines |= {r["text"]: r["id"] for r in json.loads((W / f"batch-{n:03}.json").read_text())["rows"] if not r.get("skip")}
        (W / "rejected").mkdir(exist_ok=True)
        for p in [*W.glob(f"batch-{n:03}.*"), *(W / "takes").glob(f"batch-{n:03}-*")]:
            p.replace(W / "rejected" / p.name)
    arrange(lines)


def codex(prompt, log):
    """Read-only session. The tool results carry a short-lived download address for every take."""
    r = subprocess.run(
        ["codex", "exec", "--json", "--skip-git-repo-check", "-s", "read-only", "-C", str(W), "-"],
        input=prompt, capture_output=True, text=True, timeout=1500,
    )
    log.write_text(r.stdout)
    return [json.loads(x) for x in r.stdout.splitlines() if x.startswith("{")]


def fetch(n, events, target=None):
    """Save the finished take. Its address lives for some minutes, so a broken download is repeated, not generated again."""
    for e in events:
        item = e.get("item", {})
        if e.get("type") != "item.completed" or "extend_audio" not in str(item.get("tool", "")):
            continue
        for c in (item.get("result") or {}).get("content", []):
            if c.get("mimeType") == "audio/wav":
                target = target or W / f"batch-{n:03}.wav"
                part = target.with_suffix(".part")
                r = subprocess.run(
                    ["curl", "-fsS", "--http1.1", "--retry", "5", "--retry-all-errors", "--retry-delay", "2", "--max-time", "90",
                     "-o", str(part), c["_meta"]["openai/downloadUrl"]],
                    capture_output=True, text=True,
                )
                if r.returncode == 0 and part.stat().st_size == c.get("size", part.stat().st_size):
                    part.replace(target)
                    return target.stat().st_size
    return 0


def render(n, seed=None):
    target = W / f"takes/batch-{n:03}-{seed}.wav" if seed else W / f"batch-{n:03}.wav"
    target.parent.mkdir(exist_ok=True)
    log = target.with_suffix(".log")
    if log.is_file() and (size := fetch(n, [json.loads(x) for x in log.read_text().splitlines() if x.startswith("{")], target)):
        return f"batch {n}: {size} bytes, from the earlier take"
    cast = json.loads(CAST.read_text())
    job = json.loads((W / f"batch-{n:03}.json").read_text())
    args = dict(
        voice_id=cast["voice_id"],
        caption=dict(description=cast["manner"], language="Russian"),
        seconds=job["seconds"],
        seed=seed or cast["seed"],
        transcript=[dict(start=r["start"], end=r["end"], text=spoken(r["text"])) for r in job["rows"]],
    )
    events = codex(
        "Use only the Sound plugin through your code-mode exec tool. Shell commands cannot run here, do not try them. "
        "Call mcp__codex_apps__sound_extend_audio exactly once with exactly these arguments, wait for completion, "
        "do not listen, do not repeat, do not change the text. Then answer with one word: done, or the error text.\n"
        + json.dumps(args, ensure_ascii=False),
        log,
    )
    if size := fetch(n, events, target):
        return f"batch {n}: {size} bytes"
    said = [e["item"].get("text", "") for e in events if e.get("item", {}).get("type") == "agent_message"]
    return f"batch {n}: NO AUDIO. {' '.join(said)[-300:]}"


def attempt(n, seed=None):
    try:
        return render(n, seed)
    except Exception as e:  # one failed session must not stop the queue
        return f"batch {n}: FAILED. {type(e).__name__} {str(e)[:120]}"


def ask(numbers):
    todo = numbers or [
        int(p.stem[6:]) for p in sorted(W.glob("batch-*.json")) if not p.with_suffix(".wav").is_file()
    ]
    with pool.ThreadPoolExecutor(6) as ex:
        for line in ex.map(attempt, todo):
            print(line, flush=True)


def load(path):
    with wave.open(str(path)) as f:
        assert f.getframerate() == RATE and f.getsampwidth() == 2, path
        a = np.frombuffer(f.readframes(f.getnframes()), "<i2").reshape(-1, f.getnchannels())
    return a.mean(1).astype("f") / 32768


def save(path, a):
    path.parent.mkdir(exist_ok=True)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())


def loudness(a, hop=480):
    n = len(a) // hop
    return np.sqrt((a[: n * hop].reshape(n, hop) ** 2).mean(1) + 1e-12)


def cut():
    for p in sorted(W.glob("batch-*.wav")):
        if not (W / (p.stem + ".cut")).is_file():
            split(p, W / "clips")
            (W / (p.stem + ".cut")).touch()
    print(len(list((W / "clips").glob("*.wav"))), "clips")


def best(n, seeds=6):
    """Purrs and shouts: render a batch several times and keep the best reading of every single line."""
    base = json.loads(CAST.read_text())["seed"]
    names = [base + 1000 * (i // 2) + i % 2 for i in range(seeds)]
    todo = [s for s in names if not (W / f"takes/batch-{n:03}-{s}.wav").is_file()]
    with pool.ThreadPoolExecutor(6) as ex:
        for line in ex.map(lambda s: attempt(n, s), todo):
            print(line, flush=True)
    takes = sorted((W / "takes").glob(f"batch-{n:03}-*.wav"))
    for p in takes:
        split(p, W / "lines" / p.stem)
    (W / "clips").mkdir(exist_ok=True)
    rows = [r for r in json.loads((W / f"batch-{n:03}.json").read_text())["rows"] if not r.get("skip")]
    for r in rows:
        clips = [q for p in takes if (q := W / "lines" / p.stem / f"{tag(r['text'])}.wav").is_file()]
        (mark, tone), *seen = look([REFERENCE, *clips])
        rate = [float(v @ mark) - 0.4 * max(0, np.log(max(f, 1) / tone) - 0.2) for v, f in seen]
        i = int(np.argmax(rate))
        (W / f"clips/{tag(r['text'])}.wav").write_bytes(clips[i].read_bytes())
        print(f"{r['id']}: {clips[i].parent.name[10:]} {rate[i]:.2f} of", [f"{x:.2f}/{f:.0f}" for x, (_, f) in zip(rate, seen)])
    (W / f"batch-{n:03}.cut").touch()


def split(p, out):
    rows = json.loads((W / f"{p.stem[:9]}.json").read_text())["rows"]
    out.mkdir(parents=True, exist_ok=True)
    a = load(p)
    e = loudness(a)
    gate = max(np.percentile(e, 95) * 0.045, 0.0016)
    voiced = np.convolve(e > gate, np.ones(5), "same") > 1
    # The borders are the middles of the widest quiet stretches near the planned pauses.
    quiet, i = [], 0
    while i < len(voiced):
        j = i
        while j < len(voiced) and voiced[j] == voiced[i]:
            j += 1
        if not voiced[i]:
            quiet.append((i / 100, j / 100))
        i = j
    edges = [0.0]
    for x, y in zip(rows, rows[1:]):
        want = (x["end"] + y["start"]) / 2
        pick = max(
            (q for q in quiet if q[0] > edges[-1] + 0.3),
            key=lambda q: min(q[1] - q[0], 1.4) - 0.32 * abs((q[0] + q[1]) / 2 - want),
            default=None,
        )
        edges.append(sum(pick) / 2 if pick else want)
    edges.append(len(a) / RATE)
    for r, s, t in zip(rows, edges, edges[1:]):
        if r.get("skip"):
            continue
        v = np.flatnonzero(voiced[int(s * 100) : int(t * 100)])
        if not len(v):
            print("silent", p.stem, r["id"])
            continue
        b = max(0, int((s + v[0] / 100 - 0.06) * RATE))
        c = min(len(a), int((s + v[-1] / 100 + 0.16) * RATE))
        piece = a[b:c].copy()
        k = int(0.012 * RATE)
        piece[:k] *= np.linspace(0, 1, k)
        piece[-4 * k :] *= np.linspace(1, 0, 4 * k)
        d = len(piece) / RATE
        if not 0.45 < d / length(r["text"]) < 1.7:
            print(f"odd length {p.stem} {r['id']} {d:.1f}s, expected {length(r['text'])}: {r['text']}")
        save(out / f"{tag(r['text'])}.wav", piece)


def plain(t):
    return re.sub(r"[^а-я0-9 ]", "", t.lower().replace("ё", "е").replace("\u0301", "")).split()


LISTENER = """
import json, sys
import numpy as np, onnx_asr
model = onnx_asr.load_model("gigaam-v3-e2e-rnnt")
out = {}
for path in json.load(sys.stdin):
    a = np.fromfile(path, "<f4")
    out[path] = model.recognize(np.pad(a, 4800), sample_rate=16000)
json.dump(out, sys.stdout, ensure_ascii=False)
"""


def hear():
    """A speech recogniser that has not seen the script writes down every cut clip. ASR names a Python with onnx-asr."""
    lines = {k: t for k, t in bank().items() if (W / f"clips/{tag(t)}.wav").is_file()}
    (W / "asr").mkdir(exist_ok=True)
    paths = {}
    for k, t in lines.items():
        raw = W / f"asr/{tag(t)}.f32"
        if not raw.is_file() or raw.stat().st_mtime < (W / f"clips/{tag(t)}.wav").stat().st_mtime:
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", str(W / f"clips/{tag(t)}.wav"), "-ar", "16000", "-ac", "1", "-f", "f32le", str(raw)],
                check=True,
            )
        paths[k] = str(raw)
    r = subprocess.run(
        [os.environ["ASR"], "-I", "-c", LISTENER], input=json.dumps(list(paths.values())), capture_output=True, text=True, check=True
    )
    heard, poor = json.loads(r.stdout), {}
    for k, t in lines.items():
        got = heard[paths[k]]
        ratio = difflib.SequenceMatcher(None, "".join(plain(spoken(t))), "".join(plain(spoken(got)))).ratio()
        # The recogniser writes numbers in digits.
        if ratio < (0.75 if re.search(r"\d", got) else 0.9):
            poor[k] = dict(match=round(ratio, 2), text=t, heard=got)
            print(f"{ratio:.2f} {k}\n   text  {t}\n   heard {got}")
    (W / "heard.json").write_text(json.dumps({k: heard[v] for k, v in paths.items()}, ensure_ascii=False, indent=1))
    (W / "poor.json").write_text(json.dumps(poor, ensure_ascii=False, indent=1))
    print(len(lines) - len(poor), "of", len(lines), "clips match their text")


SPEAKER = """
import json, sys
from concurrent.futures import ThreadPoolExecutor
import kaldi_native_fbank as knf, numpy as np, onnxruntime as ort
o = ort.SessionOptions()
o.intra_op_num_threads = 1
net = ort.InferenceSession(sys.argv[1], o, providers=["CPUExecutionProvider"])
def pitch(a, sr=8000):
    a = a[::2]
    w, hop, lo, hi, out = 360, 80, sr // 480, sr // 65, []
    at = range(0, len(a) - w - hi, hop)
    level = np.array([np.sqrt((a[i : i + w] ** 2).mean()) for i in at])
    for i, e in zip(at, level):
        if e < np.percentile(level, 90) * 0.2:
            continue
        s = a[i : i + w + hi] - a[i : i + w + hi].mean()
        q = np.cumsum(np.r_[0, s * s])
        c = np.correlate(s, s[:w], "valid")[: hi + 1] / np.sqrt((q[w : w + hi + 1] - q[: hi + 1]) * q[w] + 1e-9)
        c = c[lo:hi]
        if c.max() > 0.6:
            top = [t for t in range(1, len(c) - 1) if c[t] >= c[t - 1] and c[t] >= c[t + 1] and c[t] > 0.88 * c.max()]
            out.append(sr / (lo + (top[0] if top else c.argmax())))
    return float(np.median(out)) if len(out) > 5 else 0.0
def look(path):
    a = np.fromfile(path, "<f4")
    opt = knf.FbankOptions()
    opt.frame_opts.dither, opt.frame_opts.samp_freq, opt.frame_opts.window_type = 0, 16000, "hamming"
    opt.mel_opts.num_bins = 80
    f = knf.OnlineFbank(opt)
    f.accept_waveform(16000, (a * 32768).tolist())
    f.input_finished()
    x = np.stack([f.get_frame(i) for i in range(f.num_frames_ready)])
    v = net.run(None, {"feats": (x - x.mean(0))[None].astype("f")})[0][0]
    return [(v / np.linalg.norm(v)).tolist(), pitch(a)]
paths = json.load(sys.stdin)
with ThreadPoolExecutor(6) as ex:
    json.dump(dict(zip(paths, ex.map(look, paths))), sys.stdout)
"""


def raw16(wav):
    # Readings of one line share a file name, so the content is the key.
    out = W / f"asr/{hashlib.sha256(wav.read_bytes()).hexdigest()[:20]}.f32"
    out.parent.mkdir(exist_ok=True)
    if not out.is_file():
        part = out.with_suffix(f".{os.getpid()}.{wav.parent.name}")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-ar", "16000", "-ac", "1", "-f", "f32le", str(part)], check=True)
        part.replace(out)
    return out


def look(paths):
    """Voice print and pitch. SPK names a Python with onnxruntime and kaldi-native-fbank, SPK_MODEL a WeSpeaker ONNX file."""
    with pool.ThreadPoolExecutor(6) as ex:
        raw = list(map(str, ex.map(raw16, paths)))
    r = subprocess.run(
        [os.environ["SPK"], "-I", "-c", SPEAKER, os.environ["SPK_MODEL"]], input=json.dumps(raw), capture_output=True, text=True, check=True
    )
    seen = json.loads(r.stdout)
    return [(np.array(seen[p][0]), seen[p][1]) for p in raw]


def match(rounds=3, voice=0.74, spread=0.2):
    """A whole minute gives a much steadier voice print than one line, so takes are compared before cutting."""
    import shutil

    cast = json.loads(CAST.read_text())
    (W / "takes").mkdir(exist_ok=True)
    numbers = [int(p.stem[6:]) for p in sorted(W.glob("batch-*.json"))]
    for n in numbers:
        first = W / f"takes/batch-{n:03}-{cast['seed']}.wav"
        if (W / f"batch-{n:03}.wav").is_file() and not first.is_file():
            shutil.copyfile(W / f"batch-{n:03}.wav", first)
    (mark, tone), known = look([REFERENCE])[0], {}
    for turn in range(rounds + 1):
        fresh = [p for p in sorted((W / "takes").glob("batch-*.wav")) if p not in known]
        known |= dict(zip(fresh, look(fresh))) if fresh else {}
        missing = [n for n in numbers if not any(p.stem[6:9] == f"{n:03}" for p in known)]
        assert not missing, f"No takes for {missing}, run ask first"
        best, bad = {}, []
        for n in numbers:
            # Pitch counts too: the same print an octave lower still sounds like another person.
            rate = {p: float(v @ mark) - 0.8 * max(0, abs(np.log(f / tone)) - 0.1) for p, (v, f) in known.items() if p.stem[6:9] == f"{n:03}"}
            p = max(rate, key=rate.get)
            best[n] = (p, float(known[p][0] @ mark), known[p][1])
            if best[n][1] < voice or abs(np.log(best[n][2] / tone)) > spread:
                bad.append(n)
        print(f"round {turn}: {len(numbers) - len(bad)} of {len(numbers)} takes match, again {bad}", flush=True)
        if not bad or turn == rounds:
            break
        jobs = [(n, cast["seed"] + 1000 * (turn + 1) + k) for n in bad for k in range(2)]
        with pool.ThreadPoolExecutor(8) as ex:
            for line in ex.map(lambda j: attempt(*j), jobs):
                if "NO AUDIO" in line or "FAILED" in line:
                    print(line, flush=True)
    for n, (p, v, f) in best.items():
        shutil.copyfile(p, W / f"batch-{n:03}.wav")
        print(f"batch {n}: {p.stem[10:]} voice {v:.2f} pitch {f:.0f}")


def same():
    """Every clip against the reference voice."""
    lines = {k: t for k, t in bank().items() if (W / f"clips/{tag(t)}.wav").is_file()}
    names = ["", *lines]
    seen = dict(zip(names, look([REFERENCE, *(W / f"clips/{tag(t)}.wav" for t in lines.values())])))
    voice, height = ({k: x[i] for k, x in seen.items()} for i in (0, 1))
    # The centre of the clips that are close to the approved take is steadier than the take alone.
    near = [v for k, v in voice.items() if v @ voice[""] > 0.45]
    centre = np.mean(near, 0) / np.linalg.norm(np.mean(near, 0))
    report = {k: [round(float(voice[k] @ centre), 3), round(height[k])] for k in lines}
    (W / "same.json").write_text(json.dumps(report, indent=1))
    poor = {k: dict(voice=v, pitch=f, text=lines[k]) for k, (v, f) in report.items() if v < 0.4 or f > 255}
    (W / "stranger.json").write_text(json.dumps(poor, ensure_ascii=False, indent=1))
    v, f = np.array(list(report.values())).T
    f = f[f > 0]
    print(f"voice print: median {np.median(v):.2f}, lowest {v.min():.2f}. pitch: median {np.median(f):.0f} Hz, 5-95% {np.percentile(f, 5):.0f}-{np.percentile(f, 95):.0f}")
    print(len(lines) - len(poor), "of", len(lines), "clips belong to the chosen speaker")
    for k, x in poor.items():
        print(" ", k, x["voice"], x["pitch"], x["text"][:70])


def redo():
    """Set aside the clips that did not match, so that the next plan renders them again."""
    (W / "rejected").mkdir(exist_ok=True)
    poor = {}
    for name in ("poor.json", "stranger.json"):
        if (W / name).is_file():
            poor |= json.loads((W / name).read_text())
    for r in poor.values():
        clip = W / f"clips/{tag(r['text'])}.wav"
        if clip.is_file():
            clip.replace(W / f"rejected/{tag(r['text'])}-{int(clip.stat().st_mtime)}.wav")


def pack():
    lines = bank()
    index, blob, missing, seconds = {}, bytearray(), [], 0
    for k, t in lines.items():
        clip = W / f"clips/{tag(t)}.wav"
        if not clip.is_file():
            missing.append(k)
            continue
        a = load(clip)
        e = loudness(a)
        level = np.sqrt((e[e > np.percentile(e, 95) * 0.1] ** 2).mean())
        gain = min(0.115 / level, 0.89 / np.abs(a).max())
        mp3 = subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(RATE), "-ac", "1", "-i", "-", "-ar", "24000", "-c:a",
             "libmp3lame", "-b:a", "40k", "-map_metadata", "-1", "-fflags", "+bitexact", "-f", "mp3", "-"],
            input=(a * gain).astype("<f4").tobytes(), capture_output=True, check=True,
        ).stdout
        index[k] = [len(blob), len(mp3), round(len(a) / RATE, 2)]
        blob += mp3
        seconds += len(a) / RATE
    header = json.dumps({"index": index}, separators=(",", ":"), ensure_ascii=False).encode()
    header += b" " * (-len(header) % 4)
    out = ROOT / "assets/live/sberkot_voice.bin"
    out.write_bytes(struct.pack("<I", len(header)) + header + blob)
    print(f"{len(index)} of {len(lines)} lines, {seconds:.0f} s, {out.stat().st_size / 1048576:.2f} MB. Missing: {missing}")


if __name__ == "__main__":
    what, rest = sys.argv[1], sys.argv[2:]
    if what == "lead":
        lead(list(map(int, rest)))
        sys.exit()
    if what == "best":
        best(int(rest[0]))
        sys.exit()
    if what == "match":
        match(*map(int, rest[:1]))
        sys.exit()
    ask([int(x) for x in rest]) if what == "ask" else dict(plan=plan, cut=cut, hear=hear, same=same, redo=redo, pack=pack)[what]()
