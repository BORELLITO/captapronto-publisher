"""Read-only, SHA-scoped, fail-closed memory of previous private proposals.

Read ONLY GitHub Actions CAPTAPRONTO candidate artifacts. Never modify a
published queue, infer legal rights, self-certify aesthetics, or emit releases.
Artifact contents are untrusted (read as JSON; never execute or extract).
"""
from __future__ import annotations

import io
import json
import os
import re
import zipfile
from datetime import date, datetime, timedelta, timezone
from difflib import SequenceMatcher
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

from scripts.visual_source_memory import canonical_source_page
from scripts.creative_style_lock import _normalize

ACCOUNT = "@metodocaptapronto"
NAME_PREFIXES = ("captapronto-candidate-", "captapronto-preview-privada-")
MAX_ZIP = 32 * 1024 * 1024
MAX_JSON = 128 * 1024
MAX_ARTIFACTS = 14
MAX_PAGES = 10
WINDOW_DAYS = 45


class CandidateMemoryError(RuntimeError):
    pass


def is_eligible_artifact(row: dict, today: date) -> bool:
    if not isinstance(row, dict) or row.get("expired") is not False:
        return False
    name = str(row.get("name") or "")
    if not name.startswith(NAME_PREFIXES):
        return False
    try:
        created = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00")).date()
    except (ValueError, KeyError, TypeError, AttributeError):
        return False
    return today - timedelta(days=WINDOW_DAYS) <= created <= today


def parse_candidate_zip(raw: bytes) -> dict | None:
    if not raw or len(raw) > MAX_ZIP:
        raise CandidateMemoryError("ARTIFACT_TOO_LARGE_OR_EMPTY")
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            names = [a for a in archive.infolist()
                     if re.fullmatch(r"(?:\d{4}-\d{2}-\d{2}/)?candidate\.json", a.filename)]
            if len(names) == 0:
                # A recorded unavailable source is not a positive candidate.
                return None
            if len(names) != 1 or names[0].file_size > MAX_JSON:
                raise CandidateMemoryError("AMBIGUOUS_CANDIDATE_MANIFEST")
            item = json.loads(archive.read(names[0]).decode("utf-8"))
    except (zipfile.BadZipFile, UnicodeError, ValueError, KeyError, RuntimeError) as e:
        raise CandidateMemoryError("INVALID_CANDIDATE_ARTIFACT") from e
    if (not isinstance(item, dict) or item.get("account") != ACCOUNT
            or item.get("status") != "REVIEW_PENDING_NOT_APPROVED"
            or item.get("can_publish") is not False
            or item.get("can_stage") is not False
            or item.get("can_sign_visual_release") is not False
            or not re.fullmatch(r"captapronto-\d{4}-\d{2}-\d{2}-001", str(item.get("post_id")))):
        raise CandidateMemoryError("ARTIFACT_INVALID_IDENTITY_OR_REVIEW_STATUS")
    sources = item.get("sources_unverified_for_release")
    source_ids = item.get("source_photo_ids")
    if (not isinstance(sources, list) or not isinstance(source_ids, list)
            or len(sources) != len(source_ids) or not 1 <= len(sources) <= 6):
        raise CandidateMemoryError("ARTIFACT_SOURCES_INCONSISTENT")
    pages = []
    for source in sources:
        try:
            pages.append(canonical_source_page(str(source["source_page"])))
        except (ValueError, KeyError, TypeError) as e:
            raise CandidateMemoryError("INVALID_SOURCE_PAGE") from e
    return {
        "post_id": item["post_id"],
        "date": item.get("date"),
        "source_photo_ids": [str(x) for x in source_ids],
        "source_pages": pages,
        "topic_id": (item.get("brief") or {}).get("topic_id"),
        "series_id": (item.get("brief") or {}).get("series_id"),
        "layout_id": (item.get("brief") or {}).get("visual", {}).get("layout_id"),
        "headline": (item.get("brief") or {}).get("hook_draft"),
        "caption": item.get("caption_draft"),
        "photo_dhash64": item.get("source_photo_dhash64", []),
    }


def _trusted_redirect_host(host: str | None) -> bool:
    return host in {
        "api.github.com", "pipelines.actions.githubusercontent.com",
        "results-receiver.actions.githubusercontent.com",
        "objects.githubusercontent.com", "productionresultssa0.blob.core.windows.net",
    } or bool(host and (host.endswith(".blob.core.windows.net")
                           or host.endswith(".actions.githubusercontent.com")))


class _SignedArtifactRedirect(HTTPRedirectHandler):
    """Signed artifact storage must NOT receive the GitHub bearer token."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        destination = urlsplit(newurl)
        if destination.scheme != "https" or not _trusted_redirect_host(destination.hostname):
            raise CandidateMemoryError("GITHUB_REDIRECT_NOT_TRUSTED")
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is not None and urlsplit(req.full_url).hostname != destination.hostname:
            # urllib normalizes custom header names when constructing Request;
            # remove by its ACTUAL stored key rather than an assumed case.
            for key in tuple(redirected.headers):
                if key.casefold() in ("authorization", "x-github-api-version"):
                    redirected.remove_header(key)
            for key in tuple(redirected.unredirected_hdrs):
                if key.casefold() in ("authorization", "x-github-api-version"):
                    redirected.remove_header(key)
        return redirected


def _request(url: str, token: str) -> bytes:
    address = urlsplit(url)
    if address.scheme != "https" or address.hostname != "api.github.com":
        raise CandidateMemoryError("GITHUB_API_HOST_INVALID")
    headers = {"Accept": "application/vnd.github+json",
               "Authorization": f"Bearer {token}",
               "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": "CAPTAPRONTO-private-candidate-memory"}
    endpoint = "ZIP" if address.path.endswith("/zip") else "INDEX"
    try:
        opener = build_opener(_SignedArtifactRedirect())
        with opener.open(Request(url, headers=headers), timeout=25) as resp:
            # GitHub redirects ZIP download to a signed storage endpoint.
            final = urlsplit(resp.geturl())
            if final.scheme != "https" or not _trusted_redirect_host(final.hostname):
                raise CandidateMemoryError("GITHUB_REDIRECT_NOT_TRUSTED")
            data = resp.read(MAX_ZIP + 1)
            if len(data) > MAX_ZIP:
                raise CandidateMemoryError("GITHUB_RESPONSE_TOO_LARGE")
            return data
    except HTTPError as e:
        # No bearer tokens, signed storage URLs or response bodies in logs.
        raise CandidateMemoryError(f"GITHUB_MEMORY_{endpoint}_HTTP_{e.code}") from e
    except (URLError, TimeoutError, OSError) as e:
        raise CandidateMemoryError(
            f"GITHUB_MEMORY_{endpoint}_TRANSPORT_{type(e).__name__}"
        ) from e


def retrieve_history(*, token: str | None = None, repo: str | None = None,
                     now: date | None = None, requester=_request) -> list[dict]:
    """Must run in Actions with permission actions:read; outside Actions is opt-in."""
    api_token = token if token is not None else os.getenv("GITHUB_TOKEN", "")
    repository = repo if repo is not None else os.getenv("GITHUB_REPOSITORY", "")
    if not api_token or repository != "BORELLITO/captapronto-publisher":
        raise CandidateMemoryError("CANDIDATE_MEMORY_AUTH_OR_REPO_UNAVAILABLE")
    today = now or date.today()
    base = f"https://api.github.com/repos/{repository}/actions/artifacts"
    eligible = []
    # GitHub sorts artifacts newest-first. Paginate instead of ignoring drafts
    # older than the first page of unrelated PR audit artifacts.
    for page in range(1, MAX_PAGES + 1):
        uri = f"{base}?per_page=100&page={page}"
        try:
            result = json.loads(requester(uri, api_token))
        except (ValueError, TypeError, UnicodeError) as e:
            raise CandidateMemoryError("ARTIFACT_INDEX_JSON_INVALID") from e
        rows = result.get("artifacts")
        if not isinstance(rows, list):
            raise CandidateMemoryError("ARTIFACT_INDEX_MISSING")
        eligible.extend(r for r in rows if is_eligible_artifact(r, today))
        if len(rows) < 100:
            break
        # Do not silently accept an incomplete index if the configured safety
        # window exceeds the pagination budget.
        if page == MAX_PAGES:
            raise CandidateMemoryError("ARTIFACT_INDEX_TOO_LARGE_FOR_VERIFIED_WINDOW")
    eligible = sorted(eligible, key=lambda r: r["created_at"], reverse=True)[:MAX_ARTIFACTS]
    previous = []
    for art in eligible:
        key = art.get("archive_download_url")
        expected = f"https://api.github.com/repos/{repository}/actions/artifacts/"
        if not isinstance(key, str) or not key.startswith(expected) or not key.endswith("/zip"):
            raise CandidateMemoryError("ARTIFACT_DOWNLOAD_URL_OUT_OF_SCOPE")
        item = parse_candidate_zip(requester(key, api_token))
        if item is not None:
            previous.append(item)
    return previous


def repeat_findings(brief: dict, previous: list[dict]) -> list[str]:
    """Conservative fail-closed duplicate copy test, never a quality score."""
    current = _normalize(brief.get("hook_draft") or "")
    if not current:
        return ["EMPTY_HEADLINE"]
    hits = []
    for historic in previous:
        title = _normalize(historic.get("headline") or "")
        if not title:
            continue
        ratio = SequenceMatcher(None, current, title).ratio()
        if current == title or ratio >= 0.91:
            hits.append(f"REPEATED_HEADLINE:{historic['post_id']}")
    return sorted(set(hits))


def enrich_state(state: dict, previous: list[dict]) -> dict:
    # Do not mutate the canonical editorial state's history and sequence.
    history = list(state.get("history") or [])
    for row in previous:
        history.append({
            "id": row["post_id"],
            "topic_id": row.get("topic_id"),
            "series_id": row.get("series_id"),
            "layout_id": row.get("layout_id"),
            "source_photo_ids": row["source_photo_ids"],
            "source_pages": row["source_pages"],
        })
    return {**state, "history": history}


def enforce_source_photo_reuse(photos: list, previous: list[dict],
                               dhash_fn) -> list[str]:
    keys = [f"{dhash_fn(p):016x}" for p in photos]
    history = []
    for row in previous:
        arr = row.get("photo_dhash64") or []
        if not isinstance(arr, list):
            raise CandidateMemoryError("INVALID_PAST_PHOTO_HASHES")
        for value in arr:
            if not re.fullmatch(r"[0-9a-f]{16}", str(value)):
                raise CandidateMemoryError("INVALID_PAST_PHOTO_HASH")
            history.append(int(value, 16))
    for d in keys:
        if any((int(d, 16) ^ other).bit_count() <= 5 for other in history):
            raise CandidateMemoryError("NEAR_DUPLICATE_PHOTO_FROM_PRIOR_DRAFT")
    return keys
