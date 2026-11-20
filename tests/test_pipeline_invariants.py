"""Regressions for the real post lifecycle: prepare -> verify Meta -> consume sequence."""
from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import publisher
from scripts import stage_approved_carousel as premium
from scripts.editorial_brief import next_available_day, effective_editorial_state


class PipelineInvariants(TestCase):
    def test_main_code_changes_run_ci_without_allowing_push_publication(self):
        workflow = (Path(__file__).resolve().parents[1] /
                    ".github/workflows/publish.yml").read_text(encoding="utf-8")
        for required_path in ('"scripts/**"', '"tests/**"', '"publisher.py"',
                              '"content_engine.py"', '"motor_guard.py"',
                              '"carousel_renderer.py"', '".github/workflows/publish.yml"'):
            self.assertIn(required_path, workflow)
        self.assertIn("if: github.event_name != 'push' &&", workflow)
        self.assertIn("python publisher.py", workflow)

    def test_legacy_visual_refresh_is_never_production_approved(self):
        import content_engine
        import json
        config = json.loads((Path(__file__).resolve().parents[1] /
                             "content/editorial_config.json").read_text(encoding="utf-8"))
        with (
            patch.object(content_engine, "DRY_RUN", False),
            patch.object(content_engine, "REGENERATE_POST_ID", "captapronto-2026-11-19-001"),
            patch.object(content_engine, "load_config", return_value=config),
            patch.object(content_engine, "load_json", side_effect=[
                {"posts": []}, {"sequence": 48, "history": []}, {"published": {}}
            ]),
            patch.object(content_engine, "save_json") as persist,
            patch.object(content_engine, "make_post") as legacy_renderer,
        ):
            self.assertEqual(content_engine.main(), 1)
            persist.assert_not_called()
            legacy_renderer.assert_not_called()

    def test_publisher_refuses_stale_automatic_window_but_manual_override_is_explicit(self):
        timestamp = datetime.fromisoformat("2026-11-19T08:30:00-03:00")
        day = timestamp.date()
        post = {"publish_at": timestamp.isoformat()}
        self.assertEqual(
            publisher.due_window_status(post, timestamp, day), "DUE"
        )
        self.assertEqual(
            publisher.due_window_status(
                post, datetime.fromisoformat("2026-11-19T09:29:00-03:00"), day
            ), "DUE"
        )
        self.assertEqual(
            publisher.due_window_status(
                post, datetime.fromisoformat("2026-11-19T11:30:00-03:00"), day
            ), "OVERDUE"
        )
        self.assertEqual(
            publisher.due_window_status(
                post, datetime.fromisoformat("2026-11-19T11:30:00-03:00"),
                day, publish_now=True
            ), "DUE"
        )
        self.assertEqual(
            publisher.due_window_status(post, timestamp, date(2026, 11, 20)),
            "OTHER_DAY",
        )

    def test_researched_slot_and_late_approval_catchup(self):
        cfg = {"cadence": {"time_policy": {
            "selected_for_date": "2026-11-19",
            "current_slot": "08:30",
            "candidate_windows": ["08:30", "11:30", "14:30", "18:30", "19:00", "20:30"],
            "fallback_slot": "19:00",
        }}}
        def local(hour):
            return datetime.fromisoformat("2026-11-19T" + hour + ":00-03:00")
        self.assertEqual(
            premium.approved_publish_at(cfg, "2026-11-19", now=local("08:10")),
            "2026-11-19T08:30:00-03:00",
        )
        self.assertEqual(
            premium.approved_publish_at(cfg, "2026-11-19", now=local("08:25")),
            "2026-11-19T11:30:00-03:00",
        )
        self.assertEqual(
            premium.approved_publish_at(cfg, "2026-11-19", now=local("14:35")),
            "2026-11-19T18:30:00-03:00",
        )
        self.assertEqual(
            premium.approved_publish_at(cfg, "2026-11-19", now=local("20:21")),
            "2026-11-19T20:30:00-03:00",
        )
        with self.assertRaisesRegex(ValueError, "TODAY_WINDOWS_EXHAUSTED"):
            premium.approved_publish_at(cfg, "2026-11-19", now=local("20:25"))
        # Historical/future date remains deterministic and does not use today's clock.
        self.assertEqual(
            premium.approved_publish_at(cfg, "2026-11-19", now=datetime.fromisoformat("2026-11-18T23:30:00-03:00")),
            "2026-11-19T08:30:00-03:00",
        )

    def test_open_day_skips_multiple_occupied_dates_and_respects_bound(self):
        first = date(2026, 11, 19)
        queue = {"posts": [{"id": "captapronto-2026-11-19-001"}]}
        published = {"published": {"captapronto-2026-11-20-001": {}}}
        self.assertEqual(next_available_day(first, queue, published), date(2026, 11, 21))
        full = {"posts": [
            {"id": f"captapronto-2026-11-{day:02d}-001"}
            for day in range(19, 24)
        ]}
        self.assertIsNone(next_available_day(first, full, {"published": {}}, horizon_days=5))

    def test_repair_uses_only_remote_verified_records(self):
        post_id = "captapronto-2026-11-19-001"
        queue = {"posts": [{"id": post_id, "editorial": {
            "sequence": 48, "topic_id": "parceria-corretor",
            "visual_fingerprint": "approved-art-sha256:abc",
        }}]}
        baseline = {"sequence": 48, "history": []}
        prepared_only = effective_editorial_state(baseline, queue, {"published": {}})
        self.assertEqual(prepared_only["sequence"], 48)
        self.assertEqual(prepared_only["history"], [])
        not_verified = effective_editorial_state(
            baseline, queue, {"published": {post_id: {"verified": False}}}
        )
        self.assertEqual(not_verified["sequence"], 48)
        recovered = effective_editorial_state(
            baseline, queue, {"published": {post_id: {"verified": True}}}
        )
        self.assertEqual(recovered["sequence"], 49)
        self.assertEqual(recovered["history"][-1]["id"], post_id)
        self.assertEqual(len(effective_editorial_state(
            recovered, queue, {"published": {post_id: {"verified": True}}}
        )["history"]), 1)
        self.assertEqual(baseline["history"], [])

    def test_new_single_post_stages_without_advancing_sequence_or_fake_drive_backup(self):
        batch = {
            "date": "2026-11-19",
            "post_id": "captapronto-2026-11-19-001",
            "batch_id": "CAPTAPRONTO-PREMIUM-2026-11-19-V1",
            "media_type": "IMAGE",
            "expected_sequence": 48,
            "caption": ("Registre somente o que você verificou.\n\n"
                        "Um fato é mais útil que uma suposição.\n\n"
                        "Conheça o CAPTAPRONTO. Link na bio ✅\n\n"
                        "#captaçãodeimóveis #metodocaptapronto"),
            "editorial": {"topic_id": "parceria-corretor", "layout_id": "material-macro",
                          "series_id": "duas-leituras", "pillar": "posicionamento",
                          "objective": "share", "blueprint_id": "individual-01",
                          "visual_family": "editorial"},
        }
        original = premium.load_json
        writes = {}

        def fixture(path, default):
            if path == premium.BATCH_PATH:
                return deepcopy(batch)
            if path == premium.QUEUE_PATH:
                return {"posts": []}
            if path == premium.PUBLISHED_PATH:
                return {"published": {}}
            if path == premium.INFLIGHT_PATH:
                return {"inflight": {}}
            if path == premium.REGISTRY_PATH:
                return {"items": []}
            if path == premium.EDITORIAL_PATH:
                return {"sequence": 48, "history": []}
            if path == premium.REFRESH_PATH:
                return {}
            return original(path, default)

        with (
            patch.object(premium, "DRY_RUN", False),
            patch.object(premium, "datetime") as clock,
            patch.object(premium, "batch_path_for_date", return_value=premium.BATCH_PATH),
            patch.object(premium, "load_json", side_effect=fixture),
            patch.object(premium, "validate_batch", return_value=[(Path("slide_01.jpg"), "a" * 64)]),
            patch.object(premium, "save_json", side_effect=lambda p, obj: writes.update({str(p): deepcopy(obj)})),
            patch("publisher.resolve_instagram_user", return_value=("ig-verified", "metodocaptapronto")),
            patch("scripts.stage_approved_carousel.assert_ig_numeric_binding"),
            patch("publisher.assert_no_existing_publication_today"),
            patch("carousel_renderer._upload", return_value="https://res.cloudinary.com/demo/approved.jpg"),
        ):
            clock.now.return_value = datetime.fromisoformat("2026-11-19T10:00:00-03:00")
            self.assertEqual(premium.stage(), 0)

        self.assertFalse(any(p.endswith("content/editorial_state.json") for p in writes))
        queue = next(v for p, v in writes.items() if p.endswith("content/queue.json"))
        post = queue["posts"][0]
        self.assertEqual(post["media_type"], "IMAGE")
        self.assertEqual(post["editorial"]["sequence"], 48)
        archive = next(v for p, v in writes.items() if p.endswith("/manifest.json"))
        self.assertEqual(archive["drive_sync_status"], "NOT_CONFIGURED")
        self.assertIsNone(archive["drive_backup_folder_id"])
        self.assertEqual(archive["status"], "PREPARED")
        self.assertNotIn("public_url", archive)

    def test_confirmed_publication_advances_sequence_and_keeps_audit_order(self):
        post_id = "captapronto-2026-11-19-001"
        post = {"id": post_id, "publish_at": "2026-11-19T19:00:00-03:00",
                "editorial": {"sequence": 48, "topic_id": "parceria-corretor",
                              "layout_id": "material-macro",
                              "visual_fingerprint": "approved-art-sha256:test"}}
        proof = {"id": "180000000000", "permalink": "https://www.instagram.com/p/mock/",
                 "username": "metodocaptapronto",
                 "timestamp": "2026-11-19T19:00:42-03:00"}
        saved = []
        def load_fixture(path, default):
            if path == publisher.EDITORIAL_STATE_PATH:
                return {"sequence": 48, "history": [{"id": "previous", "sequence": 47}]}
            if str(path).endswith("/manifest.json"):
                return {"post_id": post_id, "status": "PREPARED"}
            return deepcopy(default)
        with (
            patch.object(publisher, "save_json",
                         side_effect=lambda path, data: saved.append((path, deepcopy(data)))),
            patch.object(publisher, "load_json", side_effect=load_fixture),
            patch.dict(publisher.os.environ, {"GITHUB_OUTPUT": ""}),
        ):
            state = {"published": {}}
            inflight = {post_id: {"status": "VERIFY_PENDING"}}
            publisher.finalize_verified_publication(post, proof, state, inflight, "metodocaptapronto")

        saved_paths = [path for path, _ in saved]
        self.assertEqual(saved_paths[0], publisher.STATE_PATH)
        self.assertTrue(str(saved_paths[1]).endswith("/manifest.json"))
        self.assertEqual(saved_paths[2], publisher.EDITORIAL_STATE_PATH)
        editorial = saved[2][1]
        self.assertEqual(editorial["sequence"], 49)
        self.assertEqual(editorial["history"][-1]["topic_id"], "parceria-corretor")
        self.assertEqual(saved[-1][1]["inflight"], {})
        self.assertTrue(state["published"][post_id]["verified"])
