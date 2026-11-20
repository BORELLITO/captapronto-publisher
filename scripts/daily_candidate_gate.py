"""Once-per-day gate for the scheduled, no-Meta candidate job.

GitHub cron is best effort: runs arrive late, out of order or not at all. The
candidate preview must therefore not depend on one exact cron expression. Any
scheduled run may attempt it, and this gate makes the attempt happen at most
once per America/Sao_Paulo day (a diagnostic NO_PREVIEW artifact also counts, so
a deterministic "no fresh source" outcome is not recomputed all day).

Read-only: lists private Actions artifact metadata only. It never downloads
artifact bytes, never touches Meta/Cloudinary/queue/ledger, and can only decide
whether to *attempt* the already fail-closed review-only generator. If the
index is unavailable it allows one attempt; the generator then fails closed on
its own memory/identity checks.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date, datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

# Standard library only on purpose: the gate runs before any dependency install,
# so a skipped attempt costs seconds. A unit test pins NAME_PREFIXES to the
# prefixes used by scripts/candidate_memory.py.
NAME_PREFIXES = ("captapronto-candidate-", "captapronto-preview-privada-")
TZ = ZoneInfo("America/Sao_Paulo")
REPOSITORY = "BORELLITO/captapronto-publisher"
MAX_PAGES = 2  # newest-first index; today's artifact is always near the top.
MAX_INDEX_BYTES = 4 * 1024 * 1024


class GateIndexError(RuntimeError):
    pass


def _request(url: str, token: str) -> bytes:
    address = urlsplit(url)
    if address.scheme != "https" or address.hostname != "api.github.com":
        raise GateIndexError("GITHUB_API_HOST_INVALID")
    headers = {"Accept": "application/vnd.github+json",
               "Authorization": f"Bearer {token}",
               "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": "CAPTAPRONTO-daily-candidate-gate"}
    try:
        # Index JSON only; no artifact bytes and no redirects are followed here.
        with urlopen(Request(url, headers=headers), timeout=25) as resp:
            data = resp.read(MAX_INDEX_BYTES + 1)
    except HTTPError as exc:
        raise GateIndexError(f"GITHUB_INDEX_HTTP_{exc.code}") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise GateIndexError(f"GITHUB_INDEX_TRANSPORT_{type(exc).__name__}") from exc
    if len(data) > MAX_INDEX_BYTES:
        raise GateIndexError("GITHUB_INDEX_TOO_LARGE")
    return data


def _local_day(stamp: str) -> date | None:
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(TZ).date()
    except (ValueError, AttributeError, TypeError):
        return None


def prepared_today(rows: list, today: date) -> bool:
    """True when a live candidate/preview artifact was already made today (local)."""
    for row in rows:
        if not isinstance(row, dict) or row.get("expired") is not False:
            continue
        if not str(row.get("name") or "").startswith(NAME_PREFIXES):
            continue
        if _local_day(str(row.get("created_at") or "")) == today:
            return True
    return False


def decide(fetch_rows, now: datetime | None = None) -> tuple[bool, str]:
    today = (now or datetime.now(TZ)).astimezone(TZ).date()
    try:
        rows = fetch_rows()
    except GateIndexError as exc:
        return True, f"GATE_INDEX_UNAVAILABLE_ATTEMPT_ALLOWED:{exc}"
    if prepared_today(rows, today):
        return False, f"ALREADY_PREPARED_{today.isoformat()}"
    return True, f"NOT_YET_PREPARED_{today.isoformat()}"


def _fetch_index(token: str, repository: str, requester=None) -> list:
    # Resolved at call time so tests (and only tests) can substitute the transport.
    requester = requester or _request
    rows: list = []
    base = f"https://api.github.com/repos/{repository}/actions/artifacts"
    for page in range(1, MAX_PAGES + 1):
        try:
            result = json.loads(requester(f"{base}?per_page=100&page={page}", token))
        except (ValueError, TypeError, UnicodeError) as exc:
            raise GateIndexError("ARTIFACT_INDEX_JSON_INVALID") from exc
        page_rows = result.get("artifacts") if isinstance(result, dict) else None
        if not isinstance(page_rows, list):
            raise GateIndexError("ARTIFACT_INDEX_MISSING")
        rows.extend(page_rows)
        if len(page_rows) < 100:
            break
    return rows


def main() -> int:
    token = os.getenv("GITHUB_TOKEN", "")
    repository = os.getenv("GITHUB_REPOSITORY", "")
    if not token or repository != REPOSITORY:
        run, reason = True, "GATE_AUTH_OR_REPO_UNAVAILABLE_ATTEMPT_ALLOWED"
    else:
        run, reason = decide(lambda: _fetch_index(token, repository))
    print(f"DAILY_CANDIDATE_GATE run_candidate={str(run).lower()} reason={reason}")
    output = os.getenv("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as handle:
            handle.write(f"run_candidate={str(run).lower()}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
