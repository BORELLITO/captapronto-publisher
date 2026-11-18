"""Read-only live availability probe; never downloads, publishes, or saves media."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.auto_premium_sources import SEARCH_TERMS, search_sources, AssetSourceError, fetch_json, COMMONS_API, download_photograph


def main() -> int:
    sample = SEARCH_TERMS["posicionamento"]
    try:
        basic = fetch_json(COMMONS_API, {
            "action": "query", "format": "json", "formatversion": "2",
            "generator": "search", "gsrsearch": sample[0],
            "gsrnamespace": 6, "gsrlimit": 12,
            "prop": "imageinfo", "iiprop": "url|size|mime|sha1|extmetadata",
            "iiurlwidth": 2400,
            "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist|Copyrighted",
        })
        pages = (basic.get("query") or {}).get("pages") or []
        print("COMMONS_DIAGNOSTIC: " + json.dumps({
            "keys": list(basic),
            "errors": basic.get("errors"),
            "page_count": len(pages),
            "samples": [{
                "title": item.get("title"),
                "info_keys": list((item.get("imageinfo") or [{}])[0]),
                "license": (((item.get("imageinfo") or [{}])[0].get("extmetadata") or {}).get("LicenseShortName") or {}).get("value"),
                "license_url": (((item.get("imageinfo") or [{}])[0].get("extmetadata") or {}).get("LicenseUrl") or {}).get("value"),
                "mime": (item.get("imageinfo") or [{}])[0].get("mime"),
            } for item in pages[:5]],
        }, ensure_ascii=False))
    except Exception as err:
        print("COMMONS_DIAGNOSTIC_FAILED: " + str(err.__class__.__name__))
    try:
        sources = search_sources(sample, set(), 3, "2026-11-19")
    except AssetSourceError as exc:
        print("COMMONS_PROBE_UNAVAILABLE: " + str(exc))
        return 1
    print("COMMONS_PROBE_VALID: " + json.dumps([
        {"id": x["id"], "license": x["license_name"], "origin": x["source_page"]}
        for x in sources
    ], ensure_ascii=False))
    try:
        photo = download_photograph(sources[0])
        print(f"COMMONS_PHOTO_DOWNLOAD_OK: {photo.width}x{photo.height} RGB")
        photo.close()
    except Exception as exc:
        print(f"COMMONS_PHOTO_DOWNLOAD_FAILED: {exc.__class__.__name__}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
