# ULTRAKILL — extraction toolkit (Python, UnityPy)

Скрипты для самостоятельного извлечения ассетов, данных и метаданных из локальной копии игры **ULTRAKILL** (Unity 2022.3.29f1, Mono, Steam buildid 22957324 / Patch 17d4).

В репозитории **нет** ассетов, декомпилированного кода или данных игры — только код инструментов. Скрипты работают с файлами из вашей собственной установленной копии игры.

## Что нужно для работы / What you need

**RU.** Репозиторий содержит **только инструменты** — игру и её файлы он не поставляет. Для запуска скриптов потребуется ваша собственная копия ULTRAKILL, а именно:

- каталог с данными игры (в Steam-версии — `ULTRAKILL_Data/`: `sharedassets*.assets`, `resources.assets`, `StreamingAssets/aa/...`) — для скриптов из `tools/`. Точная раскладка файлов может отличаться от сборки к сборке: путь всегда передаётся аргументом;
- оригинальный `Assembly-CSharp.dll` (обычно в `<game_data>/Managed/`) — если вы дополнительно разбираете игровую логику (декомпиляция/реверс кода). В репозитории этот файл не лежит и не распространяется.

**Рекомендуется купить игру в Steam** (или у официального издателя) — это поддержка разработчиков и единственный легальный способ получить нужные файлы. Используйте только свою лицензионную копию.

**EN.** This repository contains **tools only** — it does not ship the game or any of its files. To run the scripts you need your own copy of ULTRAKILL:

- the game data directory (in the Steam version: `ULTRAKILL_Data/`, containing `sharedassets*.assets`, `resources.assets`, `StreamingAssets/aa/...`) — for the scripts in `tools/`. File layout may vary between builds: always pass your actual path as an argument;
- the original `Assembly-CSharp.dll` (usually under `<game_data>/Managed/`) — if you also analyze the game logic (decompilation / reverse engineering). This file is not included or redistributed here.

**You are strongly encouraged to buy the game on Steam** (or from an official publisher) to support the developers and obtain the files legally. Use your own licensed copy only.

## Требования

- Python 3.10+
- [UnityPy](https://github.com/K0lb3/UnityPy) `1.25.4` (ставит Pillow как зависимость)
- ~15 ГБ свободного места на диске для полного прогона
- Для `extract_all_data.py` — желательно 8+ ГБ RAM; скрипт идёт по одному контейнеру за раз и освобождает память после каждого

```bash
pip install -r requirements.txt
```

## Подготовка данных

Скопируйте каталог с данными игры (в Steam-версии — `ULTRAKILL_Data`) в `game/ULTRAKILL_Data` в корне проекта (внутри должны быть `sharedassets*.assets`, `resources.assets`, `StreamingAssets/aa/...`). Если структура вашей копии отличается — не переименовывайте ничего, просто передайте правильный путь первым аргументом; скрипты принимают каталог с данными и папку вывода аргументами:

```bash
python3 tools/<script>.py <game_data_dir> <assets_dir>
```

## Порядок запуска

```bash
# 1. Карта MonoScript: path_id -> класс (нужна для группировки MonoBehaviour)
python3 tools/extract_script_map.py game/ULTRAKILL_Data tools/script_map.json

# 2. Текстуры, спрайты, аудио, TextAsset, меши + inventory.json
python3 tools/extract_assets.py game/ULTRAKILL_Data assets

# 3. Материалы (Material typetree -> JSON)
python3 tools/extract_materials.py game/ULTRAKILL_Data assets

# 4. Шейдеры (распакованный текст -> .shader)
python3 tools/extract_shaders.py game/ULTRAKILL_Data assets

# 5. Полный typetree-дамп всех остальных объектов (JSONL по классам)
python3 tools/extract_all_data.py game/ULTRAKILL_Data assets

# 6. Addressables catalog.json -> читаемая карта ключей/записей
python3 tools/extract_addressables.py game/ULTRAKILL_Data/StreamingAssets/aa/catalog.json assets/addressables.json
```

Примерные результаты для 17d4: 3.28 млн объектов в 85 контейнерах, ~3.5 тыс. PNG-текстур, ~900 спрайтов, ~1.4 тыс. WAV (4.4 ГБ), ~84 тыс. OBJ, 3.5 тыс. материалов, ~160 уникальных шейдеров, 3.0 ГБ JSONL с данными.

## Что делает каждый скрипт

| Скрипт | Вход | Выход |
|---|---|---|
| `tools/extract_script_map.py` | все контейнеры | `script_map.json`: `path_id` MonoScript → `{ns, class, asm}` |
| `tools/extract_assets.py` | все контейнеры | `assets/textures/*.png`, `assets/sprites/*.png`, `assets/audio/*.wav\|*.ogg`, `assets/text/*`, `assets/meshes/*.obj`, `assets/inventory.json` |
| `tools/extract_materials.py` | все контейнеры | `assets/materials/<name>.json` |
| `tools/extract_shaders.py` | все контейнеры | `assets/shaders/<name>.shader` |
| `tools/extract_all_data.py` | все контейнеры | `assets/data/<Class>.jsonl`, `assets/data_summary.json`, чекпоинт `tools/data_done.json` |
| `tools/extract_addressables.py` | `catalog.json` | `assets/addressables.json` |

### Формат `assets/data/*.jsonl`

Одна строка — один объект Unity:

```json
{"file": "StreamingAssets/aa/StandaloneWindows64/...bundle", "path_id": -123456789, "name": "WeaponDescriptor", "data": { "...typetree...": "..." }}
```

- `MonoBehaviour` раскладываются по классам через `script_map.json` (при отсутствии карты — в `UnknownScript.jsonl`).
- Уже экспортированные типы (`Texture2D`, `Sprite`, `AudioClip`, `Mesh`, `Material`, `Shader`, `TextAsset`, `Cubemap`, `RenderTexture`, `AssetBundle`) в `data/` не дублируются.
- Имя объекта берётся из `m_Name`, иначе `pid_<path_id>`; для материалов/шейдеров/Addressables-сущностей приоритет у container path.
- `extract_all_data.py` чекпоинтится по контейнерам в `tools/data_done.json`: при рестарте уже пройденные файлы пропускаются. Для чистого перегона удалите чекпоинт и `assets/data/`.
- Скрипт чувствителен к имени выходного файла класса: `safe_name` укладывает namespace/классы в один файл `<Class>.jsonl`; файлы открываются в режиме дозаписи.

### Addressables: как устроен `catalog.json`

`catalog.json` хранит `m_KeyDataString`, `m_BucketDataString`, `m_EntryDataString` как base64-бинарные блобы:

- **KeyData**: `int32 count`, затем ключи: `uint8 type` + payload.
  - `0` — `int32 byte_length` + UTF-8 байты
  - `1` — `int32 byte_length` + UTF-16LE байты
- **BucketData**: `int32 count`, затем на ключ: `int32 key_data_offset`, `int32 entry_count`, `int32[entry_count]` индексов записей.
- **EntryData**: `int32 count`, затем 7 × `int32` на запись:
  `internalIdIdx`, `providerIdx`, `dependencyHash`, `hash`, `dataOffset`, `primaryKeyIdx`, `resourceTypeIdx`.
- `m_InternalIds[]` содержит пути к бандлам с префиксом `{UnityEngine.AddressableAssets.Addressables.RuntimePath}\StandaloneWindows64\...`; скрипт убирает префикс в поле `localPath`.

### Шейдеры

У Shader-объектов в addressable-бандлах `m_Name` пустой — реальное имя лежит в `m_ParsedForm.m_Name` (`ULTRAKILL/BakeVertexLights`, `psx/...` и т.д.). `extract_shaders.py` берёт его и дедуплицирует одинаковые имена, оставляя самый длинный экспорт.

## Ограничения и известные особенности

- **Пустые текстуры**: часть `Texture2D` имеет `width=0, height=0` (стриминговые placeholder-атласы вроде SDF/font) — конвертировать нечего, UnityPy бросает ошибку.
- **Пустые меши**: ~1.9 тыс. `Mesh` с `m_VertexCount == 0` / без вершин — OBJ не генерируется (`export_mesh_obj` возвращает `False`).
- **MonoBehaviour без typetree**: единичные объекты (порядка 26) не читаются `read_typetree()`.
- **Shaders**: единичные шейдеры (порядка 15) падают на `export()` в UnityPy.
- **VideoClip**: в `data/` попадает только typetree-метадата; сами видео-потоки лежат внутри бандлов и отдельно не экспортируются.
- **Память**: `UnityPy.load()` грузит контейнер целиком; крупнейшие бандлы (`models.bundle` ~556 МБ, `other_assets_all` ~497 МБ, `shaders.bundle` ~421 МБ) требуют несколько ГБ RAM. `extract_all_data.py` после каждого контейнера делает `del env; gc.collect()`.
- **Скорость записи**: `extract_all_data.py` пишет миллионы мелких JSONL-строк; на HDD/переполненном диске это узкое место, запускайте без параллельных тяжёлых процессов.
- **Звук**: `AudioClip.samples` возвращает готовые WAV/OGG потоки (декодированный PCM для WAV); гигантские музыкальные треки могут занимать сотни МБ каждый.
- **Сцены/префабы**: иерархии (`GameObject` ↔ `Transform` ↔ компоненты) полностью присутствуют в `assets/data/` как typetree. Сборка обратно в `.unity`/`.prefab` в этот набор не входит.

## Правовое примечание и дисклеймер / Legal notice & disclaimer

### RU

Игра ULTRAKILL и её ассеты — собственность New Blood Interactive / Arsi «Hakita» Patala и лицензиаров. Этот репозиторий содержит только оригинальный код скриптов (лицензия AGPL-3.0-only, см. `LICENSE`) и не распространяет ассеты, бинарники игры, `Assembly-CSharp.dll` или декомпилированный код.

- Инструменты предоставляются **«как есть»**, без каких-либо гарантий, явных или подразумеваемых.
- **Автор не несёт никакой ответственности** за любой прямой или косвенный ущерб, потерю данных, блокировку аккаунтов, нарушение условий сервиса или иные последствия использования этих скриптов.
- Используйте инструменты только на принадлежащей вам копии игры и в соответствии с применимым законодательством и правилами платформы.
- Не публикуйте и не распространяйте извлечённые ассеты, декомпилированный код и другие материалы игры — это нарушает авторские права правообладателя.
- Если вам нужна игра — **купите её в Steam** и поддержите разработчиков.

### EN

ULTRAKILL and all of its assets are the property of New Blood Interactive / Arsi "Hakita" Patala and their licensors. This repository contains only original script code (AGPL-3.0-only license, see `LICENSE`); it does not redistribute game assets, game binaries, `Assembly-CSharp.dll` or decompiled code.

- The tools are provided **"as is"**, without warranty of any kind, express or implied.
- **The author accepts no liability** for any direct or indirect damages, data loss, account bans, terms-of-service violations or any other consequences arising from the use of these scripts.
- Use the tools only with a copy of the game you legitimately own, and in compliance with applicable law and platform rules.
- Do not publish or redistribute extracted assets, decompiled code or any other game materials — doing so infringes the copyright holder's rights.
- If you want the game, **buy it on Steam** and support the developers.

## Проверено на

- ULTRAKILL Patch 17d4, Steam buildid 22957324, Unity 2022.3.29f1, Mono backend
- UnityPy 1.25.4, Python 3.12
