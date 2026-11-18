"""Read-only diagnostic of Openverse/WordPress CC0 photographs.

Never download assets or publish. Request three queries only to limit anonymous quota.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

ROOT=Path(__file__).resolve().parents[1]
QUERIES=["residential home exterior","office desk","notebook pen","modern house"]
API="https://api.openverse.org/v1/images/"

def main():
    reports=[]
    for phrase in QUERIES:
        params={"q":phrase,"license":"cc0","category":"photograph",
                "page_size":"20","source":"stocksnap,wordpress"}
        url=API+"?"+urlencode(params)
        try:
            with urlopen(Request(url,headers={"User-Agent":
                    "CaptaProntoPublisher/1.0 (private editorial QA; low request volume)",
                    "Accept":"application/json"}),timeout=20) as response:
                payload=json.loads(response.read(600000).decode())
            items=payload.get("results") or []
            reports.append({
                "query":phrase,"count":payload.get("result_count"),
                "source":"stocksnap,wordpress","retrieved":len(items),
                "examples":[{
                    "title":str(x.get("title") or "")[:85],
                    "license":x.get("license"),
                    "license_url":x.get("license_url"),
                    "creator":str(x.get("creator") or "")[:50], "source":x.get("source"),
                    "width":x.get("width"),"height":x.get("height"),
                    "url_host":urlparse(str(x.get("url") or "")).hostname,
                    "foreign_landing_url":x.get("foreign_landing_url"),
                } for x in items[:4]]
            })
        except Exception as exc:
            reports.append({"query":phrase,"error":type(exc).__name__,
                            "status":getattr(exc,"code",None)})
    print("OPENVERSE_DIAGNOSTIC "+json.dumps(reports,ensure_ascii=False))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
