"""Read-only catalog diagnostics for Wikimedia Commons semantic categories.

NOT a release/approval tool. Does not upload or publish.
"""
from __future__ import annotations
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.auto_premium_sources import fetch_json,COMMONS_API,candidate_from_api

CATEGORIES=[
 "Category:Houses in Brazil",
 "Category:Custom houses in Brazil",
 "Category:Interiors of houses in Brazil",
 "Category:Residential buildings in Brazil",
 "Category:Apartment buildings in Brazil",
 "Category:Residential buildings",
 "Category:Objects on desks",
 "Category:Desks in use",
 "Category:Computer desks",
 "Category:Office desks",
 "Category:Home offices",
]
def main():
    stats=[]
    for cat in CATEGORIES:
        try:
            data=fetch_json(COMMONS_API,{
               "action":"query","format":"json","formatversion":"2",
               "generator":"categorymembers","gcmtitle":cat,
               "gcmtype":"file","gcmlimit":50,
               "prop":"imageinfo","iiprop":"url|size|mime|sha1|extmetadata",
               "iiurlwidth":2400,
               "iiextmetadatafilter":"LicenseShortName|LicenseUrl|Artist|Copyrighted",
            })
            pages=(data.get("query") or {}).get("pages") or []
            suitable=[y for p in pages if (y:=candidate_from_api(p,set())) is not None]
            stats.append({"category":cat,"count":len(pages),"eligible":len(suitable),
                         "samples":[{"title":s["title"],"license":s["license_name"]}
                                    for s in suitable[:3]],"errors":data.get("errors")})
        except Exception as exc:
            stats.append({"category":cat,"error":type(exc).__name__})
    print("COMMONS_CATEGORY_DIAGNOSTIC "+json.dumps(stats,ensure_ascii=False))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
