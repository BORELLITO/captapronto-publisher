"""Once-per-day gate for the scheduled no-Meta candidate job."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from scripts import candidate_memory, daily_candidate_gate as gate

TZ = ZoneInfo("America/Sao_Paulo")
NOW = datetime(2026, 11, 20, 9, 0, tzinfo=TZ)


def row(name="captapronto-candidate-1", created="2026-11-20T11:30:00Z", expired=False):
    return {"name": name, "created_at": created, "expired": expired}


class GateDecisionTests(unittest.TestCase):
    def test_prefixes_match_candidate_memory(self):
        self.assertEqual(gate.NAME_PREFIXES, candidate_memory.NAME_PREFIXES)

    def test_allows_first_attempt_of_the_day(self):
        run, reason = gate.decide(lambda: [row(created="2026-11-19T11:30:00Z")], NOW)
        self.assertTrue(run)
        self.assertEqual(reason, "NOT_YET_PREPARED_2026-11-20")

    def test_skips_when_candidate_or_manual_preview_exists_today(self):
        for name in ("captapronto-candidate-9", "captapronto-preview-privada-9"):
            with self.subTest(name=name):
                run, reason = gate.decide(lambda n=name: [row(name=n)], NOW)
                self.assertFalse(run)
                self.assertEqual(reason, "ALREADY_PREPARED_2026-11-20")

    def test_uses_sao_paulo_day_not_utc_day(self):
        # 02:30Z on 21/11 is 23:30 BRT on 20/11, still "today" for a 20/11 run.
        self.assertTrue(gate.prepared_today([row(created="2026-11-21T02:30:00Z")], date(2026, 11, 20)))
        # 03:10Z on 20/11 is 00:10 BRT on 20/11; not 19/11.
        self.assertFalse(gate.prepared_today([row(created="2026-11-20T02:59:00Z")], date(2026, 11, 20)))

    def test_ignores_expired_foreign_and_malformed_rows(self):
        rows = [row(expired=True), row(name="captapronto-meta-receipt-readonly-3"),
                row(name="other"), row(created="not-a-date"), "junk", {"name": None}]
        self.assertFalse(gate.prepared_today(rows, date(2026, 11, 20)))

    def test_index_failure_allows_one_attempt_but_never_publishes(self):
        def boom():
            raise gate.GateIndexError("GITHUB_INDEX_HTTP_503")
        run, reason = gate.decide(boom, NOW)
        self.assertTrue(run)
        self.assertTrue(reason.startswith("GATE_INDEX_UNAVAILABLE_ATTEMPT_ALLOWED"))


class GateIndexTests(unittest.TestCase):
    def test_rejects_foreign_host_before_any_request(self):
        with self.assertRaises(gate.GateIndexError):
            gate._request("https://example.com/repos/x/actions/artifacts", "token")
        with self.assertRaises(gate.GateIndexError):
            gate._request("http://api.github.com/repos/x/actions/artifacts", "token")

    def test_fetch_index_paginates_only_when_a_page_is_full(self):
        calls = []

        def requester(url, token):
            calls.append(url)
            return json.dumps({"artifacts": [row()] * (100 if len(calls) == 1 else 3)}).encode()

        rows = gate._fetch_index("t", gate.REPOSITORY, requester)
        self.assertEqual(len(rows), 103)
        self.assertEqual(len(calls), 2)
        calls.clear()
        gate._fetch_index("t", gate.REPOSITORY, lambda u, t: (calls.append(u), b'{"artifacts": []}')[1])
        self.assertEqual(len(calls), 1)

    def test_invalid_index_is_a_gate_error(self):
        with self.assertRaises(gate.GateIndexError):
            gate._fetch_index("t", gate.REPOSITORY, lambda u, t: b"not json")
        with self.assertRaises(gate.GateIndexError):
            gate._fetch_index("t", gate.REPOSITORY, lambda u, t: b'{"artifacts": null}')


class GateMainTests(unittest.TestCase):
    def run_main(self, env):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            with patch.dict(os.environ, {**env, "GITHUB_OUTPUT": str(out)}, clear=False):
                self.assertEqual(gate.main(), 0)
            return out.read_text()

    def test_missing_token_or_wrong_repo_allows_attempt_without_network(self):
        with patch.object(gate, "_request", side_effect=AssertionError("no network")):
            self.assertEqual(self.run_main({"GITHUB_TOKEN": "", "GITHUB_REPOSITORY": gate.REPOSITORY}),
                             "run_candidate=true\n")
            self.assertEqual(self.run_main({"GITHUB_TOKEN": "t", "GITHUB_REPOSITORY": "someone/else"}),
                             "run_candidate=true\n")

    def test_main_writes_false_when_today_is_done(self):
        today = datetime.now(TZ).astimezone(ZoneInfo("UTC")).isoformat().replace("+00:00", "Z")
        payload = json.dumps({"artifacts": [row(created=today)]}).encode()
        with patch.object(gate, "_request", return_value=payload):
            out = self.run_main({"GITHUB_TOKEN": "t", "GITHUB_REPOSITORY": gate.REPOSITORY})
        self.assertEqual(out, "run_candidate=false\n")

    def test_gate_cannot_publish_or_touch_state(self):
        text = Path(gate.__file__).read_text(encoding="utf-8")
        for forbidden in ("META_", "CLOUDINARY", "approved_batches", "queue.json",
                          "published.json", "HMAC", "subprocess", "publisher.py"):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)


if __name__ == "__main__":
    unittest.main()
