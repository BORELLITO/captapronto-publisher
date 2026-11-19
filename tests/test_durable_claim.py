"""Real local Git roundtrip + fail-closed Meta claim tests (never calls Meta)."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import publisher


POST_ID = "captapronto-2026-11-19-001"
CLAIM = {"status": "publishing", "container_id": "178000", "updated_at": "2026-11-19T10:00:00+00:00"}
GOOD_ENV = {
    "GITHUB_ACTIONS": "true",
    "GITHUB_REPOSITORY": "BORELLITO/captapronto-publisher",
    "GITHUB_REF": "refs/heads/main",
    "GITHUB_EVENT_NAME": "schedule",
}


def git(*args: str) -> str:
    result = subprocess.run(["git", *map(str, args)], check=True, capture_output=True, text=True)
    return result.stdout.strip()


class DurableMetaClaimTests(unittest.TestCase):

    def test_noncanonical_executor_is_rejected_without_git(self):
        with (
            patch.dict(os.environ, {**GOOD_ENV, "GITHUB_REF": "refs/heads/other"}),
            patch.object(publisher.subprocess, "run") as git_process,
        ):
            with self.assertRaisesRegex(publisher.PublisherError, "PUBLISH_CLAIM_NOT_DURABLE"):
                publisher.persist_publish_claim(POST_ID, {POST_ID: CLAIM})
            git_process.assert_not_called()

    def test_malformed_post_id_is_rejected(self):
        with (
            patch.dict(os.environ, GOOD_ENV),
            patch.object(publisher.subprocess, "run") as git_process,
        ):
            with self.assertRaisesRegex(publisher.PublisherError, "post ID inválido"):
                publisher.persist_publish_claim("invalid-id", {"invalid-id": CLAIM})
            git_process.assert_not_called()

    def test_actual_git_remote_contains_claim_before_external_post(self):
        with tempfile.TemporaryDirectory(prefix="cp-claim-") as directory:
            root = Path(directory)
            bare = root / "origin.git"
            work = root / "work"
            work.mkdir()
            git("init", "--bare", str(bare))
            git("init", "-b", "main", str(work))
            state_file = work / "state" / "publishing.json"
            state_file.parent.mkdir()
            state_file.write_text(json.dumps({"inflight": {}}, indent=2) + "\n", encoding="utf-8")
            git("-C", str(work), "add", "state/publishing.json")
            git("-C", str(work), "-c", "user.name=test", "-c", "user.email=test@example.org",
                "commit", "-m", "baseline")
            git("-C", str(work), "remote", "add", "origin", str(bare))
            git("-C", str(work), "push", "origin", "main")
            payload = {"inflight": {POST_ID: CLAIM}, "updated_at": CLAIM["updated_at"]}
            state_file.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            with (
                patch.dict(os.environ, GOOD_ENV),
                patch.object(publisher, "ROOT", work),
                patch.object(publisher, "INFLIGHT_PATH", state_file),
            ):
                publisher.persist_publish_claim(POST_ID, {POST_ID: dict(CLAIM)})
            remote_bytes = git("--git-dir", str(bare), "show", "main:state/publishing.json")
            self.assertEqual(json.loads(remote_bytes), payload)
            self.assertEqual(
                git("-C", str(work), "rev-parse", "HEAD"),
                git("--git-dir", str(bare), "rev-parse", "refs/heads/main"),
            )

    def test_failed_push_blocks_claim_and_cannot_acknowledge_publish(self):
        with tempfile.TemporaryDirectory(prefix="cp-claim-failed-") as directory:
            state_file = Path(directory) / "state" / "publishing.json"
            state_file.parent.mkdir()
            state_file.write_text(json.dumps({"inflight": {POST_ID: CLAIM}}), encoding="utf-8")
            local_sha = "a" * 40
            fake = [
                subprocess.CompletedProcess([], 0, stdout=""),
                subprocess.CompletedProcess([], 0, stdout=local_sha + "\n"),
                subprocess.CalledProcessError(1, ["git", "push"]),
            ]
            with (
                patch.dict(os.environ, GOOD_ENV),
                patch.object(publisher, "ROOT", Path(directory)),
                patch.object(publisher, "INFLIGHT_PATH", state_file),
                patch.object(publisher.subprocess, "run", side_effect=fake) as git_process,
            ):
                with self.assertRaisesRegex(publisher.PublisherError, "Git remoto"):
                    publisher.persist_publish_claim(POST_ID, {POST_ID: dict(CLAIM)})
                self.assertEqual(git_process.call_count, 3)

    def test_wrong_remote_sha_blocks_claim(self):
        with tempfile.TemporaryDirectory(prefix="cp-claim-sha-") as directory:
            state_file = Path(directory) / "state" / "publishing.json"
            state_file.parent.mkdir()
            state_file.write_text(json.dumps({"inflight": {POST_ID: CLAIM}}), encoding="utf-8")
            fake = [
                subprocess.CompletedProcess([], 0, stdout=""),
                subprocess.CompletedProcess([], 0, stdout="a" * 40 + "\n"),
                subprocess.CompletedProcess([], 0, stdout=""),
                subprocess.CompletedProcess([], 0, stdout="b" * 40 + "\trefs/heads/main\n"),
            ]
            with (
                patch.dict(os.environ, GOOD_ENV),
                patch.object(publisher, "ROOT", Path(directory)),
                patch.object(publisher, "INFLIGHT_PATH", state_file),
                patch.object(publisher.subprocess, "run", side_effect=fake),
            ):
                with self.assertRaisesRegex(publisher.PublisherError, "SHA do marcador remoto divergente"):
                    publisher.persist_publish_claim(POST_ID, {POST_ID: dict(CLAIM)})

    def test_image_media_publish_is_after_durable_claim(self):
        calls = []
        post = {
            "id": POST_ID, "media_type": "IMAGE",
            "image_url": "https://example.com/test.jpg", "caption": "Teste.",
        }

        def fake_api(method, path, **kwargs):
            if path.endswith("/media_publish"):
                calls.append("media_publish")
                return {"id": "180000001"}
            calls.append("container")
            return {"id": "179000001"}

        def claimed(post_id, inflight):
            self.assertEqual(post_id, POST_ID)
            self.assertEqual(inflight[POST_ID]["status"], "publishing")
            calls.append("claim")

        with (
            patch.object(publisher, "DRY_RUN", False),
            patch.object(publisher, "api", side_effect=fake_api),
            patch.object(publisher, "wait_until_ready"),
            patch.object(publisher, "save_json"),
            patch.object(publisher, "persist_publish_claim", side_effect=claimed),
        ):
            self.assertEqual(publisher.publish_post("ig-id", post, {}), "180000001")
        self.assertEqual(calls, ["container", "claim", "media_publish"])

    def test_carousel_media_publish_is_after_durable_claim(self):
        calls = []
        post = {
            "id": POST_ID, "media_type": "CAROUSEL",
            "media_items": [
                "https://example.com/1.jpg", "https://example.com/2.jpg",
            ],
            "caption": "Teste.",
        }
        containers = iter(["child1", "child2", "parent1"])

        def fake_api(method, path, **kwargs):
            if path.endswith("/media_publish"):
                calls.append("media_publish")
                return {"id": "180000002"}
            calls.append("container")
            return {"id": next(containers)}

        def claimed(post_id, inflight):
            self.assertEqual(post_id, POST_ID)
            self.assertEqual(inflight[POST_ID]["status"], "publishing")
            calls.append("claim")

        with (
            patch.object(publisher, "api", side_effect=fake_api),
            patch.object(publisher, "wait_until_ready"),
            patch.object(publisher, "save_json"),
            patch.object(publisher, "persist_publish_claim", side_effect=claimed),
        ):
            self.assertEqual(publisher.publish_carousel("ig-id", post, {}), "180000002")
        self.assertEqual(calls, ["container", "container", "container", "claim", "media_publish"])


if __name__ == "__main__":
    unittest.main()
