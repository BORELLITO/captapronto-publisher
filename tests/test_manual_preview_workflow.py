"""Security contract for manual preview dispatch in the only CAPTAPRONTO workflow.

Prevent a preview-only GitHub Actions dispatch from invoking Meta, Cloudinary,
production staging, replacing a post, or using publish-job secrets.
"""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/publish.yml"


def split_manual_block(contents: str) -> str:
    start = contents.index("  preview_manual:\n")
    end = contents.index("  verify_pr:\n", start)
    return contents[start:end]


def split_scheduled_block(contents: str) -> str:
    start = contents.index("  scheduled_candidate:\n")
    end = contents.index("  verify_pr:\n", start)
    return contents[start:end]


class ManualPreviewWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = WORKFLOW.read_text(encoding="utf-8")

    def test_explicit_opt_in_and_no_publisher_on_manual_preview(self):
        self.assertIn('      prepare_review_preview:\n', self.text)
        self.assertIn('        default: false\n        type: boolean\n', self.text)
        self.assertIn(
            "    if: >-\n      ${{ (github.event_name == 'workflow_dispatch' && inputs.prepare_review_preview == true) || (github.event_name == 'push' && github.ref == 'refs/heads/main' && startsWith(github.event.head_commit.message, 'chore(creative): kickoff review candidate [no-post]')) }}",
            split_manual_block(self.text),
        )
        self.assertIn(
            "  publish:\n"
            "    # The one-time no-post kickoff never loads any production Meta credential.\n"
            "    if: >-\n"
            "      ${{ github.event_name != 'pull_request' && !(github.event_name == 'workflow_dispatch' && inputs.prepare_review_preview == true) && !(github.event_name == 'push' && startsWith(github.event.head_commit.message, 'chore(creative): kickoff review candidate [no-post]')) }}",
            self.text,
        )

    def test_one_time_auto_kickoff_is_main_only_and_cannot_run_meta_publisher(self):
        block = split_manual_block(self.text)
        self.assertIn("github.event_name == 'push' && github.ref == 'refs/heads/main'", block)
        self.assertIn(
            "startsWith(github.event.head_commit.message, 'chore(creative): kickoff review candidate [no-post]')", block
        )
        # No-post push skips the entire production job, including credential loading.
        publisher = self.text[self.text.index("  publish:\n"):]
        self.assertIn("!(github.event_name == 'push' && startsWith(", publisher)
        self.assertIn("chore(creative): kickoff review candidate [no-post]", publisher)
        self.assertIn("github.event_name != 'push'", publisher)

    def test_isolated_job_has_read_only_permissions_and_no_meta_secrets(self):
        block = split_manual_block(self.text)
        self.assertIn("    permissions:\n      contents: read\n", block)
        self.assertIn("python motor_guard.py", block)
        self.assertIn("python scripts/daily_creative_preview.py --check", block)
        self.assertIn("python scripts/daily_creative_preview.py --days-ahead 1", block)
        self.assertIn("retention-days: 30", block)
        self.assertIn("if-no-files-found: warn", block)
        for dangerous in (
            "META_ACCESS_TOKEN", "CLOUDINARY", "CAPTAPRONTO_VISUAL_RELEASE_HMAC_KEY",
            "publisher.py", "stage_approved_carousel.py", "content/approved_batches",
            "git push", "workflow_dispatch' && inputs.dry_run == 'false'",
        ):
            with self.subTest(dangerous=dangerous):
                self.assertNotIn(dangerous, block)

    def test_existing_schedule_and_safe_dry_run_stay_intact(self):
        # Publishing cadence is NOT changed: the same seven cron windows remain.
        for cron in ("10 11", "30 11", "30 14", "30 17", "30 21", "0 22", "30 23"):
            with self.subTest(cron=cron):
                self.assertIn(f'    - cron: "{cron} * * *"', self.text)
        self.assertEqual(self.text.count("    - cron: "), 7)
        self.assertIn("      dry_run:\n", self.text)
        self.assertIn('        default: "true"\n', self.text)
        self.assertIn("        path: reports/daily_creative_preview/", split_manual_block(self.text))

    def test_scheduled_candidate_is_isolated_gated_and_cannot_publish(self):
        block = split_scheduled_block(self.text)
        self.assertIn("if: ${{ github.event_name == 'schedule' }}", block)
        self.assertIn("    permissions:\n      contents: read\n      actions: read\n", block)
        # Any scheduled run may attempt it, never a single exact cron expression.
        self.assertNotIn("github.event.schedule", block)
        self.assertIn("python scripts/daily_candidate_gate.py", block)
        self.assertIn("python scripts/daily_creative_preview.py --days-ahead 1", block)
        self.assertIn('CAPTAPRONTO_REQUIRE_CANDIDATE_MEMORY: "1"', block)
        self.assertNotIn("CAPTAPRONTO_REPLAY_HELD_SAME_DAY", block)
        for dangerous in (
            "META_ACCESS_TOKEN", "CLOUDINARY", "CAPTAPRONTO_VISUAL_RELEASE_HMAC_KEY",
            "publisher.py", "stage_approved_carousel.py", "auto_premium.py",
            "content/approved_batches", "git push", "persist_runtime_state",
            "contents: write",
        ):
            with self.subTest(dangerous=dangerous):
                self.assertNotIn(dangerous, block)

    def test_gate_precedes_install_and_every_later_step_depends_on_it(self):
        block = split_scheduled_block(self.text)
        steps = block.split("      - name: ")[1:]
        names = [step.splitlines()[0] for step in steps]
        gate_index = next(i for i, step in enumerate(steps) if "id: gate" in step)
        self.assertEqual(names[gate_index], "Decidir se a candidata de hoje j\u00e1 foi preparada")
        for step in steps[gate_index + 1:]:
            with self.subTest(step=step.splitlines()[0]):
                self.assertIn("steps.gate.outputs.run_candidate == 'true'", step)
        # Dependencies are installed only after the gate said an attempt is needed.
        install = next(step for step in steps if "pip install" in step)
        self.assertGreater(steps.index(install), gate_index)

    def test_credentialed_publish_job_no_longer_generates_candidates(self):
        publisher = self.text[self.text.index("  publish:\n"):]
        self.assertNotIn("daily_creative_preview", publisher)
        self.assertNotIn("captapronto-candidate-", publisher)
        self.assertNotIn("github.event.schedule ==", publisher)

if __name__ == "__main__":
    unittest.main()
