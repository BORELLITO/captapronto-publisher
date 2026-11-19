"""SHA-bound final-JPEG evaluation evidence; no art approval and no Meta action.

Metadata-only CI validates the *claims* about known samples. Optional artifact
ZIP inputs validate the real JPEG bytes and provider report. A green CI run
without archive ZIPs must NOT claim the external pixels were re-read.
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # Support direct scripts/final_art_evidence.py invocation.
REGISTRY = ROOT / "content/final_art_evidence_v1.json"
OUTPUT = ROOT / "reports/final_art_evidence_report.json"
ACCOUNT = "@metodocaptapronto"
PROJECT_ID = "CAPTAPRONTO_ONE_ENGINE_EXCLUSIVO"
SHA256 = re.compile(r"[0-9a-f]{64}\Z")

EXPECTED_COHORTS = {
    "smoke-44423560182": (
        44423560182, 14482349208, "INTERNAL_SMOKE_POST_REJECTED_NOT_USER_APPROVAL"
    ),
    "smoke-44506199051": (
        44506199051, 14519332518, "UNLABELED_FINAL_ART_DIAGNOSTIC_ONLY"
    ),
}


class EvidenceError(ValueError):
    pass


def is_sha(value: object) -> bool:
    return isinstance(value, str) and SHA256.fullmatch(value) is not None


def load_registry(root: Path = ROOT) -> dict:
    path = root / "content/final_art_evidence_v1.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        raise EvidenceError("Final-art registry missing or invalid.") from exc
    if (not isinstance(data, dict) or data.get("schema_version") != 1
            or data.get("project_id") != PROJECT_ID or data.get("account") != ACCOUNT
            or data.get("purpose") != "FINAL_ART_EVIDENCE_DIAGNOSTIC_NO_RELEASE"):
        raise EvidenceError("Wrong project, account or purpose.")
    restrictions = data.get("restrictions") or {}
    if (restrictions.get("can_publish") is not False
            or restrictions.get("can_sign_visual_release") is not False
            or restrictions.get("cross_cohort_metric_allowed") is not False
            or restrictions.get("calibrated_threshold_allowed") is not False
            or restrictions.get("human_labeled_negative_posts") != 0
            or restrictions.get("positive_image_posts") != 0):
        raise EvidenceError("Evidence registry cannot authorize publication or statistics.")
    approved = data.get("human_approved_reference") or {}
    if (approved.get("decision") != "HUMAN_APPROVED_HISTORICAL"
            or approved.get("format") != "CAROUSEL"
            or approved.get("batch_manifest") != "content/approved_batches/2026-11-18.json"
            or approved.get("post_id") != "captapronto-2026-11-18-001"):
        raise EvidenceError("Historic positive reference is not the approved batch.")
    cohorts = data.get("smoke_cohorts")
    if not isinstance(cohorts, list) or len(cohorts) != 2:
        raise EvidenceError("Final-art smoke registry requires exactly two cohorts.")
    observed_sha = set()
    for cohort in cohorts:
        ident = cohort.get("evidence_id")
        if ident not in EXPECTED_COHORTS:
            raise EvidenceError("Unknown smoke cohort.")
        run, artifact, decision = EXPECTED_COHORTS[ident]
        if (cohort.get("run_id") != run or cohort.get("artifact_id") != artifact
                or cohort.get("decision") != decision
                or cohort.get("artifact_name") != "captapronto-pr-design-review"
                or not is_sha(cohort.get("archive_sha256"))):
            raise EvidenceError("Altered cohort provenance or decision.")
        posts = cohort.get("posts")
        if not isinstance(posts, list) or len(posts) != 2:
            raise EvidenceError("Smoke cohort must describe two logical posts.")
        # Identical post IDs in two *different* smoke runs are expected and
        # must be identified by (cohort evidence ID, post ID), not post ID alone.
        if [p.get("format") for p in posts] != ["IMAGE", "CAROUSEL"]:
            raise EvidenceError("Smoke format/alternation corrupted.")
        post_ids = set()
        for post in posts:
            pid = post.get("post_id")
            digest_list = post.get("slide_sha256")
            expected = 1 if post.get("format") == "IMAGE" else 6
            if (not isinstance(pid, str) or not re.fullmatch(
                    r"captapronto-\d{4}-\d{2}-\d{2}-001", pid
                ) or pid in post_ids or not post.get("topic_id")
                    or not isinstance(digest_list, list)
                    or len(digest_list) != expected
                    or not all(is_sha(x) for x in digest_list)):
                raise EvidenceError("Invalid smoke final-art slide hashes or post identity.")
            for digest in digest_list:
                if digest in observed_sha:
                    raise EvidenceError("Duplicate final-JPEG hash in independent cohorts.")
                observed_sha.add(digest)
            post_ids.add(pid)
    if set(c.get("evidence_id") for c in cohorts) != set(EXPECTED_COHORTS):
        raise EvidenceError("Repeated or missing evidence cohort.")
    if len(observed_sha) != 14:
        raise EvidenceError("Expected 14 distinct smoke final JPEGs.")
    return data


def verify_human_approved(root: Path, registry: dict) -> dict:
    """Verify real approved JPEG bytes using the existing calibration baseline."""
    from scripts.visual_qa_calibration import (
        validate_approved_reference, CalibrationError,
    )
    reference = registry["human_approved_reference"]
    try:
        approved = json.loads((root / reference["batch_manifest"]).read_text(encoding="utf-8"))
        ledger = json.loads((root / "state/published.json").read_text(encoding="utf-8"))
        old_cal = json.loads((root / "content/visual_qa_calibration_v1.json").read_text(encoding="utf-8"))
        validated = validate_approved_reference(root, approved, ledger, old_cal)
    except (CalibrationError, OSError, ValueError, KeyError) as exc:
        raise EvidenceError("Historical approved pixels could not be verified.") from exc
    if (reference.get("batch_id") != approved.get("batch_id")
            or reference.get("slides") != [
                {key: entry[key] for key in ("index", "path", "git_blob_sha")}
                for entry in approved.get("slide_files", [])
            ]):
        raise EvidenceError("Human-approved reference does not match the exact original blobs.")
    return validated


def verify_archive(cohort: dict, archive: Path) -> dict:
    """Read exact final JPEGs and original smoke report, never a model self-rating."""
    # Late import: motor_guard loads the JSON-only registry BEFORE pip install
    # in the production workflow. Importing PIL at module scope used to crash
    # every fresh GitHub Actions main/push job (ModuleNotFoundError: PIL).
    from PIL import Image
    if not archive.is_file():
        raise EvidenceError("Smoke artifact archive missing.")
    # SHA binds the actual downloaded ZIP bytes to this specific observation.
    raw = archive.read_bytes()
    if not is_sha(cohort.get("archive_sha256")) or hashlib.sha256(raw).hexdigest() != cohort["archive_sha256"]:
        raise EvidenceError("Smoke artifact archive SHA256 mismatch.")
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names = z.namelist()
            if len(names) != len(set(names)) or any(
                    name.startswith("/") or ".." in Path(name).parts for name in names):
                raise EvidenceError("Unsafe or ambiguous ZIP members.")
            report = json.loads(z.read("auto_live_smoke/report.json"))
            if not isinstance(report, list) or len(report) != 2:
                raise EvidenceError("Smoke artifact original report is missing.")
            verified = []
            seen = set()
            for row, expected in zip(report, cohort["posts"]):
                if (row.get("status") != "SMOKE_ONLY_NO_APPROVAL_NO_PUBLICATION"
                        or row.get("post_id") != expected["post_id"]
                        or row.get("format") != expected["format"]
                        or row.get("topic_id") != expected["topic_id"]):
                    raise EvidenceError("Smoke report does not match the archive cohort.")
                kind = "image" if row["format"] == "IMAGE" else "carousel"
                exact_paths = [
                    f"reports/auto_live_smoke/{kind}/slide_{number:02d}.jpg"
                    for number in range(1, 1+len(expected["slide_sha256"]))
                ]
                if row.get("preview_paths") != exact_paths:
                    raise EvidenceError("Final JPEG paths differ from original smoke report.")
                for path, digest in zip(exact_paths, expected["slide_sha256"]):
                    content = z.read(path.removeprefix("reports/"))
                    actual = hashlib.sha256(content).hexdigest()
                    if actual != digest or digest in seen:
                        raise EvidenceError("JPEG pixels differ from SHA-bound smoke baseline.")
                    seen.add(digest)
                    with Image.open(io.BytesIO(content)) as im:
                        if im.format != "JPEG" or im.size != (2160, 2700):
                            raise EvidenceError("Smoke final JPEG geometry/format changed.")
                        im.verify()
                    verified.append({"post_id": row["post_id"], "path": path, "sha256": actual})
            if len(verified) != 7:
                raise EvidenceError("Incomplete smoke final-art cohort.")
            if cohort["evidence_id"] == "smoke-44506199051":
                probe = json.loads(z.read("auto_live_smoke/visual_pixel_probe.json"))
                if (probe.get("status") != "DIAGNOSTIC_ONLY_NEVER_AUTO_APPROVED"
                        or probe.get("flagged_count") != cohort.get("source_photo_flags")):
                    raise EvidenceError("Recent pixel risk flags differ from original evidence.")
            return {"verification": "ACTUAL_FINAL_JPEG_BYTES_VERIFIED", "files": len(verified)}
    except (zipfile.BadZipFile, KeyError, OSError, ValueError, TypeError) as exc:
        if isinstance(exc, EvidenceError):
            raise
        raise EvidenceError("Cannot inspect artifact ZIP members or JPEG bytes.") from exc


def audit(root: Path = ROOT, archives: dict[str, Path] | None = None) -> dict:
    registry = load_registry(root)
    positive = verify_human_approved(root, registry)
    statuses = {}
    for cohort in registry["smoke_cohorts"]:
        eid = cohort["evidence_id"]
        if archives and eid in archives:
            statuses[eid] = verify_archive(cohort, archives[eid])
        else:
            statuses[eid] = {"verification": "ARCHIVE_NOT_SUPPLIED", "files": 0}
    verified = sum(x["files"] for x in statuses.values())
    return {
        "schema_version": 1,
        "status": "FINAL_ART_EVIDENCE_WITH_LIMITED_INDEPENDENT_LABELS",
        "human_approved_independent_posts": positive["approved_independent_publications"],
        "approved_slides_from_same_post": positive["approved_slides_in_same_publication"],
        "internal_rejected_smoke_posts": 2,
        "unlabeled_smoke_posts": 2,
        "smoke_final_jpeg_references": 14,
        "smoke_jpeg_actual_bytes_verified_this_run": verified,
        "smoke_archives": statuses,
        "human_labeled_independent_negative_posts": 0,
        "positive_image_posts": 0,
        "false_positive_rate": None,
        "false_negative_rate": None,
        "independent_aesthetic_accuracy": None,
        "rights_and_personality_review": "UNKNOWN_NOT_VERIFIED",
        "label_restriction": (
            "Only the older smoke *posts* were internally rejected, not individually "
            "human-labeled JPEGs. CLIP flags in recent smoke are not rejection decisions. "
            "Same post ID across runs is disambiguated by cohort evidence_id."
        ),
        "can_publish": False,
        "can_sign_visual_release": False,
        "release_state": "PUBLISH_HOLD",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--historical-artifact", type=Path)
    parser.add_argument("--recent-artifact", type=Path)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    paths = {}
    if args.historical_artifact:
        paths["smoke-44423560182"] = args.historical_artifact
    if args.recent_artifact:
        paths["smoke-44506199051"] = args.recent_artifact
    try:
        result = audit(ROOT, paths)
        destination = args.output.resolve()
        if not destination.is_relative_to((ROOT / "reports").resolve()):
            raise EvidenceError("Evidence reports may only be written to reports/.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("FINAL_ART_EVIDENCE: " + json.dumps({
            "status": result["status"],
            "verified_actual_smoke_jpegs": result["smoke_jpeg_actual_bytes_verified_this_run"],
            "approved_independent_posts": result["human_approved_independent_posts"],
            "publish": False,
        }))
        return 0
    except (EvidenceError, OSError, ValueError) as exc:
        print("FINAL_ART_EVIDENCE_UNVERIFIED: " + str(exc)[:250], file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
