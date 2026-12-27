#!/usr/bin/env python3
"""Строит карту path_id -> класс MonoScript, чтобы разбирать MonoBehaviour.

Запуск: python3 extract_script_map.py [<game_data_dir>] [<out_script_map.json>]
По умолчанию: game/ULTRAKILL_Data  script_map.json (в текущем каталоге)
Формат: {"<path_id>": {"ns": "<namespace>", "class": "<name>", "asm": "<assembly>"}}
"""
import json
import os
import sys

import UnityPy

IN_DIR = sys.argv[1] if len(sys.argv) > 1 else "game/ULTRAKILL_Data"
OUT_FILE = sys.argv[2] if len(sys.argv) > 2 else "script_map.json"
SKIP_DIRS = {"Managed", "MonoBleedingEdge", "Resources"}
CONTAINER_EXT = {".assets", ".bundle", ".unity3d", ".unity"}


def iter_containers(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in sorted(dirnames) if d not in SKIP_DIRS]
        for filename in sorted(filenames):
            if os.path.splitext(filename)[1].lower() in CONTAINER_EXT:
                yield os.path.join(dirpath, filename)


def main():
    mapping = {}
    conflicts = 0
    for path in iter_containers(IN_DIR):
        try:
            env = UnityPy.load(path)
        except Exception as exc:
            print(f"load fail {path}: {exc}", flush=True)
            continue
        for obj in env.objects:
            if obj.type.name != "MonoScript":
                continue
            try:
                script = obj.read()
            except Exception as exc:
                print(f"warn MonoScript {path}: {exc}", flush=True)
                continue
            key = str(obj.path_id)
            entry = {
                "ns": str(getattr(script, "m_Namespace", "") or ""),
                "class": str(getattr(script, "m_ClassName", "") or ""),
                "asm": str(getattr(script, "m_AssemblyName", "") or ""),
            }
            if not entry["class"]:
                continue
            previous = mapping.get(key)
            if previous and previous != entry:
                conflicts += 1
                continue
            mapping[key] = entry
    os.makedirs(os.path.dirname(OUT_FILE) or ".", exist_ok=True)
    with open(OUT_FILE, "w", encoding="utf-8") as handle:
        json.dump(mapping, handle, ensure_ascii=False, sort_keys=True)
    print(f"script map entries: {len(mapping)}, conflicts skipped: {conflicts}, wrote {OUT_FILE}")


if __name__ == "__main__":
    main()
