"""Safety regressions. Tests use mocks; no external provider calls or publishing."""
from __future__ import annotations

import unittest
from contextlib import contextmanager, ExitStack
from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

import content_engine
import publisher


class PublicationSafetyTests(unittest.TestCase):
    @contextmanager
    def publisher_env(self, queue, published=None, cycle=None):
        values = [
            {"posts": queue},
            {"published": published or {}},
            {"inflight": {}},
            cycle or {},
        ]
        with ExitStack() as stack:
            stack.enter_context(patch.object(publisher, "acquire_lock", return_value=99))
            stack.enter_context(patch.object(publisher, "release_lock"))
            stack.enter_context(patch.object(publisher, "load_json", side_effect=values))
            stack.enter_context(patch.object(publisher, "approved_assets", return_value={}))
            stack.enter_context(patch.object(publisher, "approved_media_registry", return_value={}))
            stack.enter_context(patch.object(publisher, "validate_queue"))
            stack.enter_context(patch.object(publisher, "save_json"))
            api_mock = stack.enter_context(patch.object(publisher, "api"))
            yield api_mock

    def test_live_replacement_preserves_ledger(self):
        with (
            patch.object(content_engine, "REGENERATE_POST_ID", "captapronto-2026-11-17-001"),
            patch.object(content_engine, "DRY_RUN", False),
            patch.object(content_engine, "load_config", return_value={}),
            patch.object(content_engine, "load_json", side_effect=[
                {"posts": []}, {"sequence": 47, "history": []},
                {"published": {"captapronto-2026-11-17-001": {"remote_id": "123"}}},
            ]),
            patch.object(content_engine, "save_json") as save_json,
        ):
            self.assertEqual(content_engine.main(), 1)
            save_json.assert_not_called()

    def test_remote_delete_is_blocked_before_provider_request(self):
        with (
            patch.object(publisher, "REPLACE_REMOTE_ID", "123456"),
            patch.object(publisher, "DRY_RUN", False),
            self.publisher_env([]) as api_mock,
        ):
            self.assertEqual(publisher.main(), 1)
            api_mock.assert_not_called()

    def test_duplicate_today_is_blocked(self):
        now_local = datetime.now(ZoneInfo("America/Sao_Paulo"))
        queue = [
            {"id": "A", "enabled": True, "publish_at": now_local.isoformat()},
            {"id": "B", "enabled": True, "publish_at": now_local.isoformat()},
        ]
        with (
            patch.object(publisher, "REPLACE_REMOTE_ID", ""),
            patch.object(publisher, "PUBLISH_NOW", True),
            patch.object(publisher, "DRY_RUN", False),
            self.publisher_env(queue) as api_mock,
        ):
            self.assertEqual(publisher.main(), 1)
            api_mock.assert_not_called()

    def test_force_run_cannot_backfill_yesterday(self):
        yesterday = datetime.now(ZoneInfo("America/Sao_Paulo")) - timedelta(days=1)
        queue = [{"id": "old", "enabled": True, "publish_at": yesterday.isoformat()}]
        with (
            patch.object(publisher, "REPLACE_REMOTE_ID", ""),
            patch.object(publisher, "PUBLISH_NOW", True),
            patch.object(publisher, "DRY_RUN", False),
            self.publisher_env(queue) as api_mock,
        ):
            self.assertEqual(publisher.main(), 0)
            api_mock.assert_not_called()

    def test_cycle_reset_old_remote_blocks_duplicate(self):
        now_local = datetime.now(ZoneInfo("America/Sao_Paulo"))
        queue = [{"id": "prev", "enabled": True, "publish_at": now_local.isoformat()}]
        cycle = {"publisher_state": {"last_published": {"post_id": "prev", "remote_id": "123"}}}
        with (
            patch.object(publisher, "REPLACE_REMOTE_ID", ""),
            patch.object(publisher, "PUBLISH_NOW", True),
            patch.object(publisher, "DRY_RUN", False),
            self.publisher_env(queue, cycle=cycle) as api_mock,
        ):
            self.assertEqual(publisher.main(), 1)
            api_mock.assert_not_called()

    def test_workflow_does_not_force_image_for_every_run(self):
        from pathlib import Path

        workflow = (Path(__file__).resolve().parents[1] / ".github" /
                    "workflows" / "publish.yml").read_text(encoding="utf-8")
        self.assertNotIn('REGENERATE_MEDIA_TYPE: "IMAGE"', workflow)
        self.assertIn("inputs.replacement_post_id && 'IMAGE' || ''", workflow)

    def test_remote_media_same_local_day_blocks_create(self):
        today = datetime.now(ZoneInfo("America/Sao_Paulo"))
        with patch.object(publisher, "api", return_value={
            "data": [{"id": "remote-123", "timestamp": today.isoformat(),
                      "permalink": "https://www.instagram.com/p/test/"}]
        }) as api_mock:
            with self.assertRaises(publisher.PublisherError):
                publisher.assert_no_existing_publication_today("ig-id", today.date(), {})
            self.assertEqual(api_mock.call_args.args[0], "GET")

    def test_ledger_same_local_day_blocks_without_api_request(self):
        today = datetime.now(ZoneInfo("America/Sao_Paulo"))
        ledger = {"another-id": {"published_at": today.isoformat(), "remote_id": "abc"}}
        with patch.object(publisher, "api") as api_mock:
            with self.assertRaises(publisher.PublisherError):
                publisher.assert_no_existing_publication_today("ig-id", today.date(), ledger)
            api_mock.assert_not_called()

    def test_empty_provider_media_allows_publish_precheck(self):
        today = datetime.now(ZoneInfo("America/Sao_Paulo"))
        with patch.object(publisher, "api", return_value={"data": []}) as api_mock:
            publisher.assert_no_existing_publication_today("ig-id", today.date(), {})
            api_mock.assert_called_once()

    def test_missing_provider_media_data_blocks_create(self):
        today = datetime.now(ZoneInfo("America/Sao_Paulo"))
        with patch.object(publisher, "api", return_value={}) as api_mock:
            with self.assertRaises(publisher.PublisherError):
                publisher.assert_no_existing_publication_today("ig-id", today.date(), {})
            api_mock.assert_called_once()

    def test_missing_publish_id_retains_inflight(self):
        inflight = {}
        post = {"id": "test", "image_url": "https://example.com/image.png",
                "caption": "Safe caption", "media_type": "IMAGE"}
        with (
            patch.object(publisher, "DRY_RUN", False),
            patch.object(publisher, "api", side_effect=[{"id": "container"}, {}]),
            patch.object(publisher, "wait_until_ready"),
            patch.object(publisher, "save_json"),
        ):
            with self.assertRaises(publisher.PublisherError):
                publisher.publish_post("ig-id", post, inflight)
            self.assertEqual(inflight["test"]["status"], "publishing")


if __name__ == "__main__":
    unittest.main()
