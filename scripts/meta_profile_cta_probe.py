"""CAPTAPRONTO read-only Meta profile CTA reality check.

This does NOT establish that a landing page is live or a product available;
a website field is only preliminary evidence for "link na bio".
Never stages, signs, modifies Meta, or promotes held imagery.
"""
from __future__ import annotations

import json
import os
import re
import sys
from ipaddress import ip_address
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.meta_preflight import get as meta_get

ACCOUNT = "metodocaptapronto"
EXPECTED_PIN = "17841428090324231"
POST_ID = "captapronto-2026-11-21-001"
REPORT = ROOT / "reports" / "meta_profile_cta_2026-11-20.json"


def website_host(value: object) -> str | None:
    """Validate public web profile URL without leaking path/query/token."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        p = urlsplit(value.strip())
        if (p.scheme != "https" or not p.hostname or p.username
                or p.password or p.port is not None or p.fragment):
            return None
        host = p.hostname.lower()
        if (not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]{0,250}[a-z0-9])?", host)
                or "." not in host or ".." in host
                or host == "localhost" or host.endswith(".local")
                or host.endswith(".internal")):
            return None
        try:
            ip_address(host)
        except ValueError:
            pass  # A DNS hostname; never fetch it here.
        else:
            return None  # No direct IP, loopback, link-local or RFC1918.
        return host
    except (ValueError, TypeError):
        return None


def probe(*, fetch=meta_get, expected_pin: str = "") -> dict:
    report = {
        "schema": 1,
        "account": "@" + ACCOUNT,
        "post_id": POST_ID,
        "mode": "LINK_IN_BIO_PROFILE_FIELD_READ_ONLY",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "status": "CTA_PROFILE_UNVERIFIED",
        "website_present": False,
        "observed_website_host": None,
        "ebook_destination_verified": False,
        "website_reachability_verified": False,
        "caption_link_in_bio_claim_cleared": False,
        "can_publish": False, "can_stage": False,
        "can_sign_visual_release": False,
        "release_state": "PUBLISH_HOLD",
        "meta_writes": 0,
    }
    if expected_pin != EXPECTED_PIN:
        report["reason"] = "IG_NUMERIC_PIN_MISSING_OR_MISMATCH"
        return report
    accounts, account_state = fetch("/me/accounts", {
        "fields": "id,instagram_business_account{id,username}", "limit": "100"
    })
    if account_state.get("status") != "OK" or not isinstance(accounts.get("data"), list):
        report["reason"] = "ACCOUNT_GET_UNAVAILABLE"
        return report
    matches = [
        str((page.get("instagram_business_account") or {}).get("id") or "")
        for page in accounts["data"] if isinstance(page, dict)
        and str((page.get("instagram_business_account") or {}).get("username") or "").lower() == ACCOUNT
    ]
    if len(matches) != 1 or matches[0] != EXPECTED_PIN:
        report["status"] = "CTA_IDENTITY_CONFLICT"
        report["reason"] = "ACCOUNT_NOT_UNIQUELY_BOUND_TO_EXPECTED_PIN"
        return report
    report["numeric_identity_verified"] = True
    profile, state = fetch("/" + EXPECTED_PIN, {"fields": "id,username,website"})
    if state.get("status") != "OK" or not isinstance(profile, dict):
        report["reason"] = "PROFILE_GET_UNAVAILABLE"
        return report
    if (str(profile.get("id") or "") != EXPECTED_PIN
            or str(profile.get("username") or "").lower() != ACCOUNT):
        report["status"] = "CTA_IDENTITY_CONFLICT"
        report["reason"] = "PROFILE_ID_OR_USERNAME_MISMATCH"
        return report
    report["profile_fields_verified"] = True
    raw = profile.get("website")
    host = website_host(raw)
    if host:
        report.update({
            "website_present": True,
            "observed_website_host": host,
            "status": "PROFILE_WEBSITE_PRESENT_TARGET_NOT_VERIFIED",
            "reason": "WEB_LINK_FIELD_ONLY_NO_LANDING_OR_PRODUCT_CHECK",
        })
    else:
        report["reason"] = ("PROFILE_WEBSITE_FIELD_ABSENT_OR_UNUSABLE"
                            if not raw else "PROFILE_WEBSITE_SCHEME_OR_HOST_UNSAFE")
    return report


def main() -> int:
    report = probe(expected_pin=os.getenv("CAPTAPRONTO_EXPECTED_IG_ID", "").strip())
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print("CAPTAPRONTO_CTA_PROFILE_READONLY: " + json.dumps(report, ensure_ascii=False))
    # UNKNOWN is not approval, but unavailable Meta should not undo an
    # otherwise safe independent code change in the trusted workflow.
    return 0 if report["status"] == "PROFILE_WEBSITE_PRESENT_TARGET_NOT_VERIFIED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
