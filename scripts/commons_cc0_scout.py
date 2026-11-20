"""CC0-only Wikimedia Commons shadow scout for CAPTAPRONTO.

The existing publication pipeline is NOT modified. Findings are private review
evidence only: source-page declarations are not independent rights clearance.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.auto_premium_sources import COMMONS_API, USER_AGENT, candidate_from_api, fetch_json
from scripts.creative_style_lock import _dhash, eligible_sources, load_style_lock
from scripts.curated_photo_library import load_inventory
from scripts.visual_source_memory import load_visual_source_vetoes, veto_source

ACCOUNT = "@metodocaptapronto"
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
MAX_BYTES = 16_000_000
MAX_TOPICS = 3
MAX_TERMS_PER_TOPIC = 2
MAX_CANDIDATES_PER_TOPIC = 3
TERMS = {
    "dados-sem-verificar": ("office desk documents", "office meeting notes"),
    "retorno-sem-contexto": ("office meeting table", "professional office desk"),
    "rota-ineficiente": ("residential street", "residential neighborhood"),
    "primeira-observacao": ("modern residential facade", "residential street"),
    "preparo-documental": ("office meeting paperwork", "modern office interior"),
}


class CommonsScoutError(ValueError):
    pass


def canonical_commons_candidate(candidate: dict) -> str:
    """Fail closed on forged CC labels, different image origins and URL aliases."""
    page = urlsplit(str(candidate.get("source_page") or ""))
    remote = urlsplit(str(candidate.get("download_url") or ""))
    source_id = str(candidate.get("id") or "")
    if (not re.fullmatch("[0-9a-f]{40}", source_id)
            or candidate.get("provider") != "Wikimedia Commons"
            or str(candidate.get("license_name") or "").upper() not in {"CC0", "CC0 1.0"}
            or str(candidate.get("license_url") or "").rstrip("/") != CC0.rstrip("/")):
        raise CommonsScoutError("COMMONS_NOT_EXACT_CC0_OR_SHA1")
    if (page.scheme != "https" or page.hostname != "commons.wikimedia.org"
            or page.username is not None or page.password is not None
            or page.port is not None or page.query or page.fragment
            or not re.fullmatch(r"/wiki/File:[A-Za-z0-9_().,%+\-]{6,230}\.[jJ][pP][eE]?[gG]", page.path)):
        raise CommonsScoutError("COMMONS_FILE_PAGE_NONCANONICAL")
    if (remote.scheme != "https" or remote.hostname != "upload.wikimedia.org"
            or remote.username is not None or remote.password is not None
            or remote.port is not None or remote.query or remote.fragment
            or not remote.path.startswith("/wikipedia/commons/")
            or not re.search(r"\.(?:jpg|jpeg)$", remote.path, flags=re.I)):
        raise CommonsScoutError("COMMONS_FILE_DOWNLOAD_UNSAFE")
    return "commons-" + source_id


def download_evidence(candidate: dict, opener=urlopen) -> tuple[bytes, Image.Image]:
    canonical_commons_candidate(candidate)
    req = Request(candidate["download_url"], headers={
        "User-Agent": USER_AGENT, "Accept": "image/jpeg",
    })
    try:
        with opener(req, timeout=24) as response:
            url = response.geturl() if hasattr(response, "geturl") else candidate["download_url"]
            if url != candidate["download_url"]:
                raise CommonsScoutError("COMMONS_IMAGE_REDIRECT_NOT_ALLOWED")
            raw = response.read(MAX_BYTES + 1)
    except (HTTPError, URLError, OSError, TimeoutError) as exc:
        raise CommonsScoutError("COMMONS_IMAGE_NETWORK_FAILURE") from exc
    if not 0 < len(raw) <= MAX_BYTES or raw[:2] != b"\xff\xd8":
        raise CommonsScoutError("COMMONS_NON_JPEG_OR_EXCESSIVE_BYTES")
    try:
        with Image.open(io.BytesIO(raw)) as src:
            if (src.format != "JPEG" or src.width*src.height > 24_000_000
                    or min(src.size) < 950):
                raise CommonsScoutError("COMMONS_INVALID_JPEG_GEOMETRY")
            image = ImageOps.exif_transpose(src).convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise CommonsScoutError("COMMONS_IMAGE_DECODE_FAILED") from exc
    return raw, image


def scout_commons(
    output: Path, topics=("dados-sem-verificar", "retorno-sem-contexto", "rota-ineficiente"),
    *, fetcher=fetch_json, downloader=download_evidence,
    inventory=None, lock=None, memory=None,
) -> dict:
    topics = tuple(topics)
    if not 1 <= len(topics) <= MAX_TOPICS or len(set(topics)) != len(topics):
        raise CommonsScoutError("COMMONS_TOPIC_COUNT_OR_DUPLICATE_INVALID")
    if any(topic not in TERMS for topic in topics):
        raise CommonsScoutError("COMMONS_TOPIC_NOT_SUPPORTED")
    inventory = inventory if inventory is not None else load_inventory()
    lock = lock if lock is not None else load_style_lock()
    memory = memory if memory is not None else load_visual_source_vetoes()
    if inventory.get("account") != ACCOUNT or lock.get("account") != ACCOUNT:
        raise CommonsScoutError("COMMONS_CROSS_PROJECT_BLOCKED")
    seen_pages = {row["source_page"] for row in inventory["entries"]}
    seen_ids = {row["source_id"] for row in inventory["entries"]}
    seen_hashes = [int(row["byte_audit"]["dhash64"], 16)
                   for row in inventory["entries"]
                   if row.get("byte_audit", {}).get("dhash64")]
    report = {
        "mode": "WIKIMEDIA_COMMONS_CC0_PRIVATE_DIAGNOSTIC_ONLY",
        "account": ACCOUNT, "requested_topics": list(topics),
        "provider": "Wikimedia Commons",
        "allowed_license_only": "CC0", "rights_independently_cleared": False,
        "no_personality_trademark_release_inferred": True,
        "promoted_to_catalog": 0, "can_publish": False,
        "can_stage": False, "can_sign_visual_release": False,
        "accepted_prospects": [], "topics": [],
    }
    output.mkdir(parents=True, exist_ok=True)
    thumbs = []
    for topic in topics:
        row = {"topic_id": topic, "search_terms": list(TERMS[topic]),
               "candidates_checked": 0, "results": [], "prospect_count": 0}
        for term in TERMS[topic][:MAX_TERMS_PER_TOPIC]:
            if row["prospect_count"] >= MAX_CANDIDATES_PER_TOPIC:
                break
            params = {
                "action": "query", "format": "json", "formatversion": "2",
                "generator": "search", "gsrsearch": term, "gsrnamespace": 6,
                "gsrlimit": 25, "prop": "imageinfo",
                "iiprop": "url|size|mime|sha1|extmetadata",
                "iiurlwidth": 2400,
                "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist|Copyrighted",
            }
            try:
                data = fetcher(COMMONS_API, params)
                pages = ((data.get("query") or {}).get("pages") or []) if isinstance(data, dict) else []
            except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
                row["results"].append({
                    "status": "API_UNAVAILABLE_NOT_APPROVED",
                    "error": type(exc).__name__, "term": term,
                })
                continue
            for page in pages[:25]:
                row["candidates_checked"] += 1
                if row["prospect_count"] >= MAX_CANDIDATES_PER_TOPIC:
                    break
                candidate = candidate_from_api(page, set())
                if not candidate:
                    continue
                summary = {"source_page": candidate["source_page"],
                           "title": candidate["title"], "status": "REJECTED_BEFORE_DOWNLOAD"}
                try:
                    canonical_id = canonical_commons_candidate(candidate)
                    if (candidate["source_page"] in seen_pages or canonical_id in seen_ids
                            or candidate["source_page"] in lock["_blocked_pages"]
                            or candidate["id"] in lock["_blocked_ids"]
                            or veto_source(candidate, memory)):
                        raise CommonsScoutError("COMMONS_USED_OR_QUARANTINED")
                    if not eligible_sources([candidate], {"history": []}, lock,
                                            brief={"topic_id": topic}):
                        raise CommonsScoutError("COMMONS_TOPIC_SCENE_VETO")
                    raw, image = downloader(candidate)
                    try:
                        dhash = _dhash(image)
                        if any((dhash ^ seen).bit_count() <= 5 for seen in seen_hashes):
                            raise CommonsScoutError("COMMONS_PERCEPTUAL_DUPLICATE")
                        img = ImageOps.fit(image, (360, 450), Image.Resampling.LANCZOS)
                        filename = canonical_id + "_preview.jpg"
                        img.save(output / filename, "JPEG", quality=90)
                        thumbs.append((canonical_id, img.copy()))
                        img.close()
                        summary.update({
                            "status": "JPEG_VERIFIED_HUMAN_SCENE_RIGHTS_REVIEW_REQUIRED",
                            "canonical_id": canonical_id,
                            "artist_claim": candidate.get("artist"),
                            "license_claim": "CC0",
                            "sha1_of_original_from_api": candidate["id"],
                            "sha256_of_downloaded_jpeg": hashlib.sha256(raw).hexdigest(),
                            "dhash64": f"{dhash:016x}", "width": image.width,
                            "height": image.height, "preview_file": filename,
                            "download_url": candidate["download_url"],
                            "human_visual_approved": False,
                            "rights_cleared": False, "can_publish": False,
                        })
                        row["prospect_count"] += 1
                        report["accepted_prospects"].append({"topic_id": topic, **summary})
                        seen_pages.add(candidate["source_page"])
                        seen_ids.add(canonical_id)
                        seen_hashes.append(dhash)
                    finally:
                        image.close()
                except (CommonsScoutError, OSError, ValueError) as exc:
                    summary["veto"] = str(exc)[:100]
                row["results"].append(summary)
        row["status"] = "PROSPECTS_FOR_REVIEW" if row["prospect_count"] else "NO_LICENSED_SCENE_FOUND_OR_NETWORK_UNAVAILABLE"
        report["topics"].append(row)
    report["new_source_count"] = len(report["accepted_prospects"])
    report["status"] = "REVIEW_ONLY_PROSPECTS" if report["new_source_count"] else "ZERO_PROSPECTS_FAIL_CLOSED"
    (output / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if thumbs:
        columns = min(3, len(thumbs))
        sheet = Image.new("RGB", (360 * columns, 490 * ((len(thumbs) + columns-1) // columns)), "#10262c")
        d = ImageDraw.Draw(sheet)
        for i, (label, img) in enumerate(thumbs):
            x, y = i % columns * 360, i // columns * 490
            sheet.paste(img, (x, y))
            d.text((x+8, y+458), label[:35], fill="#ffffff")
            img.close()
        sheet.save(output / "contact_sheet.jpg", "JPEG", quality=90)
        sheet.close()
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--topics", default="dados-sem-verificar,retorno-sem-contexto,rota-ineficiente")
    parser.add_argument("--output", type=Path, default=ROOT / "reports/commons_private_scout")
    args = parser.parse_args()
    topics = tuple(t.strip() for t in args.topics.split(",") if t.strip())
    if args.check:
        if not 1 <= len(topics) <= MAX_TOPICS or any(t not in TERMS for t in topics):
            return 2
        print("COMMONS_CC0_SCOUT_CHECK: " + json.dumps({
            "account": ACCOUNT, "topics": topics,
            "can_publish": False, "can_stage": False,
        }))
        return 0
    try:
        result = scout_commons(args.output, topics=topics)
    except (CommonsScoutError, OSError, ValueError) as exc:
        print("COMMONS_CC0_SCOUT_BLOCKED: " + str(exc)[:140])
        return 2
    print("COMMONS_CC0_SCOUT: " + json.dumps({
        "status": result["status"], "new_source_count": result["new_source_count"],
        "can_publish": False,
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
