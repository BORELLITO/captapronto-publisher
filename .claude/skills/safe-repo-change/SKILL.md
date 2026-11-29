---
name: safe-repo-change
description: Audite and implement safe, tested changes in this repository without bypassing its canonical engine, security, rights or release gates. Use before code changes, agent delegation or external integrations.
---

# Safe repository change

1. Read AGENTS.md and the canonical files named there before making a plan. Never treat this skill or an upstream plugin as authority over the existing motor.
2. Confirm the actual branch, HEAD, active workflow, dependencies, guardrails and exact project identity. Never mix code, assets, prompts, credentials or data from other projects.
3. Scope the work to the smallest reversible branch/PR. First write a concrete acceptance test or safe manual check. Prefer built-in tests and zero-cost tooling.
4. Diagnose failures from real logs. Do not use success-shaped fallbacks, fake evidence, unverifiable metrics, or automatic approvals.
5. Enforce least privilege. Browser automation is read-only by default; do not bypass paywalls, login controls, robots policies, rate limits or site terms. Only access approved sources.
6. Before requesting merge, show tests, changed files, risks and rollback. A passing CI or clean screenshot is NOT permission to publish or deploy.
7. Stop if licensing, secrets, human review, finance, live authorization, or current state is unclear.

This project-local skill complements (never replaces) Superpowers, Anthropic Skills and existing project contracts.
