"""Visual QA calibration evidence: intentionally refuses release approval.

Uses SIX real approved JPEG slide bytes from ONE historic human-approved and
remotely verified carousel, plus FOUR real prior rejected source-photo CLIP
score observations from an archived GitHub Actions artifact.

These cohorts are NOT comparable positive/negative samples of the same task.
Known-negative recall is an alert regression only, not statistical model
accuracy, and cannot authorize auto-publication.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
REGISTRY = ROOT / "content/visual_qa_calibration_v1.json"
OUTPUT = ROOT / "reports/visual_qa_calibration_report.json"
ENGINE = "captapronto-ground-truth-diagnostic-v1"
EXPECTED_ACCOUNT = "@metodocaptapronto"


class CalibrationError(ValueError):
    pass


def git_blob_sha(content: bytes) -> str:
    prefix = f"blob {len(content)}\0".encode("ascii")
    return hashlib.sha1(prefix + content).hexdigest()


def require_inside(root: Path, path: str, prefix: str) -> Path:
    relative = Path(path)
    if relative.is_absolute() or ".." in relative.parts or not relative.as_posix().startswith(prefix):
        raise CalibrationError("Reference file escaped its approved content prefix.")
    resolved = (root / relative).resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise CalibrationError("Reference file escaped the canonical repository.")
    return resolved


def validate_approved_reference(root: Path, approved: dict,
                                ledger: dict, case: dict) -> dict:
    """Verifies the real JPEGs and formal human approval without inferring new approval."""
    expected = case.get("positive_reference") or {}
    if (approved.get("status") != "HUMAN_APPROVED"
            or approved.get("account") != EXPECTED_ACCOUNT
            or approved.get("post_id") != expected.get("post_id")
            or approved.get("batch_id") != expected.get("batch_id")
            or approved.get("published") is not True
            or approved.get("media_type") != "CAROUSEL"):
        raise CalibrationError("Historic human-approved batch does not match the reference.")
    remote = (ledger.get("published") or {}).get(approved["post_id"]) or {}
    if (remote.get("verified") is not True
            or not str(remote.get("remote_id") or "").isdigit()
            or remote.get("asset_id") != approved["batch_id"]
            or remote.get("remote_id") != approved.get("published_remote_id")):
        raise CalibrationError("Historic publication cannot be independently reconciled.")
    slides = approved.get("slide_files") or []
    if len(slides) != 6 or expected.get("expected_slide_count") != 6:
        raise CalibrationError("One approved carousel must contain exactly six slides.")
    if approved.get("staged_dimensions") != [2160, 2700]:
        raise CalibrationError("Approved JPEG target resolution does not match baseline.")
    actual_hashes = set()
    for i, slide in enumerate(slides, 1):
        if slide.get("index") != i:
            raise CalibrationError("Slide order changed.")
        path = require_inside(
            root, slide.get("path", ""),
            "content/approved_media/2026-11-18/slide_"
        )
        if not path.is_file() or path.suffix.lower() not in {".jpg", ".jpeg"}:
            raise CalibrationError("Approved JPEG does not exist.")
        data = path.read_bytes()
        blob_sha = git_blob_sha(data)
        if blob_sha != slide.get("git_blob_sha") or blob_sha in actual_hashes:
            raise CalibrationError("Approved JPEG differs from exact Git blob baseline.")
        actual_hashes.add(blob_sha)
        try:
            with Image.open(path) as im:
                size, fmt = im.size, im.format
                im.verify()
        except (OSError, ValueError) as e:
            raise CalibrationError("Approved baseline JPEG is not readable.") from e
        if fmt != "JPEG" or size != (2160, 2700):
            raise CalibrationError("Approved JPEG dimensions or encoding changed.")
    return {
        "approved_independent_publications": 1,
        "approved_slides_in_same_publication": len(actual_hashes),
        "approved_format": "CAROUSEL",
        "positive_scope": "historical_full_slide_human_approval_only",
        "git_blob_integrity": "VERIFIED_FOR_ALL_SIX",
    }


def evaluate_recorded_negative_cases(registry: dict, margins: list[float]) -> dict:
    """Evaluate actual previously logged CLIP scores; no fabricated fresh inference."""
    origin = registry.get("negative_observation_source") or {}
    if origin.get("github_run_id") != 44423560182 or not origin.get("github_artifact_id"):
        raise CalibrationError("Missing source provenance for rejected case scores.")
    observations = registry.get("negative_observations") or []
    if len(observations) != 4:
        raise CalibrationError("Incomplete set of four historical rejected cases.")
    ids, hashes = set(), set()
    deltas = []
    for case in observations:
        ident, digest = case.get("id"), case.get("source_sha256")
        if (not isinstance(ident, str) or ident in ids
                or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest)
                or digest in hashes):
            raise CalibrationError("Duplicated or invalid rejected sample reference.")
        ids.add(ident)
        hashes.add(digest)
        if (case.get("expert_label") != "REJECTED_SCENE_CONTEXT"
                or case.get("observed_diagnostic") != "REVIEW_REQUIRED"):
            raise CalibrationError("Historical rejection is not grounded in the observed audit.")
        preferred = case.get("preferred_similarity")
        risk = case.get("highest_risk_similarity")
        if (not isinstance(preferred, (float, int)) or not isinstance(risk, (float, int))
                or isinstance(preferred, bool) or isinstance(risk, bool)
                or not math.isfinite(preferred) or not math.isfinite(risk)
                or not -1 <= preferred <= 1 or not -1 <= risk <= 1):
            raise CalibrationError("Invalid archived CLIP similarity score.")
        deltas.append(round(float(preferred) - float(risk), 5))
    reports = []
    for margin in margins:
        if isinstance(margin, bool) or not isinstance(margin, (int, float)):
            raise CalibrationError("Invalid margin.")
        if not math.isfinite(margin) or not 0 <= margin <= 0.1:
            raise CalibrationError("Candidate margin would be invalid or unreasonably wide.")
        flagged = sum(delta <= margin for delta in deltas)
        reports.append({
            "margin": margin,
            "rejected_cases_flagged": flagged,
            "rejected_cases_total": len(deltas),
            "observed_rejected_recall": round(flagged / len(deltas), 4),
            "false_positive_rate": None,
            "live_inference_reexecuted": False,
        })
    return {
        "observed_negative_labels": len(deltas),
        "negative_reference_type": "historically_rejected_source_photographs",
        "independent_negative_publications": 0,
        "source_action_run": origin["github_run_id"],
        "source_artifact_id": origin["github_artifact_id"],
        "pixels_in_current_repo": False,
        "score_deltas": deltas,
        "margin_trials": reports,
    }


def calibrate(root: Path = ROOT, *,
              registry_path: Path | None = None) -> dict:
    config = json.loads((root / "content/editorial_config.json").read_text(encoding="utf-8"))
    if (config.get("auto_publication", {}).get("enabled") is not False
            or config.get("auto_publication", {}).get("release_state") != "PUBLISH_HOLD"
            or config.get("visual_engine", {}).get("production_approval_gate") != "human_approved_only"):
        raise CalibrationError("Calibrator must never be run to justify unblocked publication.")
    registry_file = registry_path or root / "content/visual_qa_calibration_v1.json"
    cases = json.loads(registry_file.read_text(encoding="utf-8"))
    if (cases.get("project_id") != "CAPTAPRONTO_ONE_ENGINE_EXCLUSIVO"
            or cases.get("account") != EXPECTED_ACCOUNT
            or cases.get("schema_version") != 1
            or cases.get("purpose") != "QA_EVIDENCE_AND_DIAGNOSTIC_CALIBRATION_NEVER_PUBLICATION_APPROVAL"):
        raise CalibrationError("Wrong project or untrusted calibration registry.")
    approved = json.loads((root / cases["positive_reference"]["source"]).read_text(encoding="utf-8"))
    ledger = json.loads((root / "state/published.json").read_text(encoding="utf-8"))
    positives = validate_approved_reference(root, approved, ledger, cases)
    negatives = evaluate_recorded_negative_cases(cases, cases["candidate_margins"])
    # Compare the selected diagnostic threshold with the real installed probe.
    from scripts.visual_pixel_probe import RISK_MARGIN
    selected = cases.get("recommended_diagnostic_margin")
    if not isinstance(selected, float) or abs(selected - RISK_MARGIN) > 1e-7:
        raise CalibrationError("The documented candidate and installed CLIP diagnostic diverge.")
    return {
        "schema_version": 1,
        "engine": ENGINE,
        "status": "INSUFFICIENT_GROUND_TRUTH_FOR_INDEPENDENT_APPROVAL",
        "historical_positive_cohort": positives,
        "historical_rejected_cohort": negatives,
        "calibration_restrictions": {
            "same_class_positive_and_negative_examples": False,
            "independent_approved_image_posts_available": False,
            "real_negative_pixels_durably_stored": False,
            "measured_false_positive_rate": False,
            "validated_multimodal_final_art_reviewer": False,
            "rights_and_personality_clearance": False,
            "independent_sha_bound_signer": False,
        },
        "qualifying_note": (
            "Four known rejected source-image score comparisons cannot estimate "
            "the quality of new finished Instagram posts. Six approved slides "
            "come from only one published carousel. No release threshold is validated."
        ),
        "can_sign_visual_release": False,
        "can_publish": False,
        "release_state": "PUBLISH_HOLD",
    }


def main() -> int:
    try:
        report = calibrate()
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        samples = report["historical_rejected_cohort"]["margin_trials"]
        print("QA_CALIBRATION_EVIDENCE: " + json.dumps({
            "status": report["status"],
            "approved_independent_posts": report["historical_positive_cohort"]["approved_independent_publications"],
            "historical_negative_recall": {str(x["margin"]): f'{x["rejected_cases_flagged"]}/4' for x in samples},
            "publish": False,
        }))
        return 0
    except Exception as e:
        print(f"QA_CALIBRATION_UNVERIFIED: {type(e).__name__}: {str(e)[:200]}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
