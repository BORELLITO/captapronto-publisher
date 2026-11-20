"""MASTER V2 P0 fail-closed receipt/state regression tests. Offline, no Meta I/O."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import publisher


class MasterV2RemoteReceiptTests(unittest.TestCase):
    def test_missing_ledger_or_inflight_can_never_default_to_empty(self):
        with tempfile.TemporaryDirectory(prefix="captapronto-p0-state-") as tmp:
            ledger, inflight = Path(tmp) / "published.json", Path(tmp) / "publishing.json"
            with (patch.object(publisher, "STATE_PATH", ledger),
                  patch.object(publisher, "INFLIGHT_PATH", inflight)):
                with self.assertRaisesRegex(publisher.PublisherError, "PUBLISHED_LEDGER_MISSING"):
                    publisher.assert_authoritative_state_present()
                ledger.write_text(json.dumps({"published": {}}), encoding="utf-8")
                with self.assertRaisesRegex(publisher.PublisherError, "INFLIGHT_RECOVERY_MISSING"):
                    publisher.assert_authoritative_state_present()
                inflight.write_text(json.dumps({"inflight": {}}), encoding="utf-8")
                publisher.assert_authoritative_state_present()

    def test_incomplete_or_wrong_meta_receipt_does_not_confirm_publication(self):
        baseline = {
            "id": "18155161003555138",
            "permalink": "https://www.instagram.com/p/Df5HVD-GpQm/",
            "username": "metodocaptapronto",
            "timestamp": "2026-11-18T18:08:48+0000",
        }
        malformed = [
            {"username": None},
            {"username": ""},
            {"username": "anotheraccount"},
            {"timestamp": None},
            {"timestamp": ""},
            {"timestamp": "not-a-time"},
            {"timestamp": "2026-11-18T18:08:48"},
            {"permalink": ""},
            {"id": "different-id"},
        ]
        for edit in malformed:
            with self.subTest(edit=edit):
                response = {**baseline, **edit}
                with (patch.object(publisher, "api", return_value=response) as api,
                      patch.object(publisher.time, "sleep")):
                    with self.assertRaisesRegex(publisher.PublisherError, "VERIFY_PENDING"):
                        publisher.verify_public_permalink(
                            baseline["id"], "metodocaptapronto"
                        )
                    self.assertEqual(api.call_count, 4)
                    self.assertTrue(all(call.args[0] == "GET" for call in api.call_args_list))

    def test_complete_remote_receipt_readback_is_still_accepted(self):
        response = {
            "id": "18155161003555138",
            "permalink": "https://www.instagram.com/p/Df5HVD-GpQm/",
            "username": "metodocaptapronto",
            "timestamp": "2026-11-18T18:08:48+0000",
        }
        with patch.object(publisher, "api", return_value=response) as api:
            self.assertEqual(
                publisher.verify_public_permalink(
                    response["id"], "metodocaptapronto"
                ), response,
            )
        api.assert_called_once()
        self.assertEqual(api.call_args.args[0], "GET")

    def test_finalizer_rejects_unverified_remote_data_before_ledger_write(self):
        post = {"id": "captapronto-2026-11-20-001",
                "publish_at": "2026-11-20T19:00:00-03:00"}
        baseline = {
            "id": "18155161003555138",
            "permalink": "https://www.instagram.com/p/Df5HVD-GpQm/",
            "username": "metodocaptapronto",
            "timestamp": "2026-11-18T18:08:48+0000",
        }
        for edit in ({"username": ""}, {"username": "wrongaccount"},
                     {"timestamp": ""}, {"timestamp": None},
                     {"permalink": "https://example.com/anywhere"}):
            with self.subTest(edit=edit):
                ledger, inflight = {"published": {}}, {}
                with patch.object(publisher, "save_json") as save_json:
                    with self.assertRaises(publisher.PublisherError):
                        publisher.finalize_verified_publication(
                            post, {**baseline, **edit}, ledger, inflight,
                            "metodocaptapronto",
                        )
                    save_json.assert_not_called()
                    self.assertEqual(ledger["published"], {})
                    self.assertEqual(inflight, {})

    def test_publisher_main_must_stop_before_queue_or_meta_if_state_missing(self):
        with (patch.object(publisher, "DRY_RUN", False),
              patch.object(publisher, "acquire_lock", return_value=41),
              patch.object(publisher, "release_lock") as unlock,
              patch.object(publisher, "assert_authoritative_state_present",
                           side_effect=publisher.PublisherError("PUBLISH_HOLD: missing")),
              patch.object(publisher, "load_json") as state_load,
              patch.object(publisher, "api") as meta):
            self.assertEqual(publisher.main(), 1)
            unlock.assert_called_once_with(41)
            state_load.assert_not_called()
            meta.assert_not_called()


if __name__ == "__main__":
    unittest.main()
