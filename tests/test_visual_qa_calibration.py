"""Honest QA calibration: real immutable approved media, archived negative scores."""
from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from scripts.visual_pixel_probe import RISK_MARGIN
from scripts.visual_qa_calibration import (
    ROOT, CalibrationError, calibrate, evaluate_recorded_negative_cases,
    validate_approved_reference,
)


class VisualQACalibrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads(
            (ROOT / "content/visual_qa_calibration_v1.json").read_text(encoding="utf-8")
        )
        cls.approved = json.loads(
            (ROOT / "content/approved_batches/2026-11-18.json").read_text(encoding="utf-8")
        )
        cls.ledger = json.loads(
            (ROOT / "state/published.json").read_text(encoding="utf-8")
        )

    def test_real_positive_media_is_six_slides_of_one_publication(self):
        result = validate_approved_reference(ROOT, self.approved, self.ledger, self.cases)
        self.assertEqual(result["approved_independent_publications"], 1)
        self.assertEqual(result["approved_slides_in_same_publication"], 6)
        self.assertEqual(result["approved_format"], "CAROUSEL")
        self.assertEqual(result["git_blob_integrity"], "VERIFIED_FOR_ALL_SIX")

    def test_old_and_new_threshold_grounded_in_four_real_negative_scores(self):
        self.assertEqual(RISK_MARGIN, 0.04)
        result = evaluate_recorded_negative_cases(self.cases, [0.012, RISK_MARGIN])
        old, new = result["margin_trials"]
        self.assertEqual(old["rejected_cases_flagged"], 0)
        self.assertEqual(new["rejected_cases_flagged"], 4)
        self.assertIsNone(new["false_positive_rate"])
        self.assertFalse(new["live_inference_reexecuted"])
        self.assertEqual(result["independent_negative_publications"], 0)
        self.assertFalse(result["pixels_in_current_repo"])

    def test_missing_or_forged_ground_truth_never_becomes_approved(self):
        approved = copy.deepcopy(self.approved)
        approved["slide_files"][0]["git_blob_sha"] = "0" * 40
        with self.assertRaisesRegex(CalibrationError, "exact Git blob"):
            validate_approved_reference(ROOT, approved, self.ledger, self.cases)
        approved = copy.deepcopy(self.approved)
        approved["status"] = "AUTO_QA_APPROVED"
        with self.assertRaisesRegex(CalibrationError, "human-approved batch"):
            validate_approved_reference(ROOT, approved, self.ledger, self.cases)
        invalid_ledger = {"published": {}}
        with self.assertRaisesRegex(CalibrationError, "reconciled"):
            validate_approved_reference(ROOT, self.approved, invalid_ledger, self.cases)
        bad = copy.deepcopy(self.cases)
        bad["negative_observations"][0]["source_sha256"] = bad["negative_observations"][1]["source_sha256"]
        with self.assertRaisesRegex(CalibrationError, "Duplicated"):
            evaluate_recorded_negative_cases(bad, [0.04])
        bad = copy.deepcopy(self.cases)
        bad["negative_observations"][0]["expert_label"] = "HUMAN_APPROVED"
        with self.assertRaisesRegex(CalibrationError, "Historical rejection"):
            evaluate_recorded_negative_cases(bad, [0.04])

    def test_false_approval_or_untrusted_margin_not_reported(self):
        result = calibrate(ROOT)
        self.assertEqual(result["status"], "INSUFFICIENT_GROUND_TRUTH_FOR_INDEPENDENT_APPROVAL")
        self.assertFalse(result["can_publish"])
        self.assertFalse(result["can_sign_visual_release"])
        self.assertFalse(result["calibration_restrictions"]["same_class_positive_and_negative_examples"])
        self.assertEqual(result["release_state"], "PUBLISH_HOLD")
        self.assertNotIn("release_signature_sha256", json.dumps(result))
        for bad in (-1, float("nan"), 0.5):
            with self.assertRaises(CalibrationError):
                evaluate_recorded_negative_cases(self.cases, [bad])

    def test_wrong_source_or_repeated_image_baseline_cannot_pass(self):
        rejected = copy.deepcopy(self.approved)
        rejected["slide_files"][0]["path"] = "../../outside.jpg"
        with self.assertRaisesRegex(CalibrationError, "approved content prefix"):
            validate_approved_reference(ROOT, rejected, self.ledger, self.cases)
        repeated = copy.deepcopy(self.approved)
        repeated["slide_files"][1] = {
            **repeated["slide_files"][0], "index": 2
        }
        with self.assertRaisesRegex(CalibrationError, "exact Git blob"):
            validate_approved_reference(ROOT, repeated, self.ledger, self.cases)


if __name__ == "__main__":
    unittest.main()
