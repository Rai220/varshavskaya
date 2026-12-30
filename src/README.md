# Исходники Варшавской

Команды выполняются из корня проекта. Проверено на macOS с Blender 5.3, Python 3.12 и Node.js.

```sh
uv venv --python 3.12
uv pip install -r src/requirements.txt
.venv/bin/python -m playwright install chromium
```

## Что где лежит

| Что менять | Файлы |
| --- | --- |
| Порядок сборки, общие функции | `build.py`, `build_parts.py`, `core.py` |
| Дома, окна, витрины, вывески | `architecture.py`, `windows.py`, `shops.py`, `signage.py` |
| Ёлка, посадки, машины, мебель | `fir.py`, `planting.py`, `cars.py`, `street.py` |
| Снег, следы, рельеф, дальний план | `ground.py`, `prints.py`, `terrain.py`, `context.py` |
| Материалы, свет, камеры, дымка | `stage.py`, `finish.py`, `optics.py` |
| Кадры, замеры, камеры видео | `extract.py`, `measure.py`, `intrinsic.py`, `osm.py`, `sitefit.py`, `solve.py`, `calibrate.py` |
| Выправленные текстуры | `unwrap.py`, `shop_textures.py`, `windows.py` |

Начало координат — между торговыми этажами у ёлки. X направлен к пекарне, Y вдоль бульвара, Z вверх, всё в метрах. Камеры видео записаны в `assets/cam.json`.

`recover.py` показывает порядок извлечения материалов из роликов. Повторить его без исходных записей нельзя, а в проекте их нет.

## Собрать сцену Blender

```sh
src/create.sh work/new.blend
FILE=work/new.blend W=1080 SPP=12 src/inspect.sh 1,15,23 sample
```

Первая команда создаёт сцену из `assets/`, вторая рендерит три пробных вида в `work/`. Надписи на нескольких вывесках используют шрифты macOS.

## Обновить прогулку

После изменения геометрии перенесите её из Blender в движок:

```sh
export PATH="/Applications/Blender.app/Contents/MacOS:$PWD/.venv/bin:$PATH"
mkdir -p work/live
REDO=1 blender --factory-startup --disable-autoexec -b work/new.blend --python-exit-code 1 -P src/live/bake.py
blender --factory-startup --disable-autoexec -b work/new.blend --python-exit-code 1 -P src/live/export.py
python src/live/textures.py
python src/live/compile.py
```

Если менялся только интерфейс или поведение, хватит последнего шага:

```sh
.venv/bin/python src/live/build.py
```

Он собирает сайт в `docs/` и отдельный файл `work/live/walk.html`, который открывается без сервера.

## Движок

| Модуль | Задача |
| --- | --- |
| `renderer.js`, `shaders.js`, `weather.js` | Картинка на WebGL 2, отражения, снег и ветер |
| `cpu.js`, `software.cpp` | То же без WebGL. После правки `software.cpp` запустите `zsh src/live/wasm.sh` |
| `navigation.js` | Ходьба, препятствия, поиск пути, места на карте |
| `looking.js` | Обзор мышью с захватом курсора |
| `quality.js` | Размер кадра и эффекты под частоту экрана |
| `vr.js` | WebXR и стереопара |
| `sound.js` | Ветер и шаги, синтез в браузере |
| `cat.js`, `cat_gl.js` | СберКот: походка, жесты, хвост, рисование |
| `cat_play.js`, `cat_fx.js`, `cat_talk.js` | Игры, частицы, реплики |

Кот необязателен: уберите строку с `cat` из `MODULES` в `build.py` и файлы `sberkot*.bin`, прогулка заработает без него.

## Голос СберКота

391 реплика записана плагином Sound в Codex и сложена в `assets/live/sberkot_voice.bin`.

```sh
python src/live/cat_voice.py plan   # пачки по минуте для новых реплик
python src/live/cat_voice.py ask    # запись через Codex
SPK=…/python SPK_MODEL=….onnx python src/live/cat_voice.py match   # оставить дубли одного диктора, остальные перезаписать
python src/live/cat_voice.py cut    # нарезка по паузам
ASR=…/python python src/live/cat_voice.py hear                      # слова совпадают с текстом
SPK=…/python SPK_MODEL=….onnx python src/live/cat_voice.py same    # каждую реплику говорит он же
python src/live/cat_voice.py redo   # отложить неудачные, затем снова plan и ask
python src/live/cat_voice.py pack
```

Один `voice_id` не удерживает диктора: от пачки к пачке голос менялся с мужского на женский. Помогли постоянный `seed`, описание без слов о тембре и отбор дублей по голосовому отпечатку. Для `match` и `same` нужен Python с onnxruntime и kaldi-native-fbank и [модель WeSpeaker](https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34-LM).

## Проверки

```sh
.venv/bin/python src/live/checks.py quick   # без браузера
.venv/bin/python src/live/checks.py         # всё
```

Для проверок VR нужен симулятор шлема: `npm install iwer`. Браузер берётся из Playwright, другой можно указать в переменной `CHROME`.
