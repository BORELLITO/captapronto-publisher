"""Blind, SHA-bound review packet for existing CAPTAPRONTO final JPEG evidence.

Uses the SAME canonical motor's evidence registry. Builds only review requests
and 360px previews; does not label cases, grant rights, sign release or publish.
Absent external ZIPs are explicitly INCOMPLETE, never invented as verified.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.final_art_evidence import (
    EvidenceError, load_registry, verify_human_approved, verify_archive,
)

ENGINE = "captapronto-blind-final-art-review-v1"
FORMAT_COUNTS = {"IMAGE": 1, "CAROUSEL": 6}
REVIEW_CHECKS = (
    "hierarchy_and_optical_balance",
    "mobile_360px_legibility",
    "no_clipped_text_or_collisions",
    "official_brand_and_logo",
    "photo_topic_coherence",
    "plausible_truthful_copy",
    "visual_originality_no_repetition",
    "premium_documentary_appearance",
)


def sample_id(source: str, post_id: str) -> str:
    if not source or not post_id:
        raise EvidenceError("Cannot identify a blind sample without canonical origins.")
    digest = hashlib.sha256(
        ("CAPTAPRONTO_BLIND_VISUAL_V1\x00" + source + "\x00" + post_id)
        .encode("utf-8")
    ).hexdigest()[:16].upper()
    return "CPV-" + digest


def digest_images(hashes: list[str]) -> str:
    if not hashes or len(hashes) != len(set(hashes)):
        raise EvidenceError("Blank or repeated media hash in blind case.")
    if not all(re.fullmatch(r"[0-9a-f]{64}", x) for x in hashes):
        raise EvidenceError("Blind sample requires exact SHA256 media integrity.")
    return hashlib.sha256("|".join(hashes).encode("ascii")).hexdigest()


def preview(content: bytes, destination: Path) -> str:
    with Image.open(io.BytesIO(content)) as img:
        if img.format != "JPEG" or img.size != (2160, 2700):
            raise EvidenceError("Blind preview must use a real 2160x2700 final JPEG.")
        rgb = ImageOps.fit(
            img.convert("RGB"), (360, 450), method=Image.Resampling.LANCZOS
        )
        destination.parent.mkdir(parents=True, exist_ok=True)
        rgb.save(destination, "JPEG", quality=93, optimize=True)
        rgb.close()
    return hashlib.sha256(destination.read_bytes()).hexdigest()


def collect_cases(root: Path, archives: dict[str, Path] | None = None) -> list[dict]:
    registry = load_registry(root)
    verify_human_approved(root, registry)
    archives = archives or {}
    cases: list[dict] = []
    approved = registry["human_approved_reference"]
    original = []
    for slide in approved["slides"]:
        path = root / slide["path"]
        binary = path.read_bytes()
        original.append((hashlib.sha256(binary).hexdigest(), binary))
    cases.append({
        "id": sample_id("approved:"+approved["batch_id"], approved["post_id"]),
        "format": "CAROUSEL", "media": original,
        "_source": "approved:"+approved["batch_id"], "_post_id": approved["post_id"],
    })
    for cohort in registry["smoke_cohorts"]:
        evidence_id = cohort["evidence_id"]
        z = None
        try:
            if evidence_id in archives:
                verify_archive(cohort, archives[evidence_id])
                z = zipfile.ZipFile(archives[evidence_id])
            for post in cohort["posts"]:
                kind = post["format"].lower()
                images = []
                for num, expected_sha in enumerate(post["slide_sha256"], 1):
                    raw = None
                    if z:
                        raw = z.read(f"auto_live_smoke/{kind}/slide_{num:02d}.jpg")
                        if hashlib.sha256(raw).hexdigest() != expected_sha:
                            raise EvidenceError("ZIP image did not match its SHA256.")
                    images.append((expected_sha, raw))
                cases.append({
                    "id": sample_id(evidence_id, post["post_id"]),
                    "format": post["format"], "media": images,
                    "_source": evidence_id, "_post_id": post["post_id"],
                })
        finally:
            if z:
                z.close()
    if (len(cases) != 5 or len({case["id"] for case in cases}) != 5
            or sum(len(case["media"]) for case in cases) != 20
            or sorted(case["format"] for case in cases) !=
                ["CAROUSEL", "CAROUSEL", "CAROUSEL", "IMAGE", "IMAGE"]):
        raise EvidenceError("Blind benchmark must contain five distinct publications and 20 JPEGs.")
    return sorted(cases, key=lambda case: case["id"])


def build_packet(root: Path = ROOT, *, output: Path | None = None,
                 archives: dict[str, Path] | None = None) -> dict:
    out = (output or root / "reports/blind_visual_review_v1").resolve()
    if not out.is_relative_to((root / "reports").resolve()):
        raise EvidenceError("Blind output must remain under the repository reports directory.")
    cases = collect_cases(root, archives)
    out.mkdir(parents=True, exist_ok=True)
    packet_cases = []
    completed_media = 0
    for case in cases:
        media = []
        for i, (original_sha, raw) in enumerate(case["media"], 1):
            path = f"{case['id']}/slide_{i:02d}_360.jpg" if raw else None
            preview_sha = preview(raw, out / path) if raw else None
            completed_media += int(raw is not None)
            media.append({
                "index": i, "original_jpeg_sha256": original_sha,
                "mobile_preview": path,
                "mobile_preview_sha256": preview_sha,
            })
        packet_cases.append({
            "case_id": case["id"],
            "format": case["format"],
            "slide_count": FORMAT_COUNTS[case["format"]],
            "media_digest_sha256": digest_images([x[0] for x in case["media"]]),
            "media": media,
            "review_state": "NOT_YET_REVIEWED",
            "rights_evidence": "NOT_SUPPLIED_DO_NOT_CLEAR_RIGHTS_FROM_PREVIEWS",
        })
    # All provenance/approval classes are deliberately absent from the review packet.
    # Trusted reviewers may be given the source/evidence mapping separately by owner.
    packet = {
        "schema_version": 1, "engine": ENGINE,
        "account": "@metodocaptapronto",
        "purpose": "BLIND_QUALITY_REVIEW_NOT_PUBLICATION_APPROVAL",
        "status": ("READY_FOR_INDEPENDENT_DIAGNOSTIC_REVIEW" if completed_media == 20
                   else "PREVIEW_DATA_INCOMPLETE_DO_NOT_SCORE"),
        "original_final_jpegs_referenced": 20,
        "mobile_previews_verified": completed_media,
        "cases": packet_cases,
        "review_checks": list(REVIEW_CHECKS),
        "instructions": [
            "View every original JPEG before a definitive art decision; 360px previews are navigation and mobile-legibility aids.",
            "Do not infer licensing, model releases, legal claims or facts from photos alone.",
            "A reviewer must not receive the canonical labels during the blind evaluation.",
            "Blind assessments do not grant production authorization or sign an HMAC release.",
        ],
        "can_publish": False, "can_sign_visual_release": False,
    }
    template = {
        "schema_version": 1, "purpose": "UNSIGNED_INDEPENDENT_VISUAL_REVIEW_INPUT",
        "account": "@metodocaptapronto",
        "reviewer_reference": None, "reviewed_at": None,
        "cases": [
            {"case_id": case["case_id"],
             "media_digest_sha256": case["media_digest_sha256"],
             "judgment": None,
             "checks": {check: None for check in REVIEW_CHECKS},
             "observations": None,
             "rights_source_evidence": None}
            for case in packet_cases
        ],
        "review_input_is_not_a_release": True,
        "release_signature_sha256": None,
    }
    (out / "blind_review_packet.json").write_text(
        json.dumps(packet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out / "unsigned_review_template.json").write_text(
        json.dumps(template, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return packet


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--historical-artifact", type=Path)
    parser.add_argument("--recent-artifact", type=Path)
    args = parser.parse_args()
    archives = {}
    if args.historical_artifact:
        archives["smoke-44423560182"] = args.historical_artifact
    if args.recent_artifact:
        archives["smoke-44506199051"] = args.recent_artifact
    try:
        report = build_packet(args.root, output=args.out, archives=archives)
        print("BLIND_VISUAL_REVIEW: " + json.dumps({
            "status": report["status"],
            "cases": len(report["cases"]),
            "previews": report["mobile_previews_verified"],
            "release": False,
        }))
        return 0
    except (EvidenceError, ValueError, OSError, zipfile.BadZipFile) as exc:
        print(f"BLIND_VISUAL_REVIEW_UNVERIFIED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
