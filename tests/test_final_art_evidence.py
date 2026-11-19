"""Final rendered JPEG evidence: labels, provenance and real-byte archive regressions."""
from __future__ import annotations

import copy
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image

from scripts.final_art_evidence import (
    ROOT, EvidenceError, load_registry, verify_human_approved, verify_archive, audit,
)


def build_fixture_zip() -> tuple[dict, bytes]:
    """Seven synthetic JPEG pixels, original smoke schema; never a quality example."""
    posts = [
        {"post_id": "captapronto-2026-11-19-001", "format": "IMAGE",
         "topic_id": "parceria-corretor", "slide_sha256": []},
        {"post_id": "captapronto-2026-11-20-001", "format": "CAROUSEL",
         "topic_id": "sinal-sem-prova", "slide_sha256": []},
    ]
    payload = io.BytesIO()
    report = []
    with zipfile.ZipFile(payload, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for post_number, post in enumerate(posts):
            kind = "image" if post["format"] == "IMAGE" else "carousel"
            paths = []
            n = 1 if kind == "image" else 6
            for index in range(1, n + 1):
                jpeg = io.BytesIO()
                color = (((index + post_number * 10) * 23) % 255,
                         ((index + post_number * 10) * 19) % 255, 100)
                with Image.new("RGB", (2160, 2700), color) as img:
                    img.save(jpeg, format="JPEG", quality=80)
                raw = jpeg.getvalue()
                post["slide_sha256"].append(hashlib.sha256(raw).hexdigest())
                suffix = f"auto_live_smoke/{kind}/slide_{index:02d}.jpg"
                z.writestr(suffix, raw)
                paths.append("reports/" + suffix)
            report.append({
                "status": "SMOKE_ONLY_NO_APPROVAL_NO_PUBLICATION",
                "post_id": post["post_id"],
                "format": post["format"],
                "topic_id": post["topic_id"],
                "preview_paths": paths,
            })
        z.writestr("auto_live_smoke/report.json", json.dumps(report))
    contents = payload.getvalue()
    cohort = {
        "evidence_id": "smoke-44423560182",
        "archive_sha256": hashlib.sha256(contents).hexdigest(),
        "posts": posts,
    }
    return cohort, contents


class FinalArtEvidenceTests(unittest.TestCase):

    def test_motor_guard_runs_in_clean_python_without_pillow_preinstall(self):
        """Reproduce the production push preflight BEFORE install dependencies."""
        process = subprocess.run(
            [sys.executable, "-S", "motor_guard.py"],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertIn("Canonical motor guard passed", process.stdout)
        preinstall = subprocess.run(
            [sys.executable, "-S", "-c",
             "from scripts.final_art_evidence import load_registry; "
             "data=load_registry(); print(data['account'])"],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(preinstall.returncode, 0, preinstall.stderr)
        self.assertIn("@metodocaptapronto", preinstall.stdout)

    def test_actual_approved_six_jpeg_bytes_remain_one_human_decision(self):
        manifest = load_registry(ROOT)
        result = verify_human_approved(ROOT, manifest)
        self.assertEqual(result["approved_independent_publications"], 1)
        self.assertEqual(result["approved_slides_in_same_publication"], 6)
        self.assertEqual(result["git_blob_integrity"], "VERIFIED_FOR_ALL_SIX")

    def test_metadata_only_explicitly_does_not_verify_external_jpegs(self):
        report = audit(ROOT)
        self.assertEqual(report["human_approved_independent_posts"], 1)
        self.assertEqual(report["approved_slides_from_same_post"], 6)
        self.assertEqual(report["smoke_final_jpeg_references"], 14)
        self.assertEqual(report["smoke_jpeg_actual_bytes_verified_this_run"], 0)
        self.assertEqual(report["internal_rejected_smoke_posts"], 2)
        self.assertEqual(report["unlabeled_smoke_posts"], 2)
        self.assertEqual(report["human_labeled_independent_negative_posts"], 0)
        self.assertIsNone(report["false_positive_rate"])
        self.assertIsNone(report["false_negative_rate"])
        self.assertFalse(report["can_publish"])
        self.assertFalse(report["can_sign_visual_release"])

    def test_direct_cli_entrypoint_runs_from_repo_root_without_meta(self):
        result = subprocess.run(
            [sys.executable, "scripts/final_art_evidence.py",
             "--output", "reports/final_art_evidence_report.json"],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("FINAL_ART_EVIDENCE:", result.stdout)
        report = json.loads(
            (ROOT / "reports/final_art_evidence_report.json").read_text(encoding="utf-8")
        )
        self.assertFalse(report["can_publish"])
        self.assertEqual(report["smoke_jpeg_actual_bytes_verified_this_run"], 0)

    def test_reused_logical_post_id_from_different_smokes_is_not_merged(self):
        registry = load_registry(ROOT)
        cases = [
            (c["evidence_id"], p["post_id"])
            for c in registry["smoke_cohorts"] for p in c["posts"]
        ]
        self.assertEqual(len(cases), 4)
        self.assertEqual(len(set(cases)), 4)
        self.assertLess(len({p for _, p in cases}), 4)

    def test_mutated_labels_or_fake_release_are_never_accepted(self):
        valid = load_registry(ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "content").mkdir()
            path = root / "content/final_art_evidence_v1.json"
            for mutation in ("promote_smoke", "pretend_approved", "wrong_account",
                             "duplicate_source_sha", "bad_artifact_id", "duplicate_run"):
                record = copy.deepcopy(valid)
                if mutation == "promote_smoke":
                    record["smoke_cohorts"][0]["decision"] = "HUMAN_APPROVED"
                elif mutation == "pretend_approved":
                    record["restrictions"]["can_publish"] = True
                elif mutation == "wrong_account":
                    record["account"] = "@otherproject"
                elif mutation == "duplicate_source_sha":
                    record["smoke_cohorts"][1]["posts"][0]["slide_sha256"][0] = (
                        record["smoke_cohorts"][0]["posts"][0]["slide_sha256"][0]
                    )
                elif mutation == "bad_artifact_id":
                    record["smoke_cohorts"][1]["artifact_id"] = 0
                else:
                    record["smoke_cohorts"][1] = copy.deepcopy(record["smoke_cohorts"][0])
                path.write_text(json.dumps(record))
                with self.subTest(mutation=mutation), self.assertRaises(EvidenceError):
                    load_registry(root)

    def test_real_zip_format_byte_sha_and_dimensions_checked(self):
        cohort, raw = build_fixture_zip()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "artifact.zip"
            path.write_bytes(raw)
            inspected = verify_archive(cohort, path)
            self.assertEqual(inspected["files"], 7)
            self.assertEqual(inspected["verification"], "ACTUAL_FINAL_JPEG_BYTES_VERIFIED")
            bad = copy.deepcopy(cohort)
            bad["posts"][1]["slide_sha256"][3] = "0" * 64
            with self.assertRaisesRegex(EvidenceError, "pixels differ"):
                verify_archive(bad, path)
            path.write_bytes(raw + b"archive_changed")
            with self.assertRaisesRegex(EvidenceError, "SHA256 mismatch"):
                verify_archive(cohort, path)

    def test_partial_artifacts_are_never_counted_as_verified(self):
        cohort, raw = build_fixture_zip()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "artifact.zip"
            path.write_bytes(raw)
            partial = copy.deepcopy(cohort)
            partial["posts"][1]["slide_sha256"].pop()
            with self.assertRaisesRegex(EvidenceError, "report"):
                verify_archive(partial, path)


if __name__ == "__main__":
    unittest.main()
