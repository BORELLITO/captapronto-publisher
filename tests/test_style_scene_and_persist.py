"""Reproduce GitHub scheduled-state races in local temporary Git repositories.

Never accesses actual CAPTAPRONTO remote or provider credentials.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.creative_style_lock import eligible_sources, load_style_lock

ROOT = Path(__file__).resolve().parents[1]
PERSIST = ROOT / "scripts/persist_runtime_state.sh"
RURAL_PAGE = "https://wordpress.org/photos/photo/873632438c/"


def src(code, title):
    return {
        "id": f"unique-source-{code}",
        "source_page": f"https://wordpress.org/photos/photo/{code:010d}/",
        "title": title,
        "provider": "WordPress Photo Directory",
        "license_name": "CC0",
    }


class SpecificSceneGateTests(unittest.TestCase):
    def test_exact_rural_actual_photo_from_successful_run_is_quarantined(self):
        lock = load_style_lock()
        self.assertIn(RURAL_PAGE, lock["_blocked_pages"])
        self.assertIn("ov-3c487eb8-6fb3-4fcb-bd36-5a8561cc903c",
                      lock["_blocked_ids"])
        with self.assertRaises(AssertionError):
            self.assertEqual(lock["diagnostic_source_quarantine"][-1]["status"],
                             "USER_REJECTED_VISUAL")
        rural = {
            **src(1, "Traditional Gurung house in the lap of high hill"),
            "source_page": RURAL_PAGE,
        }
        chosen = eligible_sources([rural], {"history": []}, lock,
                                  brief={"topic_id": "silencio-proprietario"})
        self.assertEqual(chosen, [])

    def test_rural_and_generic_houses_blocked_across_all_topics(self):
        lock = load_style_lock()
        forbidden = [
            src(1, "Traditional Gurung house in the lap of high hill"),
            src(2, "Modern country house and rural mountain view"),
            src(3, "Beautiful village house surrounded by green forest"),
            src(4, "Residential buildings panorama aerial cityscape"),
            src(5, "Historic heritage farmhouse property exterior"),
            src(6, "A house with a roof"),
            src(7, "An office notebook with handwritten text"),
            src(8, "Contemporary architecture in mountain village"),
        ]
        for topic in ("silencio-proprietario", "promessa-preco", "parceria-corretor"):
            with self.subTest(topic=topic):
                self.assertEqual(
                    eligible_sources(forbidden, {"history": []}, lock,
                                     brief={"topic_id": topic}), []
                )

    def test_actual_wemindji_street_from_run_44606638682_is_diagnostic_veto(self):
        lock = load_style_lock()
        page = "https://commons.wikimedia.org/wiki/File:Wemindji,_residential_street_2.jpg"
        self.assertIn(page, lock["_blocked_pages"])
        self.assertIn("22a62feda923bba5a913562e1bf8d18ef3a13801",
                      lock["_blocked_ids"])
        evidence = [row for row in lock["diagnostic_source_quarantine"]
                    if row["source_page"] == page]
        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0]["status"], "ASSISTANT_VISUAL_DIAGNOSTIC_ONLY")
        candidate = {**src(111, "Wemindji residential street 2.jpg"),
                     "source_page": page}
        self.assertEqual(eligible_sources([candidate], {"history": []}, lock,
                                         brief={"topic_id": "caderno-desorganizado"}), [])

    def test_topic_story_alignment_rejects_residential_street_for_note_taking(self):
        lock = load_style_lock()
        choices = [
            src(121, "Residential street near building entrance"),
            src(122, "Modern residential facade with trees"),
            src(123, "Notebook and pen on a wooden desk"),
            src(124, "Copper pen lying on a notebook in focus, the rest blurry."),
        ]
        kept = eligible_sources(choices, {"history": []}, lock,
                                brief={"topic_id": "caderno-desorganizado"})
        self.assertEqual([x["id"] for x in kept],
                         ["unique-source-123", "unique-source-124"])
        # A different subject may legitimately use the residential street,
        # but no topic/meta label alone grants production release.
        street = eligible_sources([choices[0]], {"history": []}, lock,
                                  brief={"topic_id": "observacao-e-fato"})
        self.assertEqual(len(street), 1)

    def test_topic_price_requires_property_scene_and_listening_requires_meeting(self):
        lock = load_style_lock()
        scenes = [
            src(131, "Professional meeting around office desk"),
            src(132, "Modern residential facade with trees"),
            src(133, "Client meeting at modern workplace"),
        ]
        price = eligible_sources(scenes, {"history": []}, lock,
                                 brief={"topic_id": "promessa-preco"})
        listening = eligible_sources(scenes, {"history": []}, lock,
                                     brief={"topic_id": "silencio-proprietario"})
        self.assertEqual([x["id"] for x in price], ["unique-source-132"])
        self.assertEqual([x["id"] for x in listening],
                         ["unique-source-131", "unique-source-133"])

    def test_specific_professional_scenes_allowed_but_not_human_approved(self):
        lock = load_style_lock()
        good = [
            src(101, "Modern residential facade with trees"),
            src(102, "Professional meeting around office desk"),
            src(103, "Contemporary architecture and real estate office entrance"),
            src(104, "Client meeting at modern workplace"),
            src(105, "Residential street near building entrance"),
        ]
        allowed = eligible_sources(good, {"history": []}, lock,
                                   brief={"topic_id": "observacao-e-fato"})
        self.assertEqual(len(allowed), 5)
        self.assertEqual(lock["approved_reference"]["approved_unit_count"], 1)
        self.assertFalse(any(x.get("HUMAN_APPROVED") for x in allowed))


@unittest.skipUnless(shutil.which("git") and shutil.which("bash"),
                     "Git and Bash are required for local state persistence checks")
class PersistStateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="cp-state-race-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.remote = self.base / "remote.git"
        self.writer = self.base / "writer"
        self.worker = self.base / "worker"
        self.cmd(["git", "init", "--bare", str(self.remote)])
        self.cmd(["git", "clone", str(self.remote), str(self.writer)])
        self.seed = self.writer
        self.cmd(["git", "config", "user.name", "Fixture"], cwd=self.writer)
        self.cmd(["git", "config", "user.email", "fixture@example.invalid"], cwd=self.writer)
        for subdir in ("content", "state", "archive", "docs"):
            (self.writer / subdir).mkdir()
        (self.writer / "state/published.json").write_text('{"published":{}}\n')
        (self.writer / "content/queue.json").write_text('{"posts":[]}\n')
        (self.writer / "archive/README.md").write_text("Archive placeholder\n")
        (self.writer / "docs/guide.md").write_text("Initial guide\n")
        self.cmd(["git", "add", "."], cwd=self.writer)
        self.cmd(["git", "commit", "-m", "fixture initial"], cwd=self.writer)
        self.cmd(["git", "branch", "-M", "main"], cwd=self.writer)
        self.cmd(["git", "push", "-u", "origin", "main"], cwd=self.writer)
        self.cmd(["git", "symbolic-ref", "HEAD", "refs/heads/main"], cwd=self.remote)
        self.cmd(["git", "clone", "-b", "main", str(self.remote), str(self.worker)])
        self.cmd(["git", "config", "user.name", "Fixture"], cwd=self.worker)
        self.cmd(["git", "config", "user.email", "fixture@example.invalid"], cwd=self.worker)

    @staticmethod
    def cmd(args, *, cwd=None, check=True):
        return subprocess.run(args, cwd=cwd, check=check, text=True,
                              capture_output=True, timeout=25)

    def script(self):
        return self.cmd(["bash", str(PERSIST)], cwd=self.worker, check=False)

    def test_noop_stale_checkout_skips_push_and_does_not_rewrite_remote(self):
        (self.writer / "docs/guide.md").write_text("Changed guide\n")
        self.cmd(["git", "commit", "-am", "advance remote"], cwd=self.writer)
        self.cmd(["git", "push"], cwd=self.writer)
        remote_before = self.cmd(["git", "rev-parse", "main"], cwd=self.remote).stdout.strip()
        result = self.script()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("CAPTAPRONTO_STATE_NO_CHANGES", result.stdout)
        remote_after = self.cmd(["git", "rev-parse", "main"], cwd=self.remote).stdout.strip()
        self.assertEqual(remote_before, remote_after)

    def test_nonconflicting_remote_commit_is_rebased_then_state_fast_forwarded(self):
        (self.writer / "docs/guide.md").write_text("Updated guide\n")
        self.cmd(["git", "commit", "-am", "docs merged by another writer"], cwd=self.writer)
        self.cmd(["git", "push"], cwd=self.writer)
        (self.worker / "state/published.json").write_text('{"published":{"fixture":1}}\n')
        result = self.script()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("CAPTAPRONTO_STATE_PUSH_CONFIRMED", result.stdout)
        self.cmd(["git", "pull", "--ff-only"], cwd=self.writer)
        self.assertEqual((self.writer / "docs/guide.md").read_text(), "Updated guide\n")
        self.assertIn('"fixture":1', (self.writer / "state/published.json").read_text())

    def test_conflicting_remote_state_never_force_pushed(self):
        (self.writer / "state/published.json").write_text('{"published":{"remote":1}}\n')
        self.cmd(["git", "commit", "-am", "remote concurrent state"], cwd=self.writer)
        self.cmd(["git", "push"], cwd=self.writer)
        remote_before = self.cmd(["git", "rev-parse", "main"], cwd=self.remote).stdout.strip()
        (self.worker / "state/published.json").write_text('{"published":{"worker":1}}\n')
        result = self.script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CAPTAPRONTO_STATE_CONFLICT", result.stderr)
        remote_after = self.cmd(["git", "rev-parse", "main"], cwd=self.remote).stdout.strip()
        self.assertEqual(remote_before, remote_after)

    def test_workflow_calls_safe_script_and_does_not_use_unconditional_git_push(self):
        data = (ROOT / ".github/workflows/publish.yml").read_text()
        self.assertIn(
            "      - name: Salvar fila e estados\n"
            "        if: always() && env.DRY_RUN != 'true'\n"
            "        run: bash scripts/persist_runtime_state.sh",
            data,
        )
        code = PERSIST.read_text()
        self.assertIn("git diff --cached --quiet", code)
        self.assertIn("git fetch --no-tags origin main", code)
        self.assertIn("git rebase --no-autostash origin/main", code)
        self.assertIn("git push origin HEAD:refs/heads/main", code)
        self.assertNotIn("push --force", code)
        self.assertNotIn("--force-with-lease", code)


if __name__ == "__main__":
    unittest.main()
