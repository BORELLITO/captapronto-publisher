"""Blind reviewer intake regressions: no fabricated review or automated release."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.blind_visual_review import ROOT, REVIEW_CHECKS, build_packet
from scripts.blind_review_intake import (
    IntakeError, assert_packet, build_unsigned_template, check_intake,
    packet_fingerprint,
)


class IntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / "reports").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="cp-intake-initial-", dir=ROOT / "reports") as d:
            cls.packet = build_packet(ROOT, output=Path(d) / "packet")

    def fresh(self):
        return build_unsigned_template(self.packet)

    def complete_metadata_only_for_fixture(self):
        """Only synthetic metadata for exercise; NEVER a verified external review."""
        p = copy.deepcopy(self.packet)
        for case in p["cases"]:
            for media in case["media"]:
                if media["mobile_preview"] is None:
                    media["mobile_preview"] = f'{case["case_id"]}/slide_{media["index"]:02d}_360.jpg'
                    media["mobile_preview_sha256"] = "f" * 64
        p["mobile_previews_verified"] = 20
        p["status"] = "READY_FOR_INDEPENDENT_DIAGNOSTIC_REVIEW"
        assert_packet(p)
        return p

    def test_unsigned_template_is_bound_and_never_release(self):
        packet = self.packet
        request = self.fresh()
        self.assertEqual(len(request["cases"]), 5)
        self.assertEqual(len(request["packet_fingerprint_sha256"]), 64)
        self.assertEqual(request["packet_fingerprint_sha256"], packet_fingerprint(packet))
        self.assertTrue(request["review_input_is_not_a_release"])
        self.assertIsNone(request["release_signature_sha256"])
        self.assertTrue(all(case["judgment"] is None for case in request["cases"]))
        self.assertTrue(all(set(case["checks"]) == set(REVIEW_CHECKS)
                            for case in request["cases"]))

    def test_ci_incomplete_packet_is_not_falsely_reviewed(self):
        result = check_intake(self.packet, self.fresh())
        self.assertEqual(result["status"], "NO_REVIEW_SUBMITTED")
        self.assertEqual(result["reviewed_cases"], 0)
        self.assertEqual(result["pending_cases"], 5)
        self.assertEqual(result["packet_preview_hashes_declared"], 6)
        self.assertEqual(result["issue_backlog"], [])
        self.assertIsNone(result["false_positive_rate"])
        self.assertFalse(result["independent_reviewer_verified"])
        self.assertFalse(result["can_sign_visual_release"])
        self.assertFalse(result["can_publish"])

    def test_packet_and_review_digest_changes_are_blocked(self):
        sample = self.fresh()
        sample["cases"][0]["media_digest_sha256"] = "0" * 64
        with self.assertRaisesRegex(IntakeError, "digest"):
            check_intake(self.packet, sample)
        sample = self.fresh()
        sample["packet_fingerprint_sha256"] = "e" * 64
        with self.assertRaisesRegex(IntakeError, "packet"):
            check_intake(self.packet, sample)
        sample = self.fresh()
        sample["release_signature_sha256"] = "a" * 64
        with self.assertRaisesRegex(IntakeError, "release"):
            check_intake(self.packet, sample)
        p = copy.deepcopy(self.packet)
        p["account"] = "@victorborelli.imoveis"
        with self.assertRaisesRegex(IntakeError, "identity"):
            check_intake(p, self.fresh())
        p = copy.deepcopy(self.packet)
        p["cases"][0]["media"][0]["original_jpeg_sha256"] = "a" * 64
        with self.assertRaisesRegex(IntakeError, "digest"):
            assert_packet(p)

    def test_reviewer_footprint_without_real_external_proof_never_becomes_approval(self):
        p = self.complete_metadata_only_for_fixture()
        f = build_unsigned_template(p)
        f["reviewer_reference"] = "fixture-third-party-record-not-verified"
        f["reviewed_at"] = "2026-11-19T13:30:00-03:00"
        f["reviewer_proof"] = "fixture-evidence-only-no-independence"
        for index, case in enumerate(f["cases"]):
            if index == 0:
                case["judgment"] = "NEEDS_REVISION"
                case["checks"]["photo_topic_coherence"] = False
                case["checks"]["mobile_360px_legibility"] = False
                case["observations"] = "Cenário não corresponde à pauta; tipografia pequena"
            elif index == 1:
                case["judgment"] = "SUITABLE"
                case["checks"] = {check: True for check in REVIEW_CHECKS}
            else:
                case["judgment"] = "ABSTAIN"
                case["observations"] = "Sem referência de licenciamento e contexto"
        result = check_intake(p, f)
        self.assertEqual(result["reviewed_cases"], 5)
        self.assertEqual(result["pending_cases"], 0)
        self.assertEqual(result["judgments"]["SUITABLE"], 1)
        self.assertEqual(result["status"], "REVIEW_SUBMITTED_BUT_NOT_INDEPENDENTLY_VERIFIED")
        self.assertEqual([issue["priority"] for issue in result["issue_backlog"]], ["P0", "P0"])
        self.assertFalse(result["independent_reviewer_verified"])
        self.assertFalse(result["can_publish"])
        self.assertFalse(result["can_sign_visual_release"])
        self.assertIsNone(result["false_negative_rate"])

    def test_scoring_with_missing_previews_is_blocked(self):
        f = self.fresh()
        f["reviewer_reference"] = "a"
        f["reviewed_at"] = "2026-11-19T13:30:00-03:00"
        f["reviewer_proof"] = "external-proof-claim"
        f["cases"][0]["judgment"] = "SUITABLE"
        f["cases"][0]["checks"] = {k: True for k in REVIEW_CHECKS}
        with self.assertRaisesRegex(IntakeError, "missing JPEG previews"):
            check_intake(self.packet, f)

    def test_invalid_partial_answer_and_contradictory_suitability_blocked(self):
        f = self.fresh()
        f["cases"][0]["checks"]["official_brand_and_logo"] = True
        with self.assertRaisesRegex(IntakeError, "Pending case"):
            check_intake(self.packet, f)
        p = self.complete_metadata_only_for_fixture()
        f = build_unsigned_template(p)
        f["cases"][0]["judgment"] = "SUITABLE"
        f["cases"][0]["checks"] = {k: True for k in REVIEW_CHECKS}
        f["cases"][0]["checks"]["premium_documentary_appearance"] = False
        with self.assertRaisesRegex(IntakeError, "all eight"):
            check_intake(p, f)
        f["cases"][0]["judgment"] = "NEEDS_REVISION"
        f["cases"][0]["checks"]["premium_documentary_appearance"] = False
        with self.assertRaisesRegex(IntakeError, "reason"):
            check_intake(p, f)

    def test_duplicate_unknown_ids_and_fake_reviewer_proof_blocked(self):
        p = self.complete_metadata_only_for_fixture()
        f = build_unsigned_template(p)
        f["cases"][1]["case_id"] = f["cases"][0]["case_id"]
        with self.assertRaisesRegex(IntakeError, "Unknown/duplicate"):
            check_intake(p, f)
        f = build_unsigned_template(p)
        f["cases"][0]["judgment"] = "ABSTAIN"
        f["cases"][0]["observations"] = "Contexto insuficiente"
        f["reviewer_reference"] = "SELF_ATTESTED"
        f["reviewed_at"] = "2026-11-19T13:30:00-03:00"
        f["reviewer_proof"] = "SELF_ATTESTED"
        with self.assertRaisesRegex(IntakeError, "self-attestation"):
            check_intake(p, f)
        f = build_unsigned_template(p)
        f["cases"][0]["judgment"] = "ABSTAIN"
        f["cases"][0]["observations"] = "Contexto insuficiente"
        with self.assertRaisesRegex(IntakeError, "reviewer reference"):
            check_intake(p, f)

    def test_invalid_truthy_check_and_naive_timestamp_fail(self):
        p = self.complete_metadata_only_for_fixture()
        f = build_unsigned_template(p)
        f["cases"][0]["checks"]["photo_topic_coherence"] = 1
        with self.assertRaisesRegex(IntakeError, "true, false"):
            check_intake(p, f)
        f = build_unsigned_template(p)
        f["reviewer_reference"] = "external"
        f["reviewed_at"] = "2026-11-19T13:30:00"
        f["reviewer_proof"] = "independent-document-reference"
        with self.assertRaisesRegex(IntakeError, "timezone"):
            check_intake(p, f)

    def test_direct_cli_consumes_generated_empty_form(self):
        with tempfile.TemporaryDirectory(prefix="cp-intake-cli-", dir=ROOT / "reports") as folder:
            dest = Path(folder)
            packet = build_packet(ROOT, output=dest / "blind")
            proc = subprocess.run(
                [sys.executable, "scripts/blind_review_intake.py",
                 "--packet", str(dest / "blind/blind_review_packet.json"),
                 "--response", str(dest / "blind/unsigned_review_template.json"),
                 "--output", str(dest / "blind/intake_report.json")],
                cwd=ROOT, capture_output=True, text=True, timeout=30
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads((dest / "blind/intake_report.json").read_text())
            self.assertFalse(report["can_publish"])
            self.assertEqual(report["pending_cases"], 5)
            self.assertIn("NO_REVIEW_SUBMITTED", proc.stdout)


if __name__ == "__main__":
    unittest.main()
