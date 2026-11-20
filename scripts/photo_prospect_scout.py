"""CAPTAPRONTO photo-prospect scouting: private evidence, NEVER publication.

Search WordPress CC0 through the existing Openverse source verifier. Check the
independent topic-scene veto, exact WordPress photo ID, raw JPEG bytes, image
geometry, and dHash. Save a small visual audit; do not alter the curated library.

A source-page CC0 declaration is not independent rights clearance.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageOps

# Direct script invocation in GitHub Actions must resolve the canonical root.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.creative_style_lock import _dhash, eligible_sources, load_style_lock
from scripts.curated_photo_library import load_inventory
from scripts.editorial_brief import ANGLES
from scripts.openverse_cc0 import search_wordpress_cc0

ACCOUNT = "@metodocaptapronto"
MAX_BYTES = 16_000_000
MAX_RESULTS_PER_TOPIC = 3
MAX_TOPICS = 4
SAFE_QUERY_BUDGET = 3
DEFAULT_TOPICS = ("primeira-observacao", "portao-fechado", "rota-ineficiente")
TERMS = {
    "primeira-observacao": ("residential facade", "house exterior", "residential street"),
    "portao-fechado": ("residential gate", "house entrance", "front door"),
    "rota-ineficiente": ("residential street", "residential neighborhood", "street intersection"),
    "parceria-corretor": ("office meeting", "business meeting", "real estate office"),
    "sinal-sem-prova": ("vacant property exterior", "empty house", "closed storefront"),
    "foto-sem-consentimento": ("camera near property", "real estate camera", "home entrance"),
    "dados-sem-verificar": ("office desk", "notebook", "work desk"),
    "placa-desatualizada": ("for sale sign", "property sale notice", "house exterior"),
}


class ProspectError(ValueError):
    pass


def canonical_photo_id(candidate: dict) -> str:
    page = str(candidate.get("source_page") or "")
    match = re.fullmatch(r"https://wordpress\.org/photos/photo/([0-9a-f]{10})/", page)
    if match is None:
        raise ProspectError("PROSPECT_SOURCE_PAGE_NONCANONICAL")
    slug = match.group(1)
    url = urlsplit(str(candidate.get("download_url") or ""))
    if (url.scheme != "https" or url.hostname != "pd.w.org"
            or url.username is not None or url.password is not None
            or url.port is not None or url.query or url.fragment
            or not re.fullmatch(
                r"/20[0-9]{2}/(?:0[1-9]|1[0-2])/"
                + re.escape(slug) + r"[a-zA-Z0-9.\-]*\.(?:jpg|jpeg)", url.path
            )):
        raise ProspectError("PROSPECT_JPEG_URL_ID_MISMATCH")
    if (candidate.get("provider") != "WordPress Photo Directory"
            or candidate.get("license_name") != "CC0"
            or str(candidate.get("license_url") or "").rstrip("/")
               != "https://creativecommons.org/publicdomain/zero/1.0"):
        raise ProspectError("PROSPECT_LICENSE_OR_PROVIDER_UNVERIFIED")
    return "wp-" + slug


def download_jpeg_evidence(candidate: dict, opener=urlopen) -> tuple[bytes, Image.Image]:
    canonical_photo_id(candidate)
    url = candidate["download_url"]
    req = Request(url, headers={
        "User-Agent": "CaptaProntoPublisher/1.0 (private-prospect-audit; no Meta)",
        "Accept": "image/jpeg",
    })
    try:
        with opener(req, timeout=24) as response:
            actual = response.geturl() if hasattr(response, "geturl") else url
            # Do not trust redirects; final URL must be the exact pinned candidate.
            if actual != url:
                raise ProspectError("PROSPECT_REDIRECT_CHANGED_SOURCE")
            raw = response.read(MAX_BYTES + 1)
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        raise ProspectError("PROSPECT_REMOTE_DOWNLOAD_FAILED") from exc
    if not 0 < len(raw) <= MAX_BYTES or raw[:2] != b"\xff\xd8":
        raise ProspectError("PROSPECT_JPEG_BYTES_INVALID")
    try:
        with Image.open(io.BytesIO(raw)) as original:
            if (original.format != "JPEG"
                    or original.width * original.height > 24_000_000
                    or min(original.size) < 950):
                raise ProspectError("PROSPECT_JPEG_GEOMETRY_INVALID")
            image = ImageOps.exif_transpose(original).convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ProspectError("PROSPECT_JPEG_DECODE_FAILED") from exc
    return raw, image


def scout(
    output: Path, topics: tuple[str, ...] = DEFAULT_TOPICS, *,
    discover=search_wordpress_cc0, download=download_jpeg_evidence,
    inventory=None, lock=None,
) -> dict:
    if not 1 <= len(topics) <= MAX_TOPICS or len(set(topics)) != len(topics):
        raise ProspectError("PROSPECT_TOPICS_INVALID")
    known = {x[0] for x in ANGLES}
    if any(t not in known or t not in TERMS for t in topics):
        raise ProspectError("PROSPECT_TOPIC_UNSUPPORTED")
    inventory = inventory if inventory is not None else load_inventory()
    lock = lock if lock is not None else load_style_lock()
    if inventory.get("account") != ACCOUNT or lock.get("account") != ACCOUNT:
        raise ProspectError("CROSS_PROJECT_PHOTO_SCOUT")
    # Don't spend calls on known/blocked/rejected sources in the canonical repo.
    seen_pages = {x["source_page"] for x in inventory["entries"]}
    seen_ids = {x["source_id"] for x in inventory["entries"]}
    seen_hashes = [
        int(x["byte_audit"]["dhash64"], 16)
        for x in inventory["entries"]
        if x.get("byte_audit", {}).get("dhash64")
    ]
    report = {
        "mode": "PRIVATE_PHOTO_PROSPECT_EVIDENCE_ONLY",
        "account": ACCOUNT, "requested_topics": list(topics),
        "max_topics": MAX_TOPICS, "max_results_per_topic": MAX_RESULTS_PER_TOPIC,
        "checked_against_existing_catalog": len(inventory["entries"]),
        "license_claim": "WORDPRESS_CC0_DECLARED_NOT_INDEPENDENT_RIGHTS_CLEARANCE",
        "promoted_to_library": 0, "approved_art": False,
        "can_publish": False, "can_stage": False, "can_sign": False,
        "coverage_guaranteed": False,
        "topics": [], "accepted_prospects": [],
    }
    output.mkdir(parents=True, exist_ok=True)
    thumbnails: list[tuple[str, Image.Image]] = []
    for topic in topics:
        queries = TERMS[topic][:SAFE_QUERY_BUDGET]
        diagnostic = {"topic_id": topic, "queries": list(queries), "results": [],
                      "status": "NO_NEW_VISUALLY_APPROVED_SOURCE"}
        try:
            candidates = discover(list(queries), seen_ids, MAX_RESULTS_PER_TOPIC,
                                  datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat())
        except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
            diagnostic["error"] = "SOURCE_DISCOVERY_ERROR:" + type(exc).__name__
            candidates = []
        accepted_count = 0
        for candidate in candidates[:15]:
            if accepted_count >= MAX_RESULTS_PER_TOPIC:
                break
            row = {"title": str(candidate.get("title") or "")[:110],
                   "source_page": str(candidate.get("source_page") or ""),
                   "result": "REJECTED_BEFORE_BYTES"}
            try:
                source_id = canonical_photo_id(candidate)
                if source_id in seen_ids or candidate["source_page"] in seen_pages:
                    raise ProspectError("SOURCE_ALREADY_IN_CATALOG_OR_SCOUT")
                if (candidate["source_page"] in lock["_blocked_pages"]
                        or candidate.get("id") in lock["_blocked_ids"]):
                    raise ProspectError("SOURCE_DIAGNOSTIC_QUARANTINED")
                if not eligible_sources([candidate], {"history": []}, lock,
                                        brief={"topic_id": topic}):
                    raise ProspectError("SCENE_METADATA_VETO")
                raw, image = download(candidate)
                try:
                    digest = _dhash(image)
                    if any((digest ^ old).bit_count() <= 5 for old in seen_hashes):
                        raise ProspectError("SOURCE_PERCEPTUAL_DUPLICATE")
                    # A preview is evidence only; pixel-level, context and
                    # personality reviews cannot be self-approved by code.
                    preview = ImageOps.fit(image, (360, 450), Image.Resampling.LANCZOS)
                    filename = source_id + "_prospect.jpg"
                    preview.save(output / filename, "JPEG", quality=90)
                    thumbnails.append((source_id, preview.copy()))
                    preview.close()
                    row.update({
                        "result": "BYTES_VERIFIED_AWAITING_HUMAN_SCENE_RIGHTS_REVIEW",
                        "source_id": source_id,
                        "download_url": candidate["download_url"],
                        "artist_claim": candidate.get("artist"),
                        "license_name": "CC0", "width": image.width,
                        "height": image.height, "raw_sha256": hashlib.sha256(raw).hexdigest(),
                        "dhash64": f"{digest:016x}", "preview_file": filename,
                        "rights_independently_cleared": False,
                        "visual_approved": False,
                    })
                    report["accepted_prospects"].append({"topic_id": topic, **row})
                    seen_ids.add(source_id)
                    seen_pages.add(candidate["source_page"])
                    seen_hashes.append(digest)
                    accepted_count += 1
                finally:
                    image.close()
            except (ProspectError, OSError, ValueError) as exc:
                row["veto"] = str(exc)[:96]
            diagnostic["results"].append(row)
        diagnostic["status"] = ("PROSPECT_EVIDENCE_FOUND_REVIEW_ONLY" if accepted_count
                                 else "NO_ACCEPTED_PROSPECTS_OR_SOURCE_UNAVAILABLE")
        diagnostic["prospect_count"] = accepted_count
        report["topics"].append(diagnostic)
    report["new_source_count"] = len(report["accepted_prospects"])
    report["status"] = ("CANDIDATES_FOUND_NOT_APPROVED" if report["new_source_count"]
                        else "NO_SUITABLE_PROSPECTS_OR_SOURCE_UNAVAILABLE")
    (output / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if thumbnails:
        sheet = Image.new("RGB", (360 * min(3, len(thumbnails)),
                                  490 * ((len(thumbnails) + 2) // 3)), "#111f23")
        draw = ImageDraw.Draw(sheet)
        for idx, (name, image) in enumerate(thumbnails):
            x, y = idx % 3 * 360, idx // 3 * 490
            sheet.paste(image, (x, y))
            draw.text((x+8, y+459), name, fill="#ffffff")
            image.close()
        sheet.save(output / "contact_sheet.jpg", "JPEG", quality=90)
        sheet.close()
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--topics", default=",".join(DEFAULT_TOPICS))
    parser.add_argument("--output", type=Path, default=ROOT / "reports/photo_prospect_scout")
    args = parser.parse_args()
    requested = tuple(x.strip() for x in args.topics.split(",") if x.strip())
    if args.check:
        if len(requested) > MAX_TOPICS or any(x not in TERMS for x in requested):
            return 2
        print("PROSPECT_SCOUT_CHECK: " + json.dumps({
            "account": ACCOUNT, "topics": requested,
            "can_publish": False, "can_stage": False, "can_sign": False,
        }))
        return 0
    try:
        report = scout(args.output, topics=requested)
        print("PROSPECT_SCOUT_REPORT: " + json.dumps({
            "status": report["status"], "count": report["new_source_count"],
            "can_publish": False,
        }))
        return 0
    except (ProspectError, OSError, ValueError) as exc:
        print("PROSPECT_SCOUT_BLOCKED: " + str(exc)[:160])
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
