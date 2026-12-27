#!/usr/bin/env python3
"""Дамп всех Unity Shader из контейнеров ULTRAKILL в текст (.shader).

У Shader из addressable-бандлов m_Name пустой — настоящее имя лежит
в m_ParsedForm.m_Name. Одинаковые имена из разных бандлов схлопываются:
остаётся самый длинный экспорт.

Запуск: python3 extract_shaders.py [<game_data_dir>] [<assets_dir>]
По умолчанию: game/ULTRAKILL_Data  assets
Пишет:  assets/shaders/<name>.shader
"""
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


def iter_containers(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in sorted(dirnames) if d not in SKIP_DIRS]
        for filename in sorted(filenames):
            if os.path.splitext(filename)[1].lower() in CONTAINER_EXT:
                yield os.path.join(dirpath, filename)


def main():
    out_dir = os.path.join(OUT_DIR, "shaders")
    os.makedirs(out_dir, exist_ok=True)
    best = {}
    total = 0
    errors = 0
    for path in iter_containers(IN_DIR):
        try:
            env = UnityPy.load(path)
        except Exception as exc:
            print(f"load fail {path}: {exc}", flush=True)
            continue
        for obj in env.objects:
            if obj.type.name != "Shader":
                continue
            total += 1
            try:
                shader = obj.read()
                name = shader.m_Name
                if not name:
                    try:
                        name = shader.m_ParsedForm.m_Name
                    except Exception:
                        name = None
                name = name or f"pid_{obj.path_id}"
                text = shader.export()
                if text and (name not in best or len(text) > len(best[name])):
                    best[name] = text
            except Exception as exc:
                errors += 1
                if errors <= 5:
                    print(f"warn Shader {path}: {exc}", flush=True)
    for name, text in best.items():
        with open(os.path.join(out_dir, safe_name(name) + ".shader"), "w", encoding="utf-8") as handle:
            handle.write(text)
    print(f"shaders total: {total}, unique written: {len(best)}, errors: {errors}")


if __name__ == "__main__":
    main()
