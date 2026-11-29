#!/usr/bin/env python3
"""Read-only optional integrations preflight; never starts a publisher or an agent."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
from pathlib import Path
import sys
from urllib import request
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]


def package_available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError, ModuleNotFoundError):
        return False


def report(root: Path = ROOT) -> dict:
    settings = json.loads((root / ".claude/settings.json").read_text(encoding="utf-8"))
    enabled = settings.get("enabledPlugins", {})
    return {
        "mode": "READ_ONLY",
        "claude_plugins_declared_not_runtime_verified": {
            "superpowers": enabled.get("superpowers@claude-plugins-official") is True,
            "anthropic_example_skills": enabled.get("example-skills@anthropic-agent-skills") is True,
        },
        "repo_skill_present": (root / ".agents/skills/safe-repo-change/SKILL.md").is_file(),
        "playwright_python_installed_not_browser_verified": package_available("playwright"),
        "browser_use_python_installed_not_model_verified": package_available("browser_use"),
        "n8n_url_configured_not_connection_verified": bool(os.environ.get("N8N_BASE_URL")),
        "publisher_enabled_by_this_tool": False,
        "external_network_used": False,
    }


def n8n_health_url(base: str) -> str:
    parsed = urlsplit(base)
    host = parsed.hostname
    if not host or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("invalid n8n URL")
    if parsed.scheme != "https" and not (
        parsed.scheme == "http" and host in ("localhost", "127.0.0.1", "::1")
    ):
        raise ValueError("n8n requires https, except loopback")
    if parsed.path not in ("", "/"):
        raise ValueError("n8n base URL must not contain a path")
    return urlunsplit((parsed.scheme, parsed.netloc, "/healthz", "", ""))


def check_n8n_health() -> dict:
    base = os.environ.get("N8N_BASE_URL", "")
    url = n8n_health_url(base)
    class NoRedirect(request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    opener = request.build_opener(NoRedirect)
    with opener.open(request.Request(url, method="GET"), timeout=5) as response:
        return {"n8n_health_http_status": response.status, "healthy": response.status == 200, "external_network_used": True}


def offline_playwright_smoke() -> dict:
    """Test a real browser using only inline HTML; never fetch an external URL."""
    from playwright.sync_api import Error as PlaywrightError, sync_playwright

    with sync_playwright() as p:
        system_browser = shutil.which("chromium") or shutil.which("google-chrome")
        try:
            browser = p.chromium.launch(headless=True)
            source = "playwright-managed-chromium"
        except PlaywrightError:
            if not system_browser:
                raise RuntimeError("No Playwright Chromium or system browser available")
            browser = p.chromium.launch(executable_path=system_browser, headless=True)
            source = "system-chromium"

        try:
            page = browser.new_page()
            page.route("**/*", lambda route: route.abort())
            page.set_content("<!doctype html><title>Smoke</title><h1>Agent Stack Smoke</h1>")
            if page.title() != "Smoke" or page.locator("h1").inner_text() != "Agent Stack Smoke":
                raise RuntimeError("local browser assertion failed")
        finally:
            browser.close()
    return {"playwright_local_smoke": "PASS", "browser_source": source,
            "external_network_used": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--playwright-smoke", action="store_true", help="explicit local browser smoke only")
    parser.add_argument("--n8n-health", action="store_true", help="explicitly GET N8N_BASE_URL/healthz")
    args = parser.parse_args()
    try:
        result = report()
        if args.playwright_smoke:
            result.update(offline_playwright_smoke())
        if args.n8n_health:
            result.update(check_n8n_health())
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "BLOCKED", "error_type": type(exc).__name__}, sort_keys=True))
        return 1


if __name__ == "__main__":
    sys.exit(main())
