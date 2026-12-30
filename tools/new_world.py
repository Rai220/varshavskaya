"""Start your own world: copy the engine and the build scripts to my_world/, without the data and the cat of the example.

python tools/new_world.py            my_world/
python tools/new_world.py garden     garden/
An existing folder is never overwritten."""

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENE = "core.py stage.py finish.py optics.py readback.py render.py unwrap.py path_check.py create.sh inspect.sh requirements.txt".split()
SKIP = ("cat", "test_cat", "test_play", "test_ui", "test_life", "test_voice", "test_vr_cat")


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "my_world"
    out = ROOT / name
    if Path(name).name != name or name in {"src", "assets", "docs", "tools", "video", "views", "work"}:
        raise SystemExit("Нужно простое имя новой папки, например my_world.")
    if out.exists():
        raise SystemExit(f"Папка {name} уже есть, я её не трогаю.")
    for d in ("src/live", "assets/live", "views/compare", "work"):
        (out / d).mkdir(parents=True)
    for f in SCENE:
        shutil.copy2(ROOT / "src" / f, out / "src" / f)
    for f in sorted((ROOT / "src/live").iterdir()):
        if f.is_file() and not f.stem.startswith(SKIP):
            shutil.copy2(f, out / "src/live" / f.name)
    build = out / "src/live/build.py"
    text = build.read_text()
    for key in ("TITLE", "DESCRIPTION", "PUBLIC"):
        line = next(l for l in text.splitlines() if l.startswith(key + " = "))
        text = text.replace(line, f'{key} = "{"Мой мир" if key == "TITLE" else ""}"')
    build.write_text(text)
    (out / "work/progress.md").write_text("# Ход работы\n\n## Сделано\n\n## Проверено\n\n## Предположения\n\n## Вопросы хозяину видео\n\n## Дальше\n")
    print(f"Готово: {name}/. Движок пока настроен на Варшавскую, что заменить, написано в AGENTS.md.")


if __name__ == "__main__":
    main()
