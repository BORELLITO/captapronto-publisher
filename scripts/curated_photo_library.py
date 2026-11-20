"""CAPTAPRONTO private photo shortlist: evidence first, publication NEVER.

Source-page CC0 claims are not independent release/chain-of-title proof.
The curated inventory cannot feed the renderer until source bytes are pinned.
Auditing does not pin, approve, stage, sign or publish any source.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[1]
# Direct Actions invocation uses python scripts/curated_photo_library.py. Keep
# the project root importable before importing canonical scripts.* helpers.
sys.path.insert(0, str(ROOT))
PATH = "content/curated_photo_shortlist_v1.json"
ACCOUNT = "@metodocaptapronto"
PREVIEW_ONLY = "PINNED_SOURCE_FOR_REVIEW_ONLY"
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
MAX_BYTES = 16_000_000
UA = "CaptaProntoPublisher/1.0 (private image-rights-audit; no publishing)"


class CuratedPhotoError(RuntimeError):
    pass


def load_inventory(root: Path = ROOT) -> dict:
    try:
        data = json.loads((root / PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CuratedPhotoError("CURATED_LIBRARY_NOT_READABLE") from exc
    if (data.get("schema_version") != 1
            or data.get("project_id") != "CAPTAPRONTO_ONE_ENGINE_EXCLUSIVO"
            or data.get("account") != ACCOUNT
            or data.get("mode") != "SOURCE_SHORTLIST_FOR_PRIVATE_PREVIEW_NO_RELEASE"
            or data.get("policy", {}).get("bytes_pinning_required_before_selection") is not True
            or data.get("policy", {}).get("semantic_scene_independent_review_required") is not True
            or data.get("policy", {}).get("no_publication_or_hmac") is not True):
        raise CuratedPhotoError("CURATED_LIBRARY_PROJECT_OR_RELEASE_GUARD_INVALID")
    entries = data.get("entries")
    if not isinstance(entries, list) or not 1 <= len(entries) <= 30:
        raise CuratedPhotoError("CURATED_LIBRARY_EMPTY_OR_OVERSIZED")
    from scripts.editorial_brief import ANGLES
    topics = {row[0] for row in ANGLES}
    ids, pages, urls, variations = set(), set(), set(), set()
    for e in entries:
        if not isinstance(e, dict):
            raise CuratedPhotoError("CURATED_SOURCE_ROW_INVALID")
        key = e.get("id")
        if not re.fullmatch(r"wp-[0-9a-f]{10}", str(key)):
            raise CuratedPhotoError("CURATED_SOURCE_ID_INVALID")
        slug = str(key)[3:]
        page = "https://wordpress.org/photos/photo/" + slug + "/"
        url = urlsplit(str(e.get("download_url") or ""))
        # A canonical source identity cannot be changed by renaming a JPEG.
        # Reject URL userinfo/ports/query/fragment to prevent hidden aliases
        # that could undermine source reuse and rights audit.
        if (e.get("source_page") != page
                or e.get("source_id") != "curated-" + key
                or url.scheme != "https" or url.hostname != "pd.w.org"
                or url.username is not None or url.password is not None
                or url.port is not None or url.query or url.fragment
                or not re.fullmatch(
                    r"/20[0-9]{2}/(?:0[1-9]|1[0-2])/" + re.escape(slug)
                    + r"[a-zA-Z0-9.\-]*\.(?:jpg|jpeg)", url.path
                )
                or e.get("provider") != "WordPress Photo Directory"
                or e.get("license_name") != "CC0" or e.get("license_url") != CC0):
            raise CuratedPhotoError("CURATED_SOURCE_ID_URL_OR_LICENSE_INVALID")
        if not all(isinstance(e.get(k), str) and e.get(k).strip()
                   for k in ("title", "artist", "category", "scene_variation", "source_id")):
            raise CuratedPhotoError("CURATED_SOURCE_ATTRIBUTION_MISSING")
        if (not isinstance(e.get("topics"), list) or not e["topics"]
                or any(not isinstance(t, str) for t in e["topics"])
                or len(set(e["topics"])) != len(e["topics"])
                or any(t not in topics for t in e["topics"])):
            raise CuratedPhotoError("CURATED_SOURCE_TOPIC_INVALID")
        dim = e.get("dimension")
        if (not isinstance(dim, list) or len(dim) != 2
                or not all(isinstance(n, int) and n >= 950 for n in dim)):
            raise CuratedPhotoError("CURATED_SOURCE_DIMENSIONS_INVALID")
        pin = e.get("expected_download_sha256")
        status = e.get("status")
        if status == "SOURCE_SHORTLIST_NOT_APPROVED":
            if pin is not None or e.get("verification") != "BYTES_PENDING_ACTIONS_SCOUT":
                raise CuratedPhotoError("UNVERIFIED_SOURCE_CANNOT_BE_PREPINNED")
        elif status == PREVIEW_ONLY:
            if not re.fullmatch(r"[0-9a-f]{64}", str(pin)):
                raise CuratedPhotoError("PINNED_SOURCE_REQUIRES_SHA256")
            if e.get("verification") != "BYTES_VERIFIED_AND_VISUALLY_SHORTLISTED":
                raise CuratedPhotoError("PINNED_SOURCE_REVIEW_PROVENANCE_INVALID")
        else:
            raise CuratedPhotoError("SOURCE_CANNOT_DECLARE_APPROVAL_OR_PUBLICATION")
        if (key in ids or page in pages or e["download_url"] in urls
                or e["scene_variation"] in variations):
            raise CuratedPhotoError("CURATED_LIBRARY_DUPLICATE_SOURCE_OR_SCENE")
        ids.add(key)
        pages.add(page)
        urls.add(e["download_url"])
        variations.add(e["scene_variation"])
    return data


def _download(source: dict, opener=urlopen) -> tuple[bytes, Image.Image]:
    req = Request(source["download_url"], headers={
        "User-Agent": UA, "Accept": "image/jpeg"})
    try:
        with opener(req, timeout=28) as response:
            last = urlsplit(response.geturl() if hasattr(response, "geturl")
                            else source["download_url"])
            if last.scheme != "https" or last.hostname != "pd.w.org":
                raise CuratedPhotoError("CURATED_REDIRECT_NOT_ALLOWED")
            body = response.read(MAX_BYTES + 1)
    except (OSError, TimeoutError) as exc:
        raise CuratedPhotoError("CURATED_DOWNLOAD_FAILED") from exc
    if not 0 < len(body) <= MAX_BYTES or body[:2] != b"\xff\xd8":
        raise CuratedPhotoError("CURATED_JPEG_BYTES_INVALID")
    try:
        with Image.open(io.BytesIO(body)) as img:
            if (img.format != "JPEG" or img.width*img.height > 24_000_000
                    or img.width < 950 or img.height < 950
                    or [img.width, img.height] != source["dimension"]):
                raise CuratedPhotoError("CURATED_JPEG_GEOMETRY_OR_ENCODING_CHANGED")
            normalized = ImageOps.exif_transpose(img).convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise CuratedPhotoError("CURATED_JPEG_READ_FAILED") from exc
    return body, normalized


def select_pinned(data: dict, brief: dict, state: dict, lock: dict,
                  day: str) -> list[dict]:
    """Pinned catalog first, and never treat rights or aesthetics as approved."""
    if brief.get("account") != ACCOUNT:
        raise CuratedPhotoError("CROSS_ACCOUNT_CATALOG_USAGE")
    from scripts.creative_style_lock import eligible_sources
    topic = brief.get("topic_id")
    selected = []
    for source in data["entries"]:
        if source["status"] != PREVIEW_ONLY or topic not in source["topics"]:
            continue
        # Existing scene/memory/quarantine filters apply to curated items too.
        selected.append({
            "id": source["source_id"], "title": source["title"],
            "provider": source["provider"], "artist": source["artist"],
            "source_page": source["source_page"],
            "download_url": source["download_url"], "width": source["dimension"][0],
            "height": source["dimension"][1], "license_name": source["license_name"],
            "license_url": source["license_url"],
            "expected_download_sha256": source["expected_download_sha256"],
            "curation_status": "PINNED_PIXELS_REVIEW_ONLY",
            "curation_id": source["id"],
        })
    kept = eligible_sources(selected, state, lock, brief=brief)
    return sorted(kept, key=lambda e: hashlib.sha256(
        (day + ":" + e["id"]).encode("utf-8")).hexdigest())



def inventory_topic_coverage(data: dict, lock: dict) -> dict:
    """Diagnostic-only counts of SHA-pinned, metadata-matching scenes.

    No previous-draft memory is available here, so counts are *upper bounds*.
    A photograph matching a keyword does not constitute rights, visual or
    editorial approval, nor guarantee a specific future post can be rendered.
    """
    from scripts.editorial_brief import ANGLES

    counts: dict[str, int] = {}
    for topic, *_ in ANGLES:
        matched = select_pinned(
            data, {"account": ACCOUNT, "topic_id": topic},
            {"history": []}, lock, "2026-11-20",
        )
        counts[topic] = len(matched)
    pinned = sum(row["status"] == PREVIEW_ONLY for row in data["entries"])
    return {
        "mode": "PREVIEW_SCENE_CAPACITY_DIAGNOSTIC_ONLY",
        "account": ACCOUNT,
        "pinned_review_sources": pinned,
        "editorial_topics": len(counts),
        "topic_scene_upper_bounds": counts,
        "topics_with_at_least_one_preview_scene": sum(n >= 1 for n in counts.values()),
        "topics_with_six_distinct_preview_scenes": sum(n >= 6 for n in counts.values()),
        "topics_missing_scene": [topic for topic, n in counts.items() if n == 0],
        "publication_ready_topics": 0,
        "rights_independently_cleared": False,
        "human_approved_artwork": False,
        "can_publish": False,
    }


def download_pinned(source: dict, opener=urlopen) -> Image.Image:
    if not re.fullmatch(r"[0-9a-f]{64}", str(source.get("expected_download_sha256"))):
        raise CuratedPhotoError("CURATED_PIN_MISSING")
    body, image = _download({
        "download_url": source["download_url"],
        "dimension": [source["width"], source["height"]],
    }, opener=opener)
    if hashlib.sha256(body).hexdigest() != source["expected_download_sha256"]:
        image.close()
        raise CuratedPhotoError("CURATED_CONTENT_SHA_CHANGED_FAIL_CLOSED")
    return image


def audit_inventory(data: dict, output: Path, *, opener=urlopen) -> dict:
    """Inspect actual downloads; output artifacts are NOT a signing/approval path."""
    output.mkdir(parents=True, exist_ok=True)
    results = []
    thumb_cards = []
    dhashes = []
    for row in data["entries"]:
        record = {
            "id": row["id"], "topic_ids": row["topics"], "source_page": row["source_page"],
            "license_claim": "CC0_FROM_WORDPRESS_PAGE_NOT_INDEPENDENTLY_VERIFIED",
            "reviewed_rights": False, "reviewed_final_art": False,
            "can_publish": False, "can_sign": False,
        }
        try:
            body, img = _download(row, opener=opener)
            record["sha256_download"] = hashlib.sha256(body).hexdigest()
            record["size"] = list(img.size)
            if row.get("expected_download_sha256") is not None:
                if record["sha256_download"] != row["expected_download_sha256"]:
                    raise CuratedPhotoError("CURATED_CONTENT_SHA_CHANGED_FAIL_CLOSED")
            from scripts.creative_style_lock import _dhash
            d = _dhash(img)
            if any((d ^ prior).bit_count() <= 5 for prior in dhashes):
                raise CuratedPhotoError("CURATED_NEAR_DUPLICATE_IMAGE")
            dhashes.append(d)
            record["dhash64"] = f"{d:016x}"
            preview = ImageOps.fit(img, (360, 450), Image.Resampling.LANCZOS)
            preview_file = row["id"] + "_preview.jpg"
            preview.save(output / preview_file, format="JPEG", quality=90)
            record["preview_file"] = preview_file
            record["result"] = "ACTUAL_BYTES_VERIFIED_REVIEW_ONLY"
            thumb_cards.append((row["id"], preview.copy()))
            preview.close()
            img.close()
        except (CuratedPhotoError, OSError, ValueError) as exc:
            record["result"] = "NOT_VERIFIED_UNUSABLE"
            record["error"] = str(exc)[:100]
        results.append(record)

    if thumb_cards:
        w = 360*len(thumb_cards)
        sheet = Image.new("RGB", (w, 500), "#161d1c")
        draw = ImageDraw.Draw(sheet)
        for n,(name,im) in enumerate(thumb_cards):
            sheet.paste(im,(n*360,0))
            draw.text((n*360+12,464),name,fill="#ffffff")
            im.close()
        sheet.save(output/"contact_sheet.jpg",quality=90)
        sheet.close()
    report = {
        "mode":"PRIVATE_LIBRARY_AUDIT_ONLY_NO_RELEASE",
        "account":ACCOUNT, "baseline_approved_unit_count":1,
        "source_count":len(results),
        "usable_count":sum(r["result"]=="ACTUAL_BYTES_VERIFIED_REVIEW_ONLY" for r in results),
        "can_publish":False, "can_sign":False,
        "external_rights_and_final_visual_review":"PENDING",
        "entries":results,
    }
    (output/"audit.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Offline validation; no network or writes.")
    parser.add_argument("--audit", action="store_true", help="Download JPEG and make review thumbnails; no release.")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "reports/daily_creative_preview/library_scout")
    args = parser.parse_args()
    try:
        manifest = load_inventory()
        if args.check:
            from scripts.creative_style_lock import load_style_lock
            capacity = inventory_topic_coverage(manifest, load_style_lock())
            print("CURATED_LIBRARY_CHECK: " + json.dumps({
                "entries": len(manifest["entries"]),
                "pinned": capacity["pinned_review_sources"],
                "topics_with_scene": capacity["topics_with_at_least_one_preview_scene"],
                "topics_with_six_distinct_scenes": capacity["topics_with_six_distinct_preview_scenes"],
                "topics_missing_scene": capacity["topics_missing_scene"],
                "can_publish": False,
            }))
            return 0
        if not args.audit:
            parser.error("Use --check or --audit")
        r = audit_inventory(manifest,args.output)
        print("CURATED_LIBRARY_AUDIT: "+json.dumps({
            "sources":r["source_count"],"bytes_verified":r["usable_count"],"publish":False
        }))
        return 0
    except (CuratedPhotoError, OSError, ValueError) as exc:
        print("CURATED_LIBRARY_BLOCKED: "+str(exc)[:160],file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
