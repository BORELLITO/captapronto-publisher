"""Strict WordPress Photo Directory CC0 discovery via Openverse.

Read-only discovery. This is *not* a visual reviewer, rights clearance or
permission to publish. Never trust arbitrary image URLs in aggregator metadata.
"""
from __future__ import annotations

import hashlib
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

API = "https://api.openverse.org/v1/images/"
USER_AGENT = "CaptaProntoPublisher/1.0 (licensed-photo-lookup; no unbounded crawling)"
CC0_URL = "https://creativecommons.org/publicdomain/zero/1.0/"
# Do not fetch arbitrary image hosts passed back by third-party search APIs.
SOURCE_IMAGE_HOSTS = {"pd.w.org"}
SOURCE_LANDING_HOSTS = {"wordpress.org"}
UNSUITABLE_WORDS = (
    "logo", "watermark", "banner", "screenshot", "wordpress logo",
    "selfie", "portrait", "people", "child", "person", "police",
    "church", "temple", "palace", "cathedral", "mosque",
    "house plant", "houseplant", "orchid", "flower", "bouquet",
    "decorative houses", "toy", "dollhouse", "miniature", "model house",
    "christmas", "holiday decoration", "handmade", "craft",
    "lakeside", "waterside", "waterfront", "lake", "river", "island",
    "water pond", "shore", "seaside", "cottage miniature",
    "old house", "old houses", "timber frame", "half timbered", "medieval",
    "chalet", "temple structure", "european castle",
    "nepal", "germany", "france", "italy", "norway", "switzerland",
    "snow", "winter", "snowy", "lighthouse", "white-washed",
    "cobbled", "cobblestone", "tourist", "tourism", "holiday",
    "village", "castle", "old town", "mediterranean", "historical",
    "watercolour", "watercolor", "drawing",
    "alligator", "animal", "reptile", "museum", "castle",
    "milky way", "galaxy", "night sky", "graffiti", "historic",
    "ruin", "cemetery", "hospital", "statue", "sculpture",
    "keyboard brand", "laptop brand", "legos", "advertisement",
    "welcome sign", "welcome", "signboard", "screen door", "barn",
    "padlock", "security lock", "old wood door", "lisbon", "portugal",
    "computer screen", "computer monitor", "coding", "programming",
    "two monitors", "workstation", "office laptop",
    "elevator", "lift door", "push", "pull sign", "commercial glass door",
    "storefront door",
)
# Positive semantics are more stable than growing endless geographic blacklists.
# A bare keyword "door" or "desk" is insufficient to prove housing/fieldwork.
SCENE_REQUIRED_CUES = {
    "door": ("front door", "entrance door", "residential door", "house door",
             "home entrance", "door of a house", "home front door"),
    "office desk": ("notebook", "notepad", "pen", "paper",
                    "stationery", "writing desk", "field notes"),
    "notebook": ("notebook", "notepad", "paper", "pen", "notes"),
    "house": ("house", "residential", "home", "apartment", "facade", "façade"),
}
QUERY_FAMILIES = {
    "house": ("house", "home", "residential building", "residential street", "facade", "façade"),
    "door": ("door", "entrance", "doorway", "gate"),
    "office desk": ("desk", "office", "workspace", "paper", "notebook", "stationery"),
    "notebook": ("notebook", "notepad", "writing", "paper", "pen", "notes"),
}


class OpenverseSourceError(RuntimeError):
    pass


def text_norm(raw: str) -> str:
    return re.sub(r"\s+", " ", str(raw or "").casefold().replace("_", " ")).strip()


def query_family(term: str) -> str | None:
    q = text_norm(term)
    if any(t in q for t in ("house", "home", "residential", "building", "facade", "street")):
        return "house"
    if any(t in q for t in ("door", "gate", "entrance")):
        return "door"
    if any(t in q for t in ("notebook", "notepad", "pen", "paper", "notes")):
        return "notebook"
    if any(t in q for t in ("desk", "office", "workspace")):
        return "office desk"
    return None


def openverse_candidate(row: dict, term: str, blocked: set[str]) -> dict | None:
    """Perform independent exact-origin, CC0, resolution and scene-title checks."""
    category = query_family(term)
    if category is None:
        return None
    if row.get("source") != "wordpress" or row.get("mature") is not False:
        return None
    if row.get("license") != "cc0" or str(row.get("license_url") or "").rstrip("/") != CC0_URL.rstrip("/"):
        return None
    if row.get("category") != "photograph":
        return None
    title = text_norm(row.get("title"))
    names = [
        text_norm(tag.get("name")) for tag in (row.get("tags") or [])[:45]
        if isinstance(tag, dict)
    ]
    # WordPress editorial categories/tags reveal props that titles hide.
    # E.g. "Decorative houses for Christmas" is a TOY, not real property.
    metadata = title + " | " + " | ".join(names)
    if len(title) < 7 or any(w in metadata for w in UNSUITABLE_WORDS):
        return None
    if not any(word in title for word in QUERY_FAMILIES[category]):
        return None
    if not any(positive in title for positive in SCENE_REQUIRED_CUES[category]):
        return None
    try:
        width, height = int(row.get("width") or 0), int(row.get("height") or 0)
    except (ValueError, TypeError):
        return None
    if min(width, height) < 1050 or max(width, height) < 1500:
        return None
    direct, landing = str(row.get("url") or ""), str(row.get("foreign_landing_url") or "")
    src, page = urlparse(direct), urlparse(landing)
    if src.scheme != "https" or src.hostname not in SOURCE_IMAGE_HOSTS:
        return None
    if page.scheme != "https" or page.hostname not in SOURCE_LANDING_HOSTS:
        return None
    if not re.fullmatch(r"/photos/photo/[a-z0-9]+/", page.path):
        return None
    if not src.path.lower().endswith((".jpg", ".jpeg")):
        return None
    openverse_id = str(row.get("id") or "")
    if not re.fullmatch(r"[0-9a-f-]{36}", openverse_id):
        return None
    source_id = "ov-" + openverse_id
    if source_id in blocked:
        return None
    title_raw = re.sub(r"\s+", " ", str(row.get("title") or "")).strip()
    creator = re.sub(r"\s+", " ", str(row.get("creator") or "")).strip()
    return {
        "id": source_id,
        "title": title_raw[:100],
        "artist": creator[:100] or "WordPress Photo Directory contributor",
        "source_page": landing,
        "download_url": direct,
        "license_name": "CC0",
        "license_url": CC0_URL,
        "provider": "WordPress Photo Directory",
        "scene_family": category,
        "source_tags": names[:20],
        "width": width, "height": height,
    }


def query_openverse(term: str, fetcher=None) -> dict:
    params = {
        "q": term, "source": "wordpress", "license": "cc0",
        "category": "photograph", "page_size": "20",
        "page": "1",
    }
    if fetcher:
        return fetcher(API, params)
    req = Request(API + "?" + urlencode(params), headers={
        "User-Agent": USER_AGENT, "Accept": "application/json",
    })
    with urlopen(req, timeout=20) as response:
        if response.geturl().split("?", 1)[0] != API:
            raise OpenverseSourceError("Redirecionamento inesperado de metadados.")
        raw = response.read(600_001)
    if len(raw) > 600_000:
        raise OpenverseSourceError("Resposta Openverse demasiado extensa.")
    result = json.loads(raw.decode("utf-8"))
    if not isinstance(result, dict) or not isinstance(result.get("results"), list):
        raise OpenverseSourceError("Esquema Openverse inesperado.")
    return result


def search_wordpress_cc0(terms: list[str], blocked: set[str], needed: int, date_key: str,
                         *, fetcher=None) -> list[dict]:
    found: dict[str, dict] = {}
    ranks: dict[str, int] = {}
    for rank, term in enumerate(terms[:4]):
        if not query_family(term):
            continue
        try:
            results = query_openverse(term, fetcher).get("results", [])
        except (HTTPError, URLError, TimeoutError, OSError, ValueError,
                OpenverseSourceError, json.JSONDecodeError):
            continue
        for item in results:
            if not isinstance(item, dict):
                continue
            candidate = openverse_candidate(item, term, blocked)
            if candidate is not None:
                found[candidate["id"]] = candidate
                ranks[candidate["id"]] = min(rank, ranks.get(candidate["id"], rank))
        if len(found) >= needed + 3:
            break
    return sorted(
        found.values(),
        key=lambda item: (
            ranks[item["id"]],  # Match most relevant scene term first.
            hashlib.sha256(
                (date_key + ":" + item["id"]).encode("utf-8")
            ).hexdigest(),
        ),
    )[:needed + 5]
