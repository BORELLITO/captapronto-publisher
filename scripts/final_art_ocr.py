"""Read-only OCR inspection of ACTUAL rendered CAPTAPRONTO JPEG slides.

Uses Tesseract OCR on the full-resolution output AND a 360 px mobile preview.
Never changes release state, never signs HMAC, never claims visual/legal clearance.
Independent of renderer's self-reported 'geometry_passed' flags.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ENGINE = "captapronto-final-jpeg-ocr-v1"
EXPECTED_SIZE = (2160, 2700)
MOBILE_SIZE = (360, 450)
MAX_IMAGE_BYTES = 18_000_000
MAX_SLIDES = 7
MASTER_MIN = 0.70
MOBILE_MIN = 0.40
SCOPED_PREFIX = ("reports", "auto_live_smoke")


class FinalArtInspectionError(ValueError):
    pass


def normalize_words(value: str) -> set[str]:
    no_accent = unicodedata.normalize("NFKD", str(value or ""))
    ascii_text = "".join(c for c in no_accent if not unicodedata.combining(c))
    return {w for w in re.findall(r"[a-z0-9]+", ascii_text.casefold()) if len(w) >= 3}


def word_recall(expected: str, observed: str) -> dict:
    expected_words = normalize_words(expected)
    detected = normalize_words(observed)
    if not expected_words:
        raise FinalArtInspectionError("Expected text missing or too short.")
    found = expected_words & detected
    missing = sorted(expected_words - detected)
    return {
        "expected_word_count": len(expected_words),
        "matched_word_count": len(found),
        "recall": round(len(found) / len(expected_words), 3),
        "missing_words": missing[:20],
    }


def checked_slide_path(root: Path, value: str) -> Path:
    rel = Path(str(value or ""))
    if (rel.is_absolute() or ".." in rel.parts or not rel.parts[:2] == SCOPED_PREFIX
            or rel.suffix.lower() not in {".jpg", ".jpeg"}):
        raise FinalArtInspectionError("OCR input must be a scoped smoke JPEG.")
    resolved_root = root.resolve()
    file_path = (resolved_root / rel).resolve()
    if not file_path.is_relative_to(resolved_root):
        raise FinalArtInspectionError("Slide path escaped smoke root.")
    if not file_path.is_file() or not (0 < file_path.stat().st_size <= MAX_IMAGE_BYTES):
        raise FinalArtInspectionError("Slide missing or too large.")
    return file_path


def read_slide(path: Path) -> tuple[str, Image.Image]:
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    with Image.open(path) as handle:
        if handle.format != "JPEG" or handle.size != EXPECTED_SIZE:
            raise FinalArtInspectionError("JPEG master dimensions or encoding invalid.")
        return digest, handle.convert("RGB")


def tesseract_text(image_path: Path, *, mobile: bool) -> str:
    """Real OCR through independently packaged Tesseract, with hard timeout."""
    result = subprocess.run(
        ["tesseract", str(image_path), "stdout", "-l", "por+eng", "--psm", "11"],
        check=False, capture_output=True, text=True, timeout=25,
    )
    if result.returncode != 0:
        raise RuntimeError("Tesseract OCR failed on " + ("mobile" if mobile else "master"))
    return result.stdout


def inspect_smoke(smoke: list[dict], root: Path, *,
                  ocr=tesseract_text) -> dict:
    if not isinstance(smoke, list) or not 1 <= len(smoke) <= 2:
        raise FinalArtInspectionError("Only one/two independent smoke post formats accepted.")
    findings = []
    seen_digest = set()
    with tempfile.TemporaryDirectory(prefix="captapronto-final-ocr-") as temporary:
        temp = Path(temporary)
        for post in smoke:
            if post.get("status") != "SMOKE_ONLY_NO_APPROVAL_NO_PUBLICATION":
                raise FinalArtInspectionError("Only non-publishing smoke reports accepted.")
            post_id = str(post.get("post_id") or "")
            files = post.get("preview_paths") or []
            frames = post.get("expected_frames") or []
            count = 1 if post.get("format") == "IMAGE" else 6 if post.get("format") == "CAROUSEL" else 0
            if count == 0 or len(files) != count or len(frames) != count:
                raise FinalArtInspectionError("Render frame count / reference mismatch.")
            for number, (path_string, frame) in enumerate(zip(files, frames), 1):
                if not isinstance(frame, dict):
                    raise FinalArtInspectionError("Expected frame must be a dictionary.")
                if not all(str(frame.get(key) or "").strip() for key in ("eyebrow", "headline", "body", "role")):
                    raise FinalArtInspectionError("Expected frame text not complete.")
                path = checked_slide_path(root, path_string)
                sha, image = read_slide(path)
                try:
                    if sha in seen_digest:
                        raise FinalArtInspectionError("Repeated render JPEG in smoke.")
                    seen_digest.add(sha)
                    # Mobile screenshot is truly downsampled, not just a font-size estimate.
                    mobile = image.resize(MOBILE_SIZE, Image.Resampling.LANCZOS)
                    mobile_out = root / "reports/auto_live_smoke" / (
                        f"mobile_{post.get('format','').lower()}_{number:02d}.jpg"
                    )
                    mobile.save(mobile_out, "JPEG", quality=95)
                    # Re-enlarge ONLY to help the OCR process low-resolution text;
                    # this cannot recreate details lost in the mobile version.
                    mobile_ocr = mobile.resize((1080, 1350), Image.Resampling.LANCZOS)
                    mobile_input = temp / (f"{post.get('format','')}_{number}_mobile.png")
                    mobile_ocr.save(mobile_input, "PNG")
                finally:
                    image.close()
                    if "mobile" in locals():
                        mobile.close()
                    if "mobile_ocr" in locals():
                        mobile_ocr.close()

                master_observed = ocr(path, mobile=False)
                phone_observed = ocr(mobile_input, mobile=True)
                actual_master = {}
                actual_mobile = {}
                for field in ("headline", "body"):
                    actual_master[field] = word_recall(str(frame[field]), master_observed)
                    actual_mobile[field] = word_recall(str(frame[field]), phone_observed)
                broken = [
                    field for field in ("headline", "body")
                    if actual_master[field]["recall"] < MASTER_MIN
                    or actual_mobile[field]["recall"] < MOBILE_MIN
                ]
                brand_detected = "captapronto" in normalize_words(phone_observed)
                issues = ["TEXT_OCR_REVIEW_REQUIRED:" + field for field in broken]
                if not brand_detected:
                    issues.append("BRAND_WORDMARK_UNRECOGNIZED_AT_360PX")
                # Never use the string 'PASS' for artistic approval.
                findings.append({
                    "post_id": post_id,
                    "slide_index": number,
                    "slide_role": str(frame["role"]),
                    "path": str(path_string),
                    "sha256": sha,
                    "mobile_preview": str(mobile_out.relative_to(root)),
                    "mobile_preview_sha256": hashlib.sha256(mobile_out.read_bytes()).hexdigest(),
                    "ocr_master": actual_master,
                    "ocr_mobile_360px": actual_mobile,
                    "brand_wordmark_detected_mobile_ocr": brand_detected,
                    "findings": issues or ["NO_OCR_GAP_DETECTED_REVIEW_STILL_REQUIRED"],
                    "visual_art_approval": "UNKNOWN_NOT_APPROVED",
                })
    if not 1 <= len(findings) <= MAX_SLIDES:
        raise FinalArtInspectionError("OCR did not cover every rendered slide.")
    return {
        "schema_version": 1,
        "engine": ENGINE,
        "status": "DIAGNOSTIC_ONLY_NEVER_AUTO_APPROVED",
        "inspection_scope": "actual_final_JPEG_and_resampled_360px",
        "slides_inspected": len(findings),
        "ocr_flagged_slides": sum(
            any(f.startswith(("TEXT_OCR_REVIEW_REQUIRED:", "BRAND_WORDMARK_UNRECOGNIZED"))
                for f in row["findings"])
            for row in findings
        ),
        "findings": findings,
        "cannot_detect": [
            "subjective_visual_balance", "all_spelling_errors_not_in_source",
            "photograph_semantic_mismatch", "trademarks_and_faces",
            "model_property_rights", "independent_brand_verification",
        ],
        "can_sign_visual_release": False,
        "can_publish": False,
        "meta_post": False,
        "rights_and_personality_review": "UNKNOWN_NOT_REVIEWED",
        "full_rendered_art_review": "DIAGNOSTIC_OCR_ONLY",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--smoke", type=Path, default=ROOT / "reports/auto_live_smoke/report.json")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "reports/auto_live_smoke/final_art_ocr.json")
    args = parser.parse_args()
    try:
        smoke = json.loads(args.smoke.read_text(encoding="utf-8"))
        report = inspect_smoke(smoke, args.root)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("FINAL_ART_OCR_DIAGNOSTIC: " + json.dumps({
            "status": report["status"], "slides": report["slides_inspected"],
            "ocr_flags": report["ocr_flagged_slides"], "publish": False,
        }))
        return 0
    except Exception as exc:
        print("FINAL_ART_OCR_UNAVAILABLE: " + type(exc).__name__ + ": " + str(exc)[:200])
        return 2


if __name__ == "__main__":
    sys.exit(main())
