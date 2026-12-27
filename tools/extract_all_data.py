#!/usr/bin/env python3
"""Полный дамп typetree всех объектов Unity из контейнеров ULTRAKILL.

Пишет по JSONL на класс в assets/data/<Name>.jsonl (MonoBehaviour
раскладываются по имени класса из MonoScript).
Чекпоинт по контейнерам в tools/data_done.json — при рестарте уже
пройденное пропускается. Контейнеры идут по одному, чтобы не жрать память.
"""
import gc
import json
import os
import re
import sys
from collections import Counter

import UnityPy

IN_DIR = sys.argv[1] if len(sys.argv) > 1 else "game/ULTRAKILL_Data"
OUT_DIR = sys.argv[2] if len(sys.argv) > 2 else "assets"
HERE = os.path.dirname(os.path.abspath(__file__))
CHECKPOINT = os.path.join(HERE, "data_done.json")
SCRIPT_MAP = "script_map.json" if os.path.exists("script_map.json") else os.path.join(HERE, "script_map.json")
SKIP_DIRS = {"Managed", "MonoBleedingEdge", "Resources"}
CONTAINER_EXT = {".assets", ".bundle", ".unity3d", ".unity"}
# Это уже выгружено файлами (пиксели/меши/звук/материалы/шейдеры/текст),
# их typetree внутри только продублировал бы метаданные.
SKIP_TYPES = {
    "Texture2D", "Sprite", "AudioClip", "Mesh", "Material", "Shader",
    "TextAsset", "Cubemap", "Texture3D", "Texture2DArray", "RenderTexture",
    "AssetBundle",
}


def safe_name(name: str) -> str:
    name = str(name).replace("\\", "/").strip("/")
    name = re.sub(r"^Assets/", "", name)
    name = name.replace("/", "__")
    name = re.sub(r'[<>:"|?*\x00-\x1f]', "_", name)
    return name[:180] or "unnamed"


def iter_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in sorted(dirnames) if d not in SKIP_DIRS]
        for fn in sorted(filenames):
            if os.path.splitext(fn)[1].lower() in CONTAINER_EXT:
                yield os.path.join(dirpath, fn)


def jsonable(v):
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    if isinstance(v, bytes):
        return v.hex()[:512]
    if isinstance(v, dict):
        return {str(k): jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [jsonable(x) for x in v]
    return str(v)


def main():
    os.makedirs(os.path.join(OUT_DIR, "data"), exist_ok=True)
    smap = {}
    if os.path.exists(SCRIPT_MAP):
        with open(SCRIPT_MAP, encoding="utf-8") as f:
            for k, v in json.load(f).items():
                smap[int(k)] = f"{v.get('ns', '')}.{v.get('class', '')}".strip(".")
    else:
        print(f"warning: {SCRIPT_MAP} missing; all MonoBehaviours will go to UnknownScript.jsonl. "
              f"Run extract_script_map.py first.", flush=True)

    done = []
    if os.path.exists(CHECKPOINT):
        try:
            done = json.load(open(CHECKPOINT, encoding="utf-8"))
        except Exception:
            done = []
    done = set(done)

    files = list(iter_files(IN_DIR))
    total = len(files)
    handles = {}
    counts = Counter()
    fails = Counter()

    def handle(key):
        h = handles.get(key)
        if h is None:
            h = open(os.path.join(OUT_DIR, "data", safe_name(key) + ".jsonl"), "a", encoding="utf-8")
            handles[key] = h
        return h

    for idx, path in enumerate(files, 1):
        rel = os.path.relpath(path, IN_DIR)
        if rel in done:
            print(f"[{idx}/{total}] skip {rel}", flush=True)
            continue
        try:
            env = UnityPy.load(path)
        except Exception as e:
            print(f"[{idx}/{total}] LOAD FAIL {rel}: {e}", flush=True)
            fails["load"] += 1
            continue
        local = Counter()
        for obj in env.objects:
            tname = obj.type.name
            if tname in SKIP_TYPES:
                continue
            try:
                tt = obj.read_typetree()
            except Exception:
                fails[tname] += 1
                continue
            if tname == "MonoBehaviour":
                sref = tt.get("m_Script") or {}
                cls = smap.get(sref.get("m_PathID"), "UnknownScript")
                key = cls
            else:
                key = tname
            name = tt.get("m_Name") if isinstance(tt, dict) else None
            rec = {
                "file": rel,
                "path_id": obj.path_id,
                "name": str(name) if name else f"pid_{obj.path_id}",
                "data": jsonable(tt),
            }
            handle(key).write(json.dumps(rec, ensure_ascii=False) + "\n")
            local[key] += 1
            counts[key] += 1
        done.add(rel)
        with open(CHECKPOINT, "w", encoding="utf-8") as f:
            json.dump(sorted(done), f)
        print(f"[{idx}/{total}] {rel}: {sum(local.values())} objects "
              f"(MB total: {sum(counts.values())}) fails={dict(fails)}", flush=True)
        del env
        gc.collect()

    for h in handles.values():
        h.close()
    with open(os.path.join(OUT_DIR, "data_summary.json"), "w", encoding="utf-8") as f:
        json.dump({"objects": sum(counts.values()), "classes": dict(counts.most_common()),
                   "fails": dict(fails), "containers_done": len(done)}, f, ensure_ascii=False, indent=1)
    print("DONE objects:", sum(counts.values()), "types:", len(counts), "fails:", dict(fails), flush=True)


if __name__ == "__main__":
    main()
