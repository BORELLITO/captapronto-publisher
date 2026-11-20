"""CAPTAPRONTO MASTER V2: reconcile ONE historical media receipt with Meta, GET only.

Immutable scope: @metodocaptapronto / approved 2026-11-18 six-slide post.
A match establishes only remote receipt consistency. It never grants image/rights
approval, resumes a retry, alters the ledger, or enables publication.
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.meta_preflight import get as meta_get  # read-only GET with bounded timeout

POST_ID = "captapronto-2026-11-18-001"
ACCOUNT = "metodocaptapronto"
EXPECTED_PIN = "17841428090324231"
BATCH = ROOT / "content/approved_batches/2026-11-18.json"
LEDGER = ROOT / "state/published.json"
INFLIGHT = ROOT / "state/publishing.json"
REPORT = ROOT / "reports/meta_remote_receipt_2026-11-18.json"
Fetch = Callable[[str, dict], tuple[dict, dict]]


class ReceiptError(ValueError):
    """Evidence conflict or unsafe input; never respond with a remote write."""


def timestamp(value: object) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ReceiptError("TIMESTAMP_ABSENT")
    try:
        when = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ReceiptError("TIMESTAMP_MALFORMED") from exc
    if when.tzinfo is None:
        raise ReceiptError("TIMESTAMP_MISSING_TIMEZONE")
    return when.astimezone(timezone.utc)


def load_canonical_evidence(root: Path = ROOT) -> tuple[dict, dict, dict]:
    """Never replace a missing ledger, batch or recovery marker with defaults."""
    result = []
    for path in (
        root / "state/published.json",
        root / "content/approved_batches/2026-11-18.json",
        root / "state/publishing.json",
    ):
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ReceiptError("LOCAL_EVIDENCE_ABSENT_OR_INVALID") from exc
        if not isinstance(value, dict):
            raise ReceiptError("LOCAL_EVIDENCE_SCHEMA_INVALID")
        result.append(value)
    return result[0], result[1], result[2]


def expected_receipt(ledger: dict, batch: dict, inflight: dict) -> dict[str, str]:
    if (not isinstance(ledger.get("published"), dict)
            or not isinstance(inflight.get("inflight"), dict)
            or POST_ID in inflight["inflight"]):
        raise ReceiptError("LEDGER_OR_INFLIGHT_UNSAFE")
    item = ledger["published"].get(POST_ID)
    if not isinstance(item, dict) or item.get("verified") is not True:
        raise ReceiptError("HISTORICAL_RECEIPT_NOT_IN_LEDGER")
    if not (
        batch.get("post_id") == POST_ID
        and batch.get("date") == "2026-11-18"
        and batch.get("status") == "HUMAN_APPROVED"
        and batch.get("media_type") == "CAROUSEL"
        and batch.get("caption_count") == 1
        and batch.get("account") == "@" + ACCOUNT
        and batch.get("published") is True
        and isinstance(batch.get("slide_files"), list)
        and len(batch["slide_files"]) == 6
    ):
        raise ReceiptError("HISTORICAL_BATCH_NOT_APPROVED")
    remote_id = str(item.get("remote_id") or "")
    if (not re.fullmatch(r"\d{10,25}", remote_id)
            or remote_id != str(batch.get("published_remote_id") or "")
            or str(item.get("instagram_username") or "").lstrip("@").lower() != ACCOUNT):
        raise ReceiptError("HISTORICAL_ACCOUNT_OR_ID_CONFLICT")
    permalink = str(item.get("public_url") or "")
    if (permalink != str(batch.get("public_url") or "")
            or not re.fullmatch(r"https://www\.instagram\.com/p/[A-Za-z0-9_-]+/", permalink)):
        raise ReceiptError("HISTORICAL_PERMALINK_CONFLICT")
    if timestamp(item.get("published_at")) != timestamp(batch.get("published_at")):
        raise ReceiptError("HISTORICAL_TIMESTAMP_CONFLICT")
    if any(
        not isinstance(s, dict) or
        not re.fullmatch(r"[0-9a-f]{40}", str(s.get("git_blob_sha") or ""))
        for s in batch["slide_files"]
    ):
        raise ReceiptError("HISTORICAL_SLIDE_PIN_INVALID")
    return {
        "remote_id": remote_id, "username": ACCOUNT, "permalink": permalink,
        "timestamp_utc": timestamp(item["published_at"]).isoformat(),
        "media_type": "CAROUSEL_ALBUM",
    }


def reconcile(ledger: dict, batch: dict, inflight: dict, *, fetcher: Fetch,
              pin: str) -> dict[str, Any]:
    """Two safe API GETs; no tokens in report, no implicit release authorization."""
    report: dict[str, Any] = {
        "schema": 1,
        "post_id": POST_ID,
        "target_account": "@" + ACCOUNT,
        "mode": "HISTORICAL_META_RECEIPT_READ_ONLY",
        "status": "REMOTE_UNKNOWN",
        "published_here": False,
        "ledger_mutated": False,
        "art_approved_by_this_check": False,
        "can_publish": False,
        "can_stage": False,
        "release_state": "PUBLISH_HOLD",
        "remote_receipt_match": False,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        local = expected_receipt(ledger, batch, inflight)
        report["expected_remote_id"] = local["remote_id"]
        if pin != EXPECTED_PIN:
            raise ReceiptError("TARGET_IG_PIN_MISSING_OR_DIFFERENT")
        accounts, account_status = fetcher("/me/accounts", {
            "fields": "id,name,instagram_business_account{id,username}", "limit": "100"
        })
        if account_status.get("status") != "OK" or not isinstance(accounts.get("data"), list):
            raise ReceiptError("META_ACCOUNT_READ_UNAVAILABLE")
        matching = [
            str((page.get("instagram_business_account") or {}).get("id") or "")
            for page in accounts["data"]
            if isinstance(page, dict)
            and str((page.get("instagram_business_account") or {}).get("username") or "").lower() == ACCOUNT
        ]
        if len(matching) != 1 or matching[0] != EXPECTED_PIN:
            raise ReceiptError("TARGET_IG_ID_MISMATCH_OR_NOT_UNIQUE")
        report["numeric_target_verified"] = True
        remote, remote_status = fetcher("/" + local["remote_id"], {
            "fields": "id,username,permalink,timestamp,media_type"
        })
        if remote_status.get("status") != "OK" or not isinstance(remote, dict):
            raise ReceiptError("META_MEDIA_READ_UNAVAILABLE")
        observed = {
            "remote_id": str(remote.get("id") or ""),
            "username": str(remote.get("username") or "").lstrip("@").lower(),
            "permalink": str(remote.get("permalink") or ""),
            "media_type": str(remote.get("media_type") or ""),
        }
        try:
            observed["timestamp_utc"] = timestamp(remote.get("timestamp")).isoformat()
        except ReceiptError:
            raise ReceiptError("META_MEDIA_TIMESTAMP_INVALID")
        report["observed_remote"] = observed
        mismatches = [field for field in local if observed[field] != local[field]]
        if mismatches:
            raise ReceiptError("META_RECEIPT_CONFLICT:" + ",".join(mismatches))
        report["status"] = "REMOTE_RECEIPT_MATCH"
        report["remote_receipt_match"] = True
        report["evidence"] = "EXACT_AUTHENTICATED_META_GET_MATCHES_CANONICAL_LEDGER_AND_BATCH"
    except ReceiptError as exc:
        report["status"] = "REMOTE_CONFLICT" if (
            str(exc).startswith(("HISTORICAL_", "META_RECEIPT_CONFLICT", "TARGET_IG_ID_MISMATCH"))
        ) else "REMOTE_UNKNOWN"
        report["reason"] = str(exc)
    return report


def main() -> int:
    report: dict[str, Any]
    try:
        ledger, batch, inflight = load_canonical_evidence()
        report = reconcile(
            ledger, batch, inflight, fetcher=meta_get,
            pin=os.getenv("CAPTAPRONTO_EXPECTED_IG_ID", "").strip()
        )
    except ReceiptError as exc:
        report = {
            "mode": "HISTORICAL_META_RECEIPT_READ_ONLY", "post_id": POST_ID,
            "target_account": "@" + ACCOUNT, "status": "REMOTE_UNKNOWN",
            "reason": str(exc), "remote_receipt_match": False,
            "published_here": False, "ledger_mutated": False,
            "art_approved_by_this_check": False, "can_publish": False,
            "can_stage": False, "release_state": "PUBLISH_HOLD",
            "checked_at": datetime.now(timezone.utc).isoformat()
        }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    # Only public post metadata and safe error codes, never auth credentials.
    print("CAPTAPRONTO_META_RECEIPT_READONLY: " + json.dumps(report, ensure_ascii=False))
    return 0 if report["status"] == "REMOTE_RECEIPT_MATCH" else 2


if __name__ == "__main__":
    raise SystemExit(main())
