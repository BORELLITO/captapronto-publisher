"""Fail-closed, no-network regressions for blinded five-publication final-art review."""
from __future__ import annotations

import copy
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from scripts.blind_visual_review import (
    ROOT, REVIEW_CHECKS, sample_id, digest_images, preview,
    collect_cases, build_packet,
)
from scripts.final_art_evidence import EvidenceError, load_registry


class BlindVisualReviewTests(unittest.TestCase):
    def setUp(self):
        (ROOT / "reports").mkdir(exist_ok=True)

    def test_exact_five_units_and_twenty_slide_hashes_no_status_leak(self):
        cases = collect_cases(ROOT)
        self.assertEqual(len(cases), 5)
        self.assertEqual(sum(len(x["media"]) for x in cases), 20)
        self.assertEqual(
            sorted(x["format"] for x in cases),
            ["CAROUSEL", "CAROUSEL", "CAROUSEL", "IMAGE", "IMAGE"],
        )
        self.assertEqual(len({x["id"] for x in cases}), 5)
        # A reused post ID in two independent runs must NOT merge two cases.
        self.assertNotEqual(
            sample_id("smoke-44423560182", "captapronto-2026-11-20-001"),
            sample_id("smoke-44506199051", "captapronto-2026-11-20-001"),
        )

    def test_actual_six_approved_blobs_generate_real_360px_previews(self):
        with tempfile.TemporaryDirectory(prefix="cp-blind-", dir=ROOT / "reports") as tmp:
            pack = build_packet(ROOT, output=Path(tmp) / "packet")
            self.assertEqual(pack["status"], "PREVIEW_DATA_INCOMPLETE_DO_NOT_SCORE")
            self.assertEqual(pack["mobile_previews_verified"], 6)
            self.assertEqual(pack["original_final_jpegs_referenced"], 20)
            self.assertFalse(pack["can_publish"])
            self.assertFalse(pack["can_sign_visual_release"])
            approved_previews = [p for c in pack["cases"] for p in c["media"]
                                 if p["mobile_preview"]]
            self.assertEqual(len(approved_previews), 6)
            for record in approved_previews:
                path = Path(tmp) / "packet" / record["mobile_preview"]
                self.assertTrue(path.is_file())
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                                 record["mobile_preview_sha256"])
                with Image.open(path) as im:
                    self.assertEqual(im.size, (360, 450))
                    self.assertEqual(im.format, "JPEG")

    def test_blind_packet_contains_no_ground_truth_provenance_or_mock_approval(self):
        with tempfile.TemporaryDirectory(prefix="cp-blind-", dir=ROOT / "reports") as tmp:
            pack = build_packet(ROOT, output=Path(tmp))
            public = (Path(tmp) / "blind_review_packet.json").read_text(encoding="utf-8")
            for protected in (
                "HUMAN_APPROVED", "INTERNAL_SMOKE_POST_REJECTED",
                "UNLABELED_FINAL_ART", "batch_id", "source_path",
                "artifact_id", "run_id", "source_page",
                "2026-11-18", "2026-11-20", "captapronto-2026",
            ):
                self.assertNotIn(protected, public)
            template = json.loads(
                (Path(tmp) / "unsigned_review_template.json").read_text(encoding="utf-8")
            )
            self.assertTrue(template["review_input_is_not_a_release"])
            self.assertIsNone(template["release_signature_sha256"])
            self.assertEqual(len(template["cases"]), 5)
            self.assertTrue(all(x["judgment"] is None and x["rights_source_evidence"] is None
                                and all(y is None for y in x["checks"].values())
                                for x in template["cases"]))
            self.assertEqual({tuple(sorted(x["checks"])) for x in template["cases"]},
                             {tuple(sorted(REVIEW_CHECKS))})
            self.assertEqual({x["case_id"] for x in template["cases"]},
                             {x["case_id"] for x in pack["cases"]})

    def test_rejects_output_escape_before_creating_external_folder(self):
        with tempfile.TemporaryDirectory(prefix="cp-outside-") as tmp:
            bad = Path(tmp) / "should-not-exist"
            with self.assertRaisesRegex(EvidenceError, "under the repository"):
                build_packet(ROOT, output=bad)
            self.assertFalse(bad.exists())

    def test_bad_zip_cannot_be_treated_as_verified_pixels(self):
        with tempfile.TemporaryDirectory(prefix="cp-blind-", dir=ROOT / "reports") as tmp:
            corrupted = Path(tmp) / "fake.zip"
            corrupted.write_bytes(b"not a trusted historical archive")
            dest = Path(tmp) / "packet"
            with self.assertRaises(EvidenceError):
                build_packet(ROOT, output=dest, archives={
                    "smoke-44423560182": corrupted
                })
            self.assertFalse(dest.exists())

    def test_previews_require_real_jpeg_dimensions_and_media_hashes(self):
        with tempfile.TemporaryDirectory(prefix="cp-img-") as tmp:
            dest = Path(tmp) / "preview.jpg"
            img = Image.new("RGB", (2160, 2700), (45, 60, 65))
            buf = io.BytesIO()
            img.save(buf, format="JPEG")
            digest = preview(buf.getvalue(), dest)
            self.assertEqual(digest, hashlib.sha256(dest.read_bytes()).hexdigest())
            with Image.open(dest) as thumb:
                self.assertEqual(thumb.size, (360, 450))
            for size in ((1080, 1350), (200, 100)):
                bad = io.BytesIO()
                Image.new("RGB", size, (5, 6, 7)).save(bad, format="JPEG")
                with self.assertRaisesRegex(EvidenceError, "real 2160x2700"):
                    preview(bad.getvalue(), dest)
            with self.assertRaisesRegex(EvidenceError, "repeated"):
                digest_images(["a"*64, "a"*64])

    def test_source_registry_never_promotes_internal_rejection(self):
        registry = load_registry(ROOT)
        self.assertEqual(registry["human_approved_reference"]["decision"],
                         "HUMAN_APPROVED_HISTORICAL")
        self.assertEqual(
            {cohort["decision"] for cohort in registry["smoke_cohorts"]},
            {"INTERNAL_SMOKE_POST_REJECTED_NOT_USER_APPROVAL",
             "UNLABELED_FINAL_ART_DIAGNOSTIC_ONLY"},
        )
        self.assertFalse(registry["restrictions"]["can_publish"])


if __name__ == "__main__":
    unittest.main()
