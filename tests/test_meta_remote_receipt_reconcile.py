"""MASTER V2 historical Meta receipt: offline deterministic read-only safety tests."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.meta_remote_receipt_reconcile import (
    ACCOUNT, EXPECTED_PIN, POST_ID, ReceiptError, expected_receipt,
    load_canonical_evidence, reconcile, timestamp,
)

REMOTE_ID = "18155161003555138"
URL = "https://www.instagram.com/p/Df5HVD-GpQm/"
TIME = "2026-11-18T18:08:48+0000"


def fixture():
    ledger = {"published": {POST_ID: {
        "remote_id": REMOTE_ID, "published_at": TIME,
        "public_url": URL, "instagram_username": ACCOUNT, "verified": True,
    }}}
    batch = {
        "date": "2026-11-18", "post_id": POST_ID,
        "status": "HUMAN_APPROVED", "published": True,
        "account": "@" + ACCOUNT, "media_type": "CAROUSEL",
        "caption_count": 1, "published_remote_id": REMOTE_ID,
        "published_at": TIME, "public_url": URL,
        "slide_files": [
            {"git_blob_sha": f"{i:040x}"} for i in range(1, 7)
        ],
    }
    return ledger, batch, {"inflight": {}}


def api_fixture(*, remote_override=None, account_override=None, media_ok=True,
                account_ok=True):
    calls = []
    remote = {
        "id": REMOTE_ID, "username": ACCOUNT, "permalink": URL,
        "timestamp": "2026-11-18T15:08:48-03:00",
        "media_type": "CAROUSEL_ALBUM",
    }
    if remote_override:
        remote.update(remote_override)
    accounts = {"data": [
        {"name": "Método CaptaPronto",
         "instagram_business_account": {"id": EXPECTED_PIN, "username": ACCOUNT}}
    ]}
    if account_override is not None:
        accounts = account_override

    def fetch(path, params):
        calls.append((path, dict(params)))
        if path == "/me/accounts":
            return accounts, {"status": "OK" if account_ok else "UNAVAILABLE"}
        if path == "/" + REMOTE_ID:
            return remote, {"status": "OK" if media_ok else "HTTP_ERROR", "http_status": 404}
        raise AssertionError("Unexpected remote endpoint " + path)
    return fetch, calls


class HistoricalReceiptSafetyTests(unittest.TestCase):
    def test_valid_exact_receipt_two_gets_but_no_publication_or_ledger_mutation(self):
        ledger, batch, inflight = fixture()
        before = json.dumps([ledger, batch, inflight], sort_keys=True)
        fetch, calls = api_fixture()
        report = reconcile(ledger, batch, inflight, fetcher=fetch, pin=EXPECTED_PIN)
        self.assertEqual(report["status"], "REMOTE_RECEIPT_MATCH")
        self.assertTrue(report["numeric_target_verified"])
        self.assertTrue(report["remote_receipt_match"])
        self.assertEqual(report["observed_remote"]["media_type"], "CAROUSEL_ALBUM")
        self.assertEqual([path for path, _ in calls], ["/me/accounts", "/" + REMOTE_ID])
        self.assertEqual(calls[0][1]["fields"], "id,name,instagram_business_account{id,username}")
        self.assertNotIn("access_token", json.dumps(report))
        self.assertNotIn("POST", json.dumps(report))
        self.assertFalse(report["published_here"])
        self.assertFalse(report["ledger_mutated"])
        self.assertFalse(report["art_approved_by_this_check"])
        self.assertFalse(report["can_publish"])
        self.assertEqual(report["release_state"], "PUBLISH_HOLD")
        self.assertEqual(json.dumps([ledger, batch, inflight], sort_keys=True), before)

    def test_bad_or_missing_pin_blocks_all_remote_calls(self):
        for pin in ("", "17841450000000001", "anything"):
            with self.subTest(pin=pin):
                fetch, calls = api_fixture()
                report = reconcile(*fixture(), fetcher=fetch, pin=pin)
                self.assertEqual(report["status"], "REMOTE_UNKNOWN")
                self.assertEqual(report["reason"], "TARGET_IG_PIN_MISSING_OR_DIFFERENT")
                self.assertEqual(calls, [])

    def test_target_identity_must_be_unique_numeric_exact_and_token_linked(self):
        scenarios = [
            {"data": []},
            {"data": [{"instagram_business_account": {"id": "123", "username": ACCOUNT}}]},
            {"data": [
                {"instagram_business_account": {"id": EXPECTED_PIN, "username": ACCOUNT}},
                {"instagram_business_account": {"id": EXPECTED_PIN, "username": ACCOUNT}},
            ]},
            {"data": [{"instagram_business_account": {
                "id": EXPECTED_PIN, "username": "otheraccount"
            }}]},
        ]
        for accounts in scenarios:
            with self.subTest(accounts=accounts):
                fetch, calls = api_fixture(account_override=accounts)
                report = reconcile(*fixture(), fetcher=fetch, pin=EXPECTED_PIN)
                self.assertEqual(report["status"], "REMOTE_CONFLICT")
                self.assertEqual(report["reason"], "TARGET_IG_ID_MISMATCH_OR_NOT_UNIQUE")
                self.assertEqual(len(calls), 1)

    def test_unavailable_remote_is_never_mistaken_for_deleted_or_verified(self):
        for kwargs, expected_calls in (({"account_ok": False}, 1), ({"media_ok": False}, 2)):
            with self.subTest(kwargs=kwargs):
                fetch, calls = api_fixture(**kwargs)
                report = reconcile(*fixture(), fetcher=fetch, pin=EXPECTED_PIN)
                self.assertEqual(report["status"], "REMOTE_UNKNOWN")
                self.assertFalse(report["remote_receipt_match"])
                self.assertEqual(len(calls), expected_calls)
                self.assertNotIn("deleted", json.dumps(report).lower())

    def test_every_provider_receipt_field_requires_exact_match(self):
        mutations = [
            {"id": "180999999999"},
            {"username": ""},
            {"username": "someotheraccount"},
            {"permalink": ""},
            {"permalink": URL + "?tracking=1"},
            {"timestamp": "2026-11-18T18:08:49+00:00"},
            {"timestamp": "2026-11-18T18:08:48"},
            {"timestamp": "not-an-instant"},
            {"media_type": "IMAGE"},
        ]
        for edit in mutations:
            with self.subTest(edit=edit):
                fetch, calls = api_fixture(remote_override=edit)
                report = reconcile(*fixture(), fetcher=fetch, pin=EXPECTED_PIN)
                self.assertIn(report["status"], ("REMOTE_CONFLICT", "REMOTE_UNKNOWN"))
                self.assertFalse(report["remote_receipt_match"])
                self.assertFalse(report["can_publish"])
                self.assertEqual(len(calls), 2)

    def test_modified_local_ledger_batch_or_inflight_must_block_before_meta(self):
        mutations = [
            lambda l, b, i: l["published"].pop(POST_ID),
            lambda l, b, i: l["published"][POST_ID].update(verified=False),
            lambda l, b, i: l["published"][POST_ID].update(remote_id="99999999999"),
            lambda l, b, i: l["published"][POST_ID].update(instagram_username="another"),
            lambda l, b, i: l["published"][POST_ID].update(public_url="https://evil.test/a"),
            lambda l, b, i: l["published"][POST_ID].update(published_at="2026-11-18"),
            lambda l, b, i: b.update(account="@different"),
            lambda l, b, i: b.update(status="AUTO_QA_APPROVED"),
            lambda l, b, i: b.update(media_type="IMAGE"),
            lambda l, b, i: b.update(published=False),
            lambda l, b, i: b["slide_files"].pop(),
            lambda l, b, i: b["slide_files"][0].update(git_blob_sha="wrong"),
            lambda l, b, i: i["inflight"].update({POST_ID: {"status": "UNKNOWN_REMOTE_STATE"}}),
        ]
        for mutate in mutations:
            ledger, batch, inflight = fixture()
            mutate(ledger, batch, inflight)
            fetch, calls = api_fixture()
            report = reconcile(ledger, batch, inflight, fetcher=fetch, pin=EXPECTED_PIN)
            self.assertIn(report["status"], ("REMOTE_UNKNOWN", "REMOTE_CONFLICT"))
            self.assertEqual(calls, [])
            self.assertFalse(report["can_publish"])

    def test_missing_local_files_are_unknown_not_empty(self):
        with tempfile.TemporaryDirectory(prefix="cp-remote-receipt-") as name:
            root = Path(name)
            with self.assertRaisesRegex(ReceiptError, "LOCAL_EVIDENCE_ABSENT"):
                load_canonical_evidence(root)
            (root / "state").mkdir()
            (root / "state/published.json").write_text('{"published":{}}')
            (root / "state/publishing.json").write_text('{"inflight":{}}')
            (root / "content/approved_batches").mkdir(parents=True)
            (root / "content/approved_batches/2026-11-18.json").write_text("{not json")
            with self.assertRaisesRegex(ReceiptError, "LOCAL_EVIDENCE_ABSENT"):
                load_canonical_evidence(root)

    def test_timezone_normalization_is_strict(self):
        self.assertEqual(timestamp("2026-11-18T18:08:48+0000"),
                         timestamp("2026-11-18T15:08:48-03:00"))
        for item in ("", None, "2026-11-18T18:08:48", "invalid"):
            with self.assertRaises(ReceiptError):
                timestamp(item)

    def test_workflow_only_readonly_step_on_push_keeps_meta_publisher_disabled(self):
        path = Path(__file__).resolve().parents[1] / ".github/workflows/publish.yml"
        txt = path.read_text(encoding="utf-8")
        self.assertEqual(txt.count("python scripts/meta_remote_receipt_reconcile.py"), 1)
        self.assertIn("if: github.event_name == 'push'", txt)
        self.assertIn("python scripts/meta_preflight.py", txt)
        self.assertIn("github.event_name != 'push'", txt)
        self.assertIn("run: python publisher.py", txt)


if __name__ == "__main__":
    unittest.main()
