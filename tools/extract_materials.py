#!/usr/bin/env python3
"""Дамп всех Unity Material из контейнеров ULTRAKILL в JSON.

Запуск: python3 extract_materials.py [<game_data_dir>] [<assets_dir>]
По умолчанию: game/ULTRAKILL_Data  assets
Пишет:  assets/materials/<name>.json
"""
import json
import os
import re
import sys

import UnityPy

IN_DIR = sys.argv[1] if len(sys.argv) > 1 else "game/ULTRAKILL_Data"
OUT_DIR = sys.argv[2] if len(sys.argv) > 2 else "assets"
SKIP_DIRS = {"Managed", "MonoBleedingEdge", "Resources"}
CONTAINER_EXT = {".assets", ".bundle", ".unity3d", ".unity"}


def safe_name(name: str) -> str:
    name = str(name).replace("\\", "/").strip("/")
    name = re.sub(r"^Assets/", "", name)
    name = name.replace("/", "__")
    name = re.sub(r'[<>:"|?*\x00-\x1f]', "_", name)
    return name[:180] or "unnamed"


def jsonable(value):
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, bytes):
        return value.hex()
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    return str(value)


def iter_containers(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in sorted(dirnames) if d not in SKIP_DIRS]
        for filename in sorted(filenames):
            if os.path.splitext(filename)[1].lower() in CONTAINER_EXT:
                yield os.path.join(dirpath, filename)


def main():
    out_dir = os.path.join(OUT_DIR, "materials")
    os.makedirs(out_dir, exist_ok=True)
    written = 0
    errors = 0
    for path in iter_containers(IN_DIR):
        try:
            env = UnityPy.load(path)
        except Exception as exc:
            print(f"load fail {path}: {exc}", flush=True)
            continue
        for obj in env.objects:
            if obj.type.name != "Material":
                continue
            try:
                tree = obj.read_typetree()
                key = None
                try:
                    if obj.path_id in env.container:
                        key = env.container[obj.path_id]
                except Exception:
                    pass
                name = safe_name(key or tree.get("m_Name") or f"pid_{obj.path_id}")
                target = os.path.join(out_dir, name + ".json")
                with open(target, "w", encoding="utf-8") as handle:
                    json.dump(jsonable(tree), handle, ensure_ascii=False, indent=1)
                written += 1
            except Exception as exc:
                errors += 1
                if errors <= 5:
                    print(f"warn Material {path}: {exc}", flush=True)
    print(f"materials written: {written}, errors: {errors}")


if __name__ == "__main__":
    main()
