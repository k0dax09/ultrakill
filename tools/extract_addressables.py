#!/usr/bin/env python3
"""Разбор Unity Addressables catalog.json в читаемый JSON.

Декодирует m_KeyDataString, m_BucketDataString и m_EntryDataString
(это base64-бинарные блобы) из game/ULTRAKILL_Data/StreamingAssets/aa/catalog.json.

Ключи в KeyDataString: байт типа, потом payload.
  0 -> int32 длина + UTF-8
  1 -> int32 длина + UTF-16LE
Запись в m_EntryDataString: заголовок int32 count, дальше по 7 int32:
  internalIdIdx, providerIdx, dependencyHash, hash, dataOffset, primaryKeyIdx, typeIdx

Запуск: python3 extract_addressables.py [<catalog.json>] [<out.json>]
По умолчанию: game/ULTRAKILL_Data/StreamingAssets/aa/catalog.json
              assets/addressables.json
"""
import base64
import json
import os
import struct
import sys
from collections import Counter

CATALOG = sys.argv[1] if len(sys.argv) > 1 else "game/ULTRAKILL_Data/StreamingAssets/aa/catalog.json"
OUT_FILE = sys.argv[2] if len(sys.argv) > 2 else "assets/addressables.json"


def parse_keys(blob: bytes):
    count = struct.unpack_from("<i", blob, 0)[0]
    pos = 4
    keys = []
    for _ in range(count):
        key_type = blob[pos]
        pos += 1
        if key_type == 0:
            length = struct.unpack_from("<i", blob, pos)[0]
            pos += 4
            keys.append(blob[pos:pos + length].decode("utf-8"))
            pos += length
        elif key_type == 1:
            length = struct.unpack_from("<i", blob, pos)[0]
            pos += 4
            keys.append(blob[pos:pos + length].decode("utf-16le"))
            pos += length
        else:
            raise ValueError(f"unknown key type {key_type} at offset {pos - 1}")
    return keys


def parse_buckets(blob: bytes):
    count = struct.unpack_from("<i", blob, 0)[0]
    pos = 4
    buckets = []
    for _ in range(count):
        _key_offset, entry_count = struct.unpack_from("<ii", blob, pos)
        pos += 8
        buckets.append(list(struct.unpack_from(f"<{entry_count}i", blob, pos)))
        pos += 4 * entry_count
    return buckets


def localize(internal_id: str) -> str:
    return internal_id.replace("{UnityEngine.AddressableAssets.Addressables.RuntimePath}\\", "").replace("\\", "/")


def main():
    with open(CATALOG, encoding="utf-8") as handle:
        catalog = json.load(handle)
    keys = parse_keys(base64.b64decode(catalog["m_KeyDataString"]))
    buckets = parse_buckets(base64.b64decode(catalog["m_BucketDataString"]))
    entry_blob = base64.b64decode(catalog["m_EntryDataString"])
    entry_count = struct.unpack_from("<i", entry_blob, 0)[0]
    records = [struct.unpack_from("<7i", entry_blob, 4 + 28 * i) for i in range(entry_count)]
    if len(buckets) != len(keys):
        raise ValueError(f"bucket/key mismatch: {len(buckets)} != {len(keys)}")

    internal_ids = catalog["m_InternalIds"]
    providers = catalog["m_ProviderIds"]
    resource_types = [item["m_ClassName"] for item in catalog["m_resourceTypes"]]

    entries = []
    for r in records:
        entries.append({
            "internalId": internal_ids[r[0]],
            "localPath": localize(internal_ids[r[0]]),
            "provider": providers[r[1]],
            "dependencyHash": r[2],
            "hash": r[3],
            "dataOffset": r[4],
            "primaryKeyIndex": r[5],
            "type": resource_types[r[6]],
        })

    out = {
        "locatorId": catalog["m_LocatorId"],
        "buildResultHash": catalog["m_BuildResultHash"],
        "internalIdCount": len(internal_ids),
        "entryCount": len(entries),
        "keyCount": len(keys),
        "entries": entries,
        "keys": {keys[i]: bucket for i, bucket in enumerate(buckets)},
    }
    os.makedirs(os.path.dirname(OUT_FILE) or ".", exist_ok=True)
    with open(OUT_FILE, "w", encoding="utf-8") as handle:
        json.dump(out, handle, ensure_ascii=False)
    print(f"entries: {len(entries)}, keys: {len(keys)}, wrote {OUT_FILE}")
    print("top types:", Counter(e["type"] for e in entries).most_common(10))


if __name__ == "__main__":
    main()
