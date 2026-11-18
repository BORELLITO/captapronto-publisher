"""Read-only Meta/Instagram publishing diagnostics. Never modifies media or tokens.

Used ONLY in workflow_dispatch dry_run. Never print access tokens or API response
bodies. Produces a bounded audit report with status and verified media IDs.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

API_VERSION = os.getenv("META_GRAPH_VERSION", "v27.0")
GRAPH = f"https://graph.facebook.com/{API_VERSION}"
TOKEN = os.getenv("META_ACCESS_TOKEN", "").strip()
EXPECTED = os.getenv("EXPECTED_INSTAGRAM_USERNAME", "metodocaptapronto").lstrip("@").lower()
LOCAL_TZ = ZoneInfo("America/Sao_Paulo")
EXPECTED_IDS = {"17964483303213154", "18045842030823594"}
EXPECTED_SHORTCODES = {"Df2NjGHDVa9", "Df2PV0Ol3Ki"}


def get(path: str, params: dict) -> tuple[dict, dict]:
    if not TOKEN:
        return {}, {"status": "UNAVAILABLE", "reason": "TOKEN_ABSENT"}
    query = urlencode({**params, "access_token": TOKEN})
    url = f"{GRAPH}/{path.lstrip('/')}?{query}"
    try:
        with urlopen(Request(url, headers={"User-Agent": "captapronto-read-only-audit/1.0"}), timeout=15) as response:
            result = json.load(response)
        return result, {"status": "OK"}
    except HTTPError as exc:
        # Never log or save the remote error body (it might contain secrets).
        return {}, {"status": "HTTP_ERROR", "http_status": int(exc.code)}
    except (URLError, TimeoutError, OSError, ValueError):
        return {}, {"status": "UNAVAILABLE", "reason": "REQUEST_FAILED"}


def identity_only() -> int:
    """Read-only token/account binding diagnostic; no media browsing and no secrets."""
    data, result = get("/me/accounts", {
        "fields": "id,name,instagram_business_account{id,username}",
        "limit": "100",
    })
    if result.get("status") != "OK":
        print("TARGET_IG_ID_UNVERIFIED: linked accounts API not available.")
        return 2
    matches = [
        str((item.get("instagram_business_account") or {}).get("id") or "")
        for item in data.get("data", [])
        if str((item.get("instagram_business_account") or {}).get("username") or "").lower() == EXPECTED
    ]
    if len(matches) != 1 or not matches[0].isdigit():
        print("TARGET_IG_ID_UNVERIFIED: exact username not uniquely bound to numeric id.")
        return 2
    expected_ig_id = os.getenv("CAPTAPRONTO_EXPECTED_IG_ID", "").strip()
    if not expected_ig_id.isdigit() or expected_ig_id != matches[0]:
        print("TARGET_IG_ID_MISMATCH: linked IG User ID differs from canonical pin; no POST.")
        return 2
    print("TARGET_IG_ID_READ_ONLY: " + json.dumps({
        "account": EXPECTED,
        "ig_user_id": matches[0],
        "mode": "IDENTITY_ONLY_NO_POST",
    }))
    return 0


def main() -> int:
    if os.getenv("CAPTAPRONTO_IDENTITY_ONLY") == "1":
        return identity_only()
    report = {
        "schema": 1,
        "mode": "READ_ONLY",
        "account_expected": EXPECTED,
        "checked_at": datetime.now(LOCAL_TZ).isoformat(),
        "checks": {},
        "permissions": {},
        "recent_media": [],
        "remote_id_checks": {},
        "shortcode_checks": {},
        "warnings": [],
    }
    permissions, result = get("/me/permissions", {})
    report["checks"]["permission_read"] = result
    if result["status"] == "OK":
        scopes = {str(i.get("permission")): str(i.get("status")) for i in permissions.get("data", [])}
        for name in ("instagram_basic", "pages_read_engagement", "pages_show_list",
                     "instagram_content_publish", "instagram_manage_contents"):
            report["permissions"][name] = scopes.get(name, "NOT_LISTED")
    else:
        report["warnings"].append("PERMISSION_SCOPES_UNVERIFIED")

    accounts, result = get("/me/accounts", {
        "fields": "id,name,instagram_business_account{id,username}", "limit": "100"
    })
    report["checks"]["account_read"] = result
    matches = []
    if result["status"] == "OK":
        for page in accounts.get("data", []):
            ig = page.get("instagram_business_account") or {}
            if str(ig.get("username", "")).lower() == EXPECTED and ig.get("id"):
                matches.append(str(ig["id"]))
    report["checks"]["matching_accounts"] = len(matches)
    if len(matches) != 1:
        report["warnings"].append("ACCOUNT_NOT_UNIQUELY_VERIFIED")
    else:
        ig_id = matches[0]
        media, media_result = get(f"/{ig_id}/media", {
            "fields": "id,permalink,timestamp,media_type,caption",
            "limit": "50",
        })
        report["checks"]["media_list"] = media_result
        if media_result["status"] == "OK":
            for item in media.get("data", []):
                permalink = str(item.get("permalink") or "")
                short = permalink.rstrip("/").split("/")[-1] if permalink else ""
                report["recent_media"].append({
                    "id": str(item.get("id") or ""),
                    "shortcode": short,
                    "permalink": permalink,
                    "timestamp": str(item.get("timestamp") or ""),
                    "media_type": str(item.get("media_type") or ""),
                    "caption_prefix": str(item.get("caption") or "")[:80],
                })
            report["recent_media"] = report["recent_media"][:30]
            for short in sorted(EXPECTED_SHORTCODES):
                hits = [item for item in report["recent_media"] if item["shortcode"] == short]
                report["shortcode_checks"][short] = {
                    "listed": bool(hits),
                    "id": hits[0]["id"] if hits else None,
                }
        else:
            report["warnings"].append("MEDIA_LIST_UNAVAILABLE")
        for remote_id in sorted(EXPECTED_IDS):
            response, status = get(f"/{remote_id}", {"fields": "id,username,permalink,media_type,timestamp"})
            report["remote_id_checks"][remote_id] = {
                **status,
                **({
                    "id": str(response.get("id") or ""),
                    "username": str(response.get("username") or ""),
                    "permalink": str(response.get("permalink") or ""),
                    "media_type": str(response.get("media_type") or ""),
                    "timestamp": str(response.get("timestamp") or ""),
                } if status["status"] == "OK" else {}),
            }
    report["diagnostic_complete"] = (
        report["checks"]["account_read"]["status"] == "OK"
        and report["checks"]["matching_accounts"] == 1
        and report["checks"].get("media_list", {}).get("status") == "OK"
    )
    path = Path("reports/meta_preflight.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("META_PREFLIGHT_READ_ONLY " + json.dumps({
        "complete": report["diagnostic_complete"],
        "permission_read": report["checks"]["permission_read"],
        "account_read": report["checks"]["account_read"],
        "matching_accounts": report["checks"]["matching_accounts"],
        "media_list": report["checks"].get("media_list", {"status": "SKIPPED"}),
        "permission_status": report["permissions"],
        "shortcode_checks": report["shortcode_checks"],
        "remote_id_checks": report["remote_id_checks"],
        "recent_media": report["recent_media"][:10],
        "warnings": report["warnings"],
    }, ensure_ascii=False))
    if os.getenv("REQUIRE_EMPTY_TODAY", "false").lower() in {"1", "true", "yes"}:
        today = datetime.now(LOCAL_TZ).date()
        if not report["diagnostic_complete"]:
            print("REFRESH_BLOCKED: sem leitura conclusiva da conta ou do feed.")
            return 2
        if report["permissions"].get("instagram_content_publish") != "granted":
            print("REFRESH_BLOCKED: permissão de publicação não confirmada.")
            return 2
        for item in report["recent_media"]:
            stamp = item.get("timestamp", "")
            try:
                post_date = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(LOCAL_TZ).date()
            except (TypeError, ValueError):
                print("REFRESH_BLOCKED: feed contém data não verificável.")
                return 2
            if post_date == today:
                print("REFRESH_BLOCKED: Instagram já tem publicação nesta data.")
                return 2
        print("REFRESH_PREFLIGHT_OK: feed conferido, nenhuma publicação nesta data.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
