"""CAPTAPRONTO: semantic audit of photo regions in ACTUAL final JPEGs.

Independent from the renderer's claimed geometry / source-file titles:
- deterministically locate each photo region in the final rendered master JPEG
- compare actual pixels to their source JPEG and the same scene at 360px width
- compare these pixels to positive and risky CLIP text descriptions
- record exact hashes and evidence, including missing/flat photo regions.

The CLIP model is probabilistic; this observer NEVER signs releases, certifies
rights, or changes publishing state. A clean-looking diagnostic is NOT approval.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path

from PIL import Image, ImageStat

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.final_art_ocr import checked_slide_path, read_slide  # noqa: E402
from scripts.visual_pixel_probe import (  # noqa: E402
    compare_embedding, cosine, embed_actual_photos, sha256_image,
)

W, H = 2160, 2700
MAX_PHOTOS = 4
MODEL = "Qdrant/clip-ViT-B-32-vision"
ENGINE = "captapronto-rendered-photo-semantic-v1"

PHOTO_ROLES = {"single": 0, "cover": 0, "context": 1, "tension": 2}
TYPOGRAPHY_ROLES = {"interpretation", "turn", "cta"}


class SemanticProbeError(ValueError):
    pass


def photo_bounds(role: str, post_id: str, layout_id: str) -> tuple[int, int, int, int] | None:
    """Mirror the approved renderer's photo boxes, excluding overlaid footer areas."""
    if role in ("single", "cover"):
        if not post_id or not layout_id:
            raise SemanticProbeError("Missing reproducible layout seed.")
        seed = post_id + ":" + layout_id
        flip = int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:4], 16) % 2 == 1
        return (0, 0, 870, 2350) if flip else (1310, 0, W, 2350)
    if role == "context":
        return (1150, 290, 2010, 1480)
    if role == "tension":
        return (0, 0, W, 1390)
    if role in TYPOGRAPHY_ROLES:
        return None
    raise SemanticProbeError(f"Unknown frame role: {role}")


def verify_report(smoke: list[dict], root: Path) -> list[dict]:
    """Ground the evidence in existing, real, correctly scoped JPEG bytes."""
    if not isinstance(smoke, list) or len(smoke) != 2:
        raise SemanticProbeError("Need IMAGE + CAROUSEL smoke tests, not approvals.")
    found_formats = set()
    samples = []
    observed_sha = set()
    for item in smoke:
        if item.get("status") != "SMOKE_ONLY_NO_APPROVAL_NO_PUBLICATION":
            raise SemanticProbeError("Final semantic QA cannot ingest publishing manifests.")
        media_type = item.get("format")
        if media_type in found_formats or media_type not in {"IMAGE", "CAROUSEL"}:
            raise SemanticProbeError("Require exactly one IMAGE and one CAROUSEL.")
        found_formats.add(media_type)
        count = 1 if media_type == "IMAGE" else 6
        slides = item.get("preview_paths") or []
        frames = item.get("expected_frames") or []
        checks = item.get("checks") or []
        sources = item.get("source_local_paths") or []
        families = item.get("scene_families") or []
        slide_hashes = item.get("preview_sha256") or []
        source_hashes = item.get("source_sha256") or []
        if (len(slides) != count or len(frames) != count or len(checks) != count
                or len(slide_hashes) != count or len(sources) != len(families)
                or len(sources) != len(source_hashes)):
            raise SemanticProbeError("Smoke evidence incomplete or count mismatch.")
        if len(sources) != (1 if media_type == "IMAGE" else 3):
            raise SemanticProbeError("Source count incompatible with actual render.")
        post_id, layout_id = str(item.get("post_id") or ""), str(item.get("layout_id") or "")
        for index, (slide_rel, frame, check, digest) in enumerate(
            zip(slides, frames, checks, slide_hashes), 1
        ):
            if not isinstance(frame, dict) or not isinstance(check, dict):
                raise SemanticProbeError("Render frames / checks must be structured.")
            role = frame.get("role")
            rect = photo_bounds(role, post_id, layout_id)
            path = checked_slide_path(root, slide_rel)
            with path.open("rb") as f:
                actual = hashlib.file_digest(f, "sha256").hexdigest()
            if actual != digest or actual in observed_sha:
                raise SemanticProbeError("Slide JPEG altered or duplicated after render.")
            observed_sha.add(actual)
            source_index = PHOTO_ROLES.get(role)
            if check.get("source_photo_index") != source_index:
                raise SemanticProbeError("Source/slide association diverges from the renderer.")
            if rect is None:
                continue
            source_path = checked_slide_path(root, sources[source_index])
            source_sha = sha256_image(source_path)
            if source_sha != source_hashes[source_index]:
                raise SemanticProbeError("Source JPEG altered after review snapshot.")
            samples.append({
                "post_id": post_id,
                "format": media_type,
                "slide_index": index,
                "role": role,
                "scene_family": families[source_index],
                "source_path": source_path,
                "source_sha256": source_sha,
                "slide_path": path,
                "slide_sha256": actual,
                "crop_bounds": rect,
            })
    if found_formats != {"IMAGE", "CAROUSEL"} or len(samples) != MAX_PHOTOS:
        raise SemanticProbeError("Real render must expose 1+3 distinct photo regions.")
    if len({s["source_sha256"] for s in samples}) != MAX_PHOTOS:
        raise SemanticProbeError("Photo sources repeated between posts or slides.")
    return samples


def crop_real_regions(samples: list[dict], root: Path) -> list[dict]:
    directory = root / "reports/auto_live_smoke/rendered_photo_crops"
    directory.mkdir(parents=True, exist_ok=True)
    output = []
    for sample in samples:
        path = sample["slide_path"]
        digest, photo = read_slide(path)
        if digest != sample["slide_sha256"]:
            photo.close()
            raise SemanticProbeError("Source slide changed during pixel inspection.")
        try:
            x1, y1, x2, y2 = sample["crop_bounds"]
            if not (0 <= x1 < x2 <= W and 0 <= y1 < y2 <= H):
                raise SemanticProbeError("Photograph crop outside physical render.")
            region = photo.crop((x1, y1, x2, y2))
            tiny = photo.resize((360, 450), Image.Resampling.LANCZOS)
            mobile = tiny.crop(tuple(round(v/6) for v in (x1, y1, x2, y2)))
            try:
                variation = max(ImageStat.Stat(region.convert("L")).stddev)
                tag = sample["format"].lower() + "_slide_" + f"{sample['slide_index']:02d}"
                master_path = directory / (tag + "_photo_master.jpg")
                mobile_path = directory / (tag + "_photo_mobile.jpg")
                region.save(master_path, "JPEG", quality=93, optimize=True)
                mobile.save(mobile_path, "JPEG", quality=95, optimize=True)
                with master_path.open("rb") as f:
                    master_sha = hashlib.file_digest(f, "sha256").hexdigest()
                with mobile_path.open("rb") as f:
                    mobile_sha = hashlib.file_digest(f, "sha256").hexdigest()
            finally:
                region.close()
                tiny.close()
                mobile.close()
        finally:
            photo.close()
        output.append({
            **sample,
            "master_crop_path": master_path,
            "mobile_crop_path": mobile_path,
            "master_crop_sha256": master_sha,
            "mobile_crop_sha256": mobile_sha,
            "luminance_stddev": round(float(variation), 3),
        })
    return output


def audit_final_semantics(smoke: list[dict], root: Path, *,
                          infer=embed_actual_photos, cache: Path) -> dict:
    samples = crop_real_regions(verify_report(smoke, root), root)
    ordered = [s["source_path"] for s in samples] + [
        s["master_crop_path"] for s in samples
    ] + [s["mobile_crop_path"] for s in samples]
    embeddings, text_embeddings = infer(ordered, model_cache=cache)
    if len(embeddings) != MAX_PHOTOS * 3:
        raise SemanticProbeError("Visual embedding engine returned incomplete images.")
    flags = []
    for index, sample in enumerate(samples):
        source, master, mobile = [
            list(embeddings[index + offset * MAX_PHOTOS]) for offset in range(3)
        ]
        risk = compare_embedding(master, text_embeddings, str(sample["scene_family"]))
        mobile_risk = compare_embedding(mobile, text_embeddings, str(sample["scene_family"]))
        reasons = []
        if sample["luminance_stddev"] < 7:
            reasons.append("LOW_DETAIL_RENDERED_PHOTO_REGION")
        if any(v.get("finding") == "FLAGGED_FOR_REVIEW" for v in (risk, mobile_risk)):
            reasons.append("POTENTIAL_SCENE_RISK")
        flags.append({
            "post_id": sample["post_id"],
            "format": sample["format"],
            "slide_index": sample["slide_index"],
            "role": sample["role"],
            "scene_family": sample["scene_family"],
            "final_slide_sha256": sample["slide_sha256"],
            "source_sha256": sample["source_sha256"],
            "crop_box_in_original_pixels": list(sample["crop_bounds"]),
            "rendered_crop_sha256": sample["master_crop_sha256"],
            "mobile_crop_sha256": sample["mobile_crop_sha256"],
            "master_crop": str(sample["master_crop_path"].relative_to(root)),
            "mobile_crop": str(sample["mobile_crop_path"].relative_to(root)),
            "luminance_stddev": sample["luminance_stddev"],
            "source_vs_rendered_similarity": round(cosine(source, master), 5),
            "rendered_vs_mobile_similarity": round(cosine(master, mobile), 5),
            "rendered_scene": risk,
            "mobile_scene": mobile_risk,
            "flags": reasons,
            "verdict": "FLAGGED_FOR_REVIEW" if reasons else "REVIEW_REQUIRED",
        })
    return {
        "schema_version": 1,
        "engine": ENGINE,
        "model": MODEL,
        "status": "DIAGNOSTIC_ONLY_NEVER_APPROVED",
        "evidence": "ACTUAL_FINAL_JPEG_PHOTO_CROPS_AND_MOBILE_PHOTO_CROPS",
        "rendered_slides": 7,
        "photographs_tested": len(flags),
        "flagged_count": sum(bool(f["flags"]) for f in flags),
        "findings": flags,
        "can_publish": False,
        "can_sign_visual_release": False,
        "rights_and_personality_review": "UNKNOWN_NOT_REVIEWED",
        "trademark_review": "UNKNOWN_NOT_REVIEWED",
        "whole_slide_aesthetics": "UNKNOWN_NOT_REVIEWED",
        "limits": (
            "CLIP is probabilistic and may miss context, marks or signs; crop comparisons "
            "are diagnostic only and can never authorize release."
        ),
    }


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--smoke", type=Path, default=ROOT / "reports/auto_live_smoke/report.json")
    p.add_argument("--output", type=Path, default=ROOT / "reports/auto_live_smoke/final_semantic_probe.json")
    p.add_argument("--cache", type=Path,
                   default=Path(os.getenv("FASTEMBED_CACHE_PATH", "/tmp/captapronto-fastembed")))
    args = p.parse_args()
    try:
        smoke = json.loads(args.smoke.read_text(encoding="utf-8"))
        report = audit_final_semantics(smoke, args.root, cache=args.cache)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("FINAL_SEMANTIC_PROBE: " + json.dumps({
            "status": report["status"], "cropped": report["photographs_tested"],
            "flagged": report["flagged_count"], "release": False,
        }))
        return 0
    except Exception as exc:
        print("FINAL_SEMANTIC_UNAVAILABLE: " + type(exc).__name__ + ": " + str(exc)[:200])
        return 2


if __name__ == "__main__":
    sys.exit(main())
