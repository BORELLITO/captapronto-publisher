"""Regression tests for the independent, non-publishing agent preflight."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("agent_stack_probe", ROOT / "integrations/agent_stack_probe.py")
probe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe)


class AgentStackProbeTests(unittest.TestCase):
    def test_repo_declares_plugins_and_skill_without_enabling_publication(self):
        state = probe.report(ROOT)
        self.assertEqual(state["mode"], "READ_ONLY")
        self.assertTrue(state["repo_skill_present"])
        self.assertTrue(all(state["claude_plugins_declared_not_runtime_verified"].values()))
        self.assertIs(state["publisher_enabled_by_this_tool"], False)
        self.assertIs(state["external_network_used"], False)

    def test_url_requires_https_off_localhost(self):
        self.assertEqual(probe.n8n_health_url("https://example.com"), "https://example.com/healthz")
        self.assertEqual(probe.n8n_health_url("http://localhost:5678"), "http://localhost:5678/healthz")
        for bad in ("http://example.com", "https://user:password@example.com",
                    "https://example.com/path", "https://example.com?token=secret",
                    "file:///etc/passwd", ""):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    probe.n8n_health_url(bad)

    def test_report_with_empty_optional_tools_does_not_start_anything(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / ".claude").mkdir()
            (root / ".agents/skills/safe-repo-change").mkdir(parents=True)
            (root / ".agents/skills/safe-repo-change/SKILL.md").write_text("ok")
            (root / ".claude/settings.json").write_text(
                json.dumps({"enabledPlugins": {
                    "superpowers@claude-plugins-official": True,
                    "example-skills@anthropic-agent-skills": True}}))
            state = probe.report(root)
            self.assertTrue(state["repo_skill_present"])
            self.assertFalse(state["publisher_enabled_by_this_tool"])


if __name__ == "__main__":
    unittest.main()
