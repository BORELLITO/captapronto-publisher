#!/usr/bin/env bash
# CAPTAPRONTO runtime state persistence: fail closed on conflicts, never force.
# GitHub Actions checkout uses GITHUB_TOKEN; no credentials are printed here.
set -euo pipefail

git config user.name "captapronto-publisher[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -- state/ content/ archive/

# A no-op on a stale checkout is NOT a failure; do not push unrelated HEADs.
if git diff --cached --quiet; then
  echo "CAPTAPRONTO_STATE_NO_CHANGES: skip remote push."
  exit 0
fi

git commit -m "chore: registrar ciclo editorial do CAPTAPRONTO"
for attempt in 1 2 3; do
  # The main branch can advance after the scheduled job checked it out.
  # Fetch and replay only the runtime's own state commit. Never force-push.
  if ! git fetch --no-tags origin main; then
    echo "CAPTAPRONTO_STATE_FETCH_FAILED ($attempt/3)" >&2
    sleep "$((attempt * 2))"
    continue
  fi

  if ! git rebase --no-autostash origin/main; then
    git rebase --abort || true
    echo "CAPTAPRONTO_STATE_CONFLICT: remote state changed; refusing to overwrite. Human-safe reconciliation required." >&2
    exit 1
  fi

  if git push origin HEAD:refs/heads/main; then
    echo "CAPTAPRONTO_STATE_PUSH_CONFIRMED: fast-forward state persisted."
    exit 0
  fi
  echo "CAPTAPRONTO_STATE_PUSH_RETRY: main advanced during push ($attempt/3)" >&2
  sleep "$((attempt * 2))"
done
echo "CAPTAPRONTO_STATE_PUSH_BLOCKED: retry exhausted, no force push performed." >&2
exit 1
