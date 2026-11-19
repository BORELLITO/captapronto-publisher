"""Fail-closed recovery of uncertain Instagram publication attempts.

All tests run locally with mocks. They never call Meta, Cloudinary, or publish.
"""
from __future__ import annotations

import unittest
from unittest.mock import patch

import publisher


class InflightFailClosedTests(unittest.TestCase):
    def setUp(self):
        self.single = {
            "id": "captapronto-2026-11-19-001",
            "media_type": "IMAGE",
            "image_url": "https://cdn.example.test/a.jpg",
            "caption": "Exemplo de teste.",
        }
        self.carousel = {
            **self.single,
            "media_type": "CAROUSEL",
            "media_items": [
                "https://cdn.example.test/a.jpg",
                "https://cdn.example.test/b.jpg",
            ],
        }

    def test_empty_inflight_is_eligible_for_normal_preflight(self):
        publisher.require_clear_inflight_before_post(self.single["id"], {})

    def test_a_different_post_key_does_not_corrupt_target_recovery(self):
        publisher.require_clear_inflight_before_post(
            self.single["id"], {"some-other-post": {"status": "publishing"}}
        )

    def test_unknown_or_incomplete_image_states_cannot_call_meta(self):
        for state in (
            {"status": "VERIFY_PENDING"},                  # missing remote_id
            {"status": "UNKNOWN_REMOTE_STATE"},
            {"status": "publishing", "container_id": "c1"},
            {"status": "container_created", "container_id": "c1"},
            {"status": "not-recognized"},
            {},                                              # malformed checkpoint
        ):
            with (
                self.subTest(state=state),
                patch.object(publisher, "DRY_RUN", False),
                patch.object(publisher, "api") as provider,
                patch.object(publisher, "save_json") as storage,
            ):
                with self.assertRaisesRegex(publisher.PublisherError, "UNKNOWN_REMOTE_STATE"):
                    publisher.publish_post(
                        "ig-id", self.single, {self.single["id"]: state}
                    )
                provider.assert_not_called()
                storage.assert_not_called()

    def test_uncertain_carousel_never_recreates_children_or_parent(self):
        for state in (
            {"status": "VERIFY_PENDING"},
            {"status": "publishing", "parent_container_id": "parent1"},
            {"status": "children_created", "child_ids": ["child1"]},
            {"status": "parent_created", "parent_container_id": "parent1"},
            {"status": "UNKNOWN_REMOTE_STATE"},
        ):
            with (
                self.subTest(state=state),
                patch.object(publisher, "api") as provider,
                patch.object(publisher, "save_json") as storage,
            ):
                with self.assertRaisesRegex(publisher.PublisherError, "UNKNOWN_REMOTE_STATE"):
                    publisher.publish_carousel(
                        "ig-id", self.carousel, {self.single["id"]: state}
                    )
                provider.assert_not_called()
                storage.assert_not_called()

    def test_a_fresh_image_still_creates_one_container(self):
        with (
            patch.object(publisher, "DRY_RUN", False),
            patch.object(publisher, "api", side_effect=[
                {"id": "new-container"}, {"id": "remote-1"},
            ]) as provider,
            patch.object(publisher, "wait_until_ready"),
            patch.object(publisher, "save_json"),
            patch.object(publisher, "persist_publish_claim"),
        ):
            inflight = {}
            result = publisher.publish_post("ig-id", self.single, inflight)
            self.assertEqual(result, "remote-1")
            self.assertEqual(provider.call_count, 2)
            self.assertEqual(inflight[self.single["id"]]["status"], "publishing")

    def test_staging_rejects_every_existing_inflight_record(self):
        from pathlib import Path
        stage_source = (
            Path(__file__).resolve().parents[1] / "scripts" / "stage_approved_carousel.py"
        ).read_text(encoding="utf-8")
        self.assertIn('if post_id in (inflight.get("inflight") or {}):', stage_source)
        self.assertIn("staging e uploads bloqueados até reconciliação", stage_source)


if __name__ == "__main__":
    unittest.main()
