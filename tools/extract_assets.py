#!/usr/bin/env python3
"""Вытаскивает ассеты ULTRAKILL из Unity-контейнеров через UnityPy.

Проходит все контейнеры в game/ULTRAKILL_Data (кроме Managed и
MonoBleedingEdge), сохраняет текстуры/спрайты/звук/текст и пишет
JSON-инвентарь всех объектов по файлам.
"""
import json
import os
import re
import sys
import traceback
from collections import Counter, defaultdict

import UnityPy

IN_DIR = sys.argv[1] if len(sys.argv) > 1 else "game/ULTRAKILL_Data"
OUT_DIR = sys.argv[2] if len(sys.argv) > 2 else "assets"
SKIP_DIRS = {"Managed", "MonoBleedingEdge", "Resources"}
DATA_EXT = {".assets", ".bundle", ".unity3d", ".unity", ".resource", ".resS"}
# .resS/.resource — стриминговые потоки данных, их подтягивает соседний .assets
CONTAINER_EXT = {".assets", ".bundle", ".unity3d", ".unity"}


def safe_name(name: str) -> str:
    name = name.replace("\\", "/").strip("/")
    name = re.sub(r"^Assets/", "", name)
    name = name.replace("/", "__")
    name = re.sub(r'[<>:"|?*\x00-\x1f]', "_", name)
    return name[:180] or "unnamed"


def iter_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in sorted(dirnames) if d not in SKIP_DIRS]
        for fn in sorted(filenames):
            ext = os.path.splitext(fn)[1].lower()
            if ext in CONTAINER_EXT:
                yield os.path.join(dirpath, fn)


def obj_key(env, obj):
    # Берём путь из addressables, чтобы имена совпадали с путями игры.
    try:
        if obj.path_id in env.container:
            return env.container[obj.path_id]
    except Exception:
        pass
    try:
        return obj.peek_name()
    except Exception:
        try:
            return obj.read().m_Name
        except Exception:
            return f"pid_{obj.path_id}"


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    stats = Counter()
    files_ok = 0
    files_fail = []
    inventory = []
    extracted = {"textures": 0, "sprites": 0, "audio": 0, "text": 0, "meshes": 0}
    errors = Counter()

    file_list = list(iter_files(IN_DIR))
    print(f"containers found: {len(file_list)}", flush=True)

    for idx, path in enumerate(file_list, 1):
        rel = os.path.relpath(path, IN_DIR)
        try:
            env = UnityPy.load(path)
        except Exception as e:
            files_fail.append((rel, str(e)))
            continue
        files_ok += 1
        file_types = Counter()
        for obj in env.objects:
            tname = obj.type.name
            stats[tname] += 1
            file_types[tname] += 1
            try:
                key = obj_key(env, obj)
            except Exception:
                key = f"pid_{obj.path_id}"
            inventory.append({
                "file": rel,
                "path_id": obj.path_id,
                "type": tname,
                "name": str(key),
            })
            try:
                if tname == "Texture2D":
                    data = obj.read()
                    out = os.path.join(OUT_DIR, "textures", safe_name(key) + ".png")
                    os.makedirs(os.path.dirname(out), exist_ok=True)
                    img = data.image
                    img.save(out)
                    extracted["textures"] += 1
                elif tname == "Sprite":
                    data = obj.read()
                    out = os.path.join(OUT_DIR, "sprites", safe_name(key) + ".png")
                    os.makedirs(os.path.dirname(out), exist_ok=True)
                    data.image.save(out)
                    extracted["sprites"] += 1
                elif tname == "AudioClip":
                    data = obj.read()
                    samples = data.samples
                    if samples:
                        for sname, sdata in samples.items():
                            ext = ".wav"
                            if isinstance(sdata, bytes) and sdata[:4] == b"OggS":
                                ext = ".ogg"
                            elif isinstance(sdata, bytes) and sdata[:4] == b"RIFF":
                                ext = ".wav"
                            base = safe_name(key + "__" + sname)
                            if not base.lower().endswith(ext):
                                base += ext
                            out = os.path.join(OUT_DIR, "audio", base)
                            os.makedirs(os.path.dirname(out), exist_ok=True)
                            with open(out, "wb") as f:
                                f.write(sdata)
                        extracted["audio"] += 1
                elif tname == "TextAsset":
                    data = obj.read()
                    raw = bytes(data.m_Script) if not isinstance(data.m_Script, str) else data.m_Script.encode("utf-8", "surrogateescape")
                    ext = ".txt"
                    low = key.lower()
                    for cand in (".json", ".csv", ".xml", ".yaml", ".txt", ".bytes"):
                        if low.endswith(cand):
                            ext = cand
                            break
                    out = os.path.join(OUT_DIR, "text", safe_name(key) + ext)
                    os.makedirs(os.path.dirname(out), exist_ok=True)
                    with open(out, "wb") as f:
                        f.write(raw)
                    extracted["text"] += 1
                elif tname == "Mesh":
                    data = obj.read()
                    out = os.path.join(OUT_DIR, "meshes", safe_name(key) + ".obj")
                    os.makedirs(os.path.dirname(out), exist_ok=True)
                    # У UnityPy есть простенький экспортёр OBJ для мешей
                    with open(out, "w", encoding="utf-8") as f:
                        f.write(data.export())
                    extracted["meshes"] += 1
            except Exception as e:
                errors[tname] += 1
                if errors[tname] <= 2:
                    print(f"  warn {rel} {tname}: {e}", flush=True)
        if idx % 25 == 0 or idx == len(file_list):
            print(f"[{idx}/{len(file_list)}] {rel} types={dict(file_types)} extracted={extracted}", flush=True)

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "inventory.json"), "w", encoding="utf-8") as f:
        json.dump({"stats": dict(stats), "files_ok": files_ok, "files_fail": files_fail,
                   "extracted": extracted, "errors": dict(errors), "objects": inventory},
                  f, ensure_ascii=False)

    print("\n=== DONE ===")
    print("files ok:", files_ok, "fail:", len(files_fail))
    print("objects:", sum(stats.values()))
    for k, v in stats.most_common():
        print(f"  {k:24s} {v}")
    print("extracted:", extracted)
    print("errors:", dict(errors))


if __name__ == "__main__":
    main()
