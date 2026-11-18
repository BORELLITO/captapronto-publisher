"""Read-only live availability probe; never downloads, publishes, or saves media."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.auto_premium_sources import SEARCH_TERMS, search_sources, AssetSourceError


def main() -> int:
    sample = SEARCH_TERMS["posicionamento"]
    try:
        sources = search_sources(sample, set(), 3, "2026-11-19")
    except AssetSourceError as exc:
        print("COMMONS_PROBE_UNAVAILABLE: " + str(exc))
        return 1
    print("COMMONS_PROBE_VALID: " + json.dumps([
        {"id": x["id"], "license": x["license_name"], "origin": x["source_page"]}
        for x in sources
    ], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
