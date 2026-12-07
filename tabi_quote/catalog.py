"""Loads data/catalog.json: the single source of truth for lanes, prices and services.

The pricing engine, the data page and the chat widget all read this same file,
so what the demo shows is exactly what it charges.
"""

import json
from functools import lru_cache
from pathlib import Path

CATALOG_PATH = Path(__file__).resolve().parent.parent / "data" / "catalog.json"


@lru_cache
def load() -> dict:
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
