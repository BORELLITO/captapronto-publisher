"""MASTER V2 release invariants. No network, Cloudinary upload or Instagram POST."""
from __future__ import annotations

import hashlib
import hmac
import json
import unittest
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from scripts.release_guard import (
    REVIEW_CHECKS, ReleaseHold, approved_image_digest,
    assert_ig_numeric_binding, check_automated_release,
)
from scripts.editorial_brief import make_brief, effective_editorial_state
from scripts import meta_preflight

ROOT = Path(__file__).resolve().parents[1]


def test_manifest() -> dict:
    return {
        "status": "AUTO_QA_APPROVED",
        "post_id": "captapronto-2026-11-19-001",
        "batch_id": "CAPTAPRONTO-PREMIUM-2026-11-19-V1",
        "account": "@metodocaptapronto",
        "caption": "Original caption with no invented facts.",
    }


def review_for(batch: dict, images: list[tuple[Path, str]]) -> dict:
    return {
        "status": "APPROVED",
        "post_id": batch["post_id"],
        "batch_id": batch["batch_id"],
        "account": batch["account"],
        "media_digest_sha256": approved_image_digest(images),
        "caption_sha256": hashlib.sha256(batch["caption"].encode("utf-8")).hexdigest(),
        "reviewer_class": "independent_visual_provider",
        "review_reference": "auditor-run-12",
        "reviewed_at": "2026-11-19T09:00:00-03:00",
        "source_proof": "authenticated-review-provider-record-12",
        "automated_generator": False,
        "checks": {k: True for k in REVIEW_CHECKS},
    }


def sign(review: dict, key: str) -> dict:
    result = deepcopy(review)
    encoded = json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    result["release_signature_sha256"] = hmac.new(
        key.encode("utf-8"), encoded.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return result


class MasterV2ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.config = {"auto_publication": {"enabled": False, "release_state": "PUBLISH_HOLD"}}
        self.batch = test_manifest()
        self.images = [(Path("slide_01.jpg"), "a" * 64)]
        self.key = "local-test-key-only-do-not-use-in-production-2026"

    def test_auto_generated_qa_does_not_mean_visual_approval(self):
        with self.assertRaisesRegex(ReleaseHold, "PUBLISH_HOLD"):
            check_automated_release(self.config, self.batch, self.images, None)
        self.config["auto_publication"].update(enabled=True, release_state="VERIFIED")
        with self.assertRaisesRegex(ReleaseHold, "laudo visual independente"):
            check_automated_release(self.config, self.batch, self.images, None)

    def test_review_must_match_exact_images_caption_and_account(self):
        self.config["auto_publication"].update(enabled=True, release_state="VERIFIED")
        review = sign(review_for(self.batch, self.images), self.key)
        with patch.dict("os.environ", {"CAPTAPRONTO_VISUAL_RELEASE_HMAC_KEY": self.key}):
            check_automated_release(self.config, self.batch, self.images, review)
            with self.assertRaisesRegex(ReleaseHold, "hashes do lote"):
                check_automated_release(self.config, self.batch,
                                        [(Path("slide_01.jpg"), "b" * 64)], review)
            altered = {**self.batch, "caption": "newly edited after approval"}
            with self.assertRaisesRegex(ReleaseHold, "legenda alterada"):
                check_automated_release(self.config, altered, self.images, review)
            altered = {**self.batch, "account": "@another_account"}
            with self.assertRaisesRegex(ReleaseHold, "conta do lote"):
                check_automated_release(self.config, altered, self.images, review)

    def test_unsigned_forged_or_untrusted_review_rejected(self):
        self.config["auto_publication"].update(enabled=True, release_state="VERIFIED")
        report = review_for(self.batch, self.images)
        with patch.dict("os.environ", {"CAPTAPRONTO_VISUAL_RELEASE_HMAC_KEY": self.key}):
            with self.assertRaisesRegex(ReleaseHold, "assinatura"):
                check_automated_release(self.config, self.batch, self.images, report)
            forged = sign(report, self.key)
            forged["checks"]["mobile_readability"] = False
            with self.assertRaisesRegex(ReleaseHold, "incompleta"):
                check_automated_release(self.config, self.batch, self.images, forged)
            self.assertNotEqual(forged["release_signature_sha256"], sign(forged, self.key)["release_signature_sha256"])
            tampered = sign(report, self.key)
            tampered["review_reference"] = "different-review-after-signature"
            with self.assertRaisesRegex(ReleaseHold, "assinatura de aprovação inválida"):
                check_automated_release(self.config, self.batch, self.images, tampered)
            forbidden = sign({**report, "review_reference": "SELF_ATTESTED"}, self.key)
            with self.assertRaisesRegex(ReleaseHold, "autodeclaração"):
                check_automated_release(self.config, self.batch, self.images, forbidden)
        with patch.dict("os.environ", {"CAPTAPRONTO_VISUAL_RELEASE_HMAC_KEY": ""}):
            with self.assertRaisesRegex(ReleaseHold, "chave independente"):
                check_automated_release(self.config, self.batch, self.images,
                                        sign(report, self.key))

    def test_main_release_is_a_real_hold_not_a_human_claim(self):
        cfg = json.loads((ROOT / "content/editorial_config.json").read_text(encoding="utf-8"))
        self.assertFalse(cfg["auto_publication"]["enabled"])
        self.assertEqual(cfg["auto_publication"]["release_state"], "PUBLISH_HOLD")
        self.assertEqual(cfg["visual_engine"]["production_approval_gate"], "human_approved_only")
        workflow = (ROOT / ".github/workflows/publish.yml").read_text(encoding="utf-8")
        self.assertIn("CAPTAPRONTO_EXPECTED_IG_ID", workflow)
        self.assertIn("CAPTAPRONTO_VISUAL_RELEASE_HMAC_KEY", workflow)
        from motor_guard import assert_canonical_motor
        self.assertEqual(assert_canonical_motor()["motor_id"], "captapronto-one-engine-v1")

    def test_numeric_ig_account_binding_is_mandatory(self):
        with self.assertRaises(ReleaseHold):
            assert_ig_numeric_binding("17841450000000001", None)
        with self.assertRaises(ReleaseHold):
            assert_ig_numeric_binding("17841450000000001", "17841450000000002")
        with self.assertRaises(ReleaseHold):
            assert_ig_numeric_binding("fake-ig", "17841450000000001")
        assert_ig_numeric_binding("17841450000000001", "17841450000000001")

    def test_meta_identity_probe_is_read_only_and_requires_unique_match(self):
        mock_pages = {"data": [
            {"instagram_business_account": {"id": "17841450000000001", "username": "metodocaptapronto"}},
            {"instagram_business_account": {"id": "17841450000000002", "username": "other"}},
        ]}
        with (
            patch.dict("os.environ", {"CAPTAPRONTO_EXPECTED_IG_ID": "17841450000000001"}),
            patch.object(meta_preflight, "get", return_value=(mock_pages, {"status": "OK"})) as call,
        ):
            self.assertEqual(meta_preflight.identity_only(), 0)
            self.assertEqual(call.call_count, 1)
            self.assertEqual(call.call_args.args[0], "/me/accounts")
        with (
            patch.dict("os.environ", {"CAPTAPRONTO_EXPECTED_IG_ID": "17841450000000002"}),
            patch.object(meta_preflight, "get", return_value=(mock_pages, {"status": "OK"})),
        ):
            self.assertEqual(meta_preflight.identity_only(), 2)
        mock_pages["data"].append({
            "instagram_business_account": {"id": "17841450000000003", "username": "metodocaptapronto"}
        })
        with (
            patch.dict("os.environ", {"CAPTAPRONTO_EXPECTED_IG_ID": "17841450000000001"}),
            patch.object(meta_preflight, "get", return_value=(mock_pages, {"status": "OK"})),
        ):
            self.assertEqual(meta_preflight.identity_only(), 2)

    def test_35_day_alternation_only_consumes_verified_remote_posts(self):
        config = json.loads((ROOT / "content/editorial_config.json").read_text(encoding="utf-8"))
        state = {"sequence": 48, "history": []}
        queue = {"posts": []}
        ledger = {"published": {}}
        start = date(2026, 11, 19)
        successes = 0
        for offset in range(35):
            day = start + timedelta(days=offset)
            effective = effective_editorial_state(state, queue, ledger)
            brief = make_brief(day, effective, queue, ledger, config)
            expected = "IMAGE" if successes % 2 == 0 else "CAROUSEL"
            self.assertEqual(brief["media_type"], expected)
            self.assertEqual(brief["status"], "BRIEF_ONLY_NOT_APPROVED")
            if offset % 4 == 0:
                # Rejection or unavailability: do not consume sequence.
                continue
            queue["posts"].append({
                "id": brief["post_id"],
                "editorial": {"sequence": effective["sequence"],
                              "topic_id": brief["topic_id"],
                              "layout_id": brief["visual"]["layout_id"],
                              "series_id": brief["series_id"]},
            })
            ledger["published"][brief["post_id"]] = {"verified": True}
            state = effective_editorial_state(state, queue, ledger)
            successes += 1
            self.assertEqual(state["sequence"], 48 + successes)


if __name__ == "__main__":
    unittest.main()
