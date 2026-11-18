"""Regression: review dossier must not manufacture approval or touch publishing."""
from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from scripts.visual_review_dossier import build_review_dossier
from scripts.release_guard import ReleaseHold, check_automated_release


class ReviewDossierTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.day = "2026-11-19"
        (self.root / "content/approved_batches").mkdir(parents=True)
        (self.root / "content/approved_media" / self.day).mkdir(parents=True)
        self.path = self.root / "content/approved_media" / self.day / "slide_01.jpg"
        Image.new("RGB", (2160, 2700), "#123B43").save(self.path, "JPEG")
        self.digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.batch = {
            "status": "AUTO_QA_APPROVED",
            "account": "@metodocaptapronto",
            "post_id": "captapronto-2026-11-19-001",
            "batch_id": "CAPTAPRONTO-PREMIUM-2026-11-19-V1",
            "caption": "Não afirmar o que não foi verificado.",
        }
        self.batch_file = self.root / "content/approved_batches" / f"{self.day}.json"
        self.batch_file.write_text(json.dumps(self.batch), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_creates_pending_review_request_without_release(self):
        out = self.root / "reports/review"
        with patch("scripts.stage_approved_carousel.validate_batch", return_value=[(self.path, self.digest)]):
            result = build_review_dossier(self.root, self.day, out)
        self.assertEqual(result["status"], "PENDING_INDEPENDENT_VISUAL_REVIEW")
        self.assertEqual(result["count"], 1)
        self.assertTrue((out / "review_contact_sheet.jpg").is_file())
        request = json.loads((out / "review_request.json").read_text())
        self.assertIsNone(request["release_signature_sha256"])
        self.assertEqual(request["media"][0]["sha256"], self.digest)
        self.assertTrue(all(value is None for value in request["checks"].values()))
        self.assertEqual(request["caption_sha256"],
                         hashlib.sha256(self.batch["caption"].encode()).hexdigest())
        self.assertEqual(json.loads(self.batch_file.read_text()), self.batch)
        self.assertFalse((self.root / "content/queue.json").exists())
        self.assertFalse((self.root / "state/published.json").exists())
        config = {"auto_publication": {"enabled": True, "release_state": "VERIFIED"}}
        with self.assertRaisesRegex(ReleaseHold, "laudo visual"):
            check_automated_release(config, self.batch, [(self.path, self.digest)], request)

    def test_human_historical_batch_not_reclassified_as_auto(self):
        self.batch["status"] = "HUMAN_APPROVED"
        self.batch_file.write_text(json.dumps(self.batch))
        with patch("scripts.stage_approved_carousel.validate_batch", return_value=[(self.path, self.digest)]):
            with self.assertRaisesRegex(ValueError, "exclusivo de lote AUTO"):
                build_review_dossier(self.root, self.day, self.root / "reports")

    def test_rejects_invalid_dates_and_broken_media_before_review(self):
        with self.assertRaisesRegex(ValueError, "Data inválida"):
            build_review_dossier(self.root, "2026-02-30", self.root / "reports")
        with patch("scripts.stage_approved_carousel.validate_batch", side_effect=ValueError("hash mismatch")):
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                build_review_dossier(self.root, self.day, self.root / "reports")
        self.assertFalse((self.root / "reports").exists())


if __name__ == "__main__":
    unittest.main()
