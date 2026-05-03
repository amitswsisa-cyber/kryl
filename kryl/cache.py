import json
import os
from pathlib import Path
from typing import Any

CACHE_FILE = Path("kryl_cache.json")

def read_cache(key: str) -> list[dict[str, Any]] | None:
    if not CACHE_FILE.exists():
        return None
    try:
        with CACHE_FILE.open("r", encoding="utf-8") as f:
            cache = json.load(f)
            return cache.get(key)
    except (json.JSONDecodeError, IOError):
        return None

def write_cache(key: str, data: list[dict[str, Any]]) -> None:
    cache = {}
    if CACHE_FILE.exists():
        try:
            with CACHE_FILE.open("r", encoding="utf-8") as f:
                cache = json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    cache[key] = data
    with CACHE_FILE.open("w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2, ensure_ascii=False)
