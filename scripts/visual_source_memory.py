"""Conservative, evidence-linked source quarantine for one CAPTAPRONTO motor.

Read-only memory. Four historical internally rejected scenes and three later
CLIP-flagged sources are excluded from new automated discovery. Quarantine
is NOT a human aesthetic decision, a license verdict or a publication release.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
ACCOUNT = "@metodocaptapronto"
SOURCE_MEMORY_FILE = "content/visual_source_quarantine_v1.json"
HISTORICAL_NEGATIVES_FILE = "content/visual_qa_calibration_v1.json"


class SourceMemoryError(ValueError):
    pass


def canonical_source_page(raw: str) -> str:
    """Strict exact-path identity: do not let query/fragment bypass a blocked source."""
    if not isinstance(raw, str):
        raise SourceMemoryError("Source URL missing.")
    url = urlsplit(raw.strip())
    if (url.scheme != "https" or url.username is not None or url.password is not None
            or url.port is not None or url.query or url.fragment):
        raise SourceMemoryError("Untrusted source URL.")
    host = (url.hostname or "").lower()
    if host == "wordpress.org":
        if not re.fullmatch(r"/photos/photo/[a-z0-9]+/?", url.path):
            raise SourceMemoryError("Unexpected WordPress source path.")
        return "https://wordpress.org" + url.path.rstrip("/") + "/"
    if host == "commons.wikimedia.org":
        if not url.path.startswith("/wiki/File:") or len(url.path) <= len("/wiki/File:"):
            raise SourceMemoryError("Unexpected Commons source path.")
        return "https://commons.wikimedia.org" + url.path
    raise SourceMemoryError("Unknown photographic source host.")


def _read(root: Path, name: str) -> dict:
    path = root / name
    if not path.is_file():
        raise SourceMemoryError("Visual source memory missing: " + name)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SourceMemoryError("Visual source memory is not valid JSON.") from exc
    if not isinstance(data, dict):
        raise SourceMemoryError("Visual source memory must be an object.")
    return data


def load_visual_source_vetoes(root: Path = ROOT) -> dict:
    """Reject corrupted memory; do NOT fall back to an empty denylist."""
    old = _read(root, HISTORICAL_NEGATIVES_FILE)
    fresh = _read(root, SOURCE_MEMORY_FILE)
    if (old.get("project_id") != "CAPTAPRONTO_ONE_ENGINE_EXCLUSIVO"
            or old.get("account") != ACCOUNT
            or fresh.get("schema_version") != 1
            or fresh.get("project_id") != "CAPTAPRONTO_ONE_ENGINE_EXCLUSIVO"
            or fresh.get("account") != ACCOUNT
            or fresh.get("purpose") != "CONSERVATIVE_SOURCE_QUARANTINE_NOT_ART_APPROVAL"):
        raise SourceMemoryError("Source-memory project or account mismatch.")
    reference = old.get("negative_observation_source") or {}
    archive = fresh.get("evidence") or {}
    if (reference.get("github_run_id") != 44423560182
            or reference.get("github_artifact_id") != 14482349208
            or archive.get("workflow_run_id") != 44506199051
            or archive.get("artifact_id") != 14519332518):
        raise SourceMemoryError("Source-memory provenance is missing or altered.")
    historic = old.get("negative_observations")
    quarantine = fresh.get("quarantined")
    if not isinstance(historic, list) or len(historic) != 4:
        raise SourceMemoryError("Four historic source decisions are required.")
    if not isinstance(quarantine, list) or len(quarantine) != 3:
        raise SourceMemoryError("Three newly flagged source records are required.")
    pages = set()
    hashes = set()
    for case in historic + quarantine:
        old_label = case.get("expert_label")
        if case in historic and (
                old_label != "REJECTED_SCENE_CONTEXT"
                or case.get("observed_diagnostic") != "REVIEW_REQUIRED"):
            raise SourceMemoryError("Historic label was changed.")
        if case in quarantine and (
                case.get("status") != "QUARANTINED_VISUAL_RISK"
                or case.get("reason") != "VISUAL_SCENE_RISK"):
            raise SourceMemoryError("Diagnostic flag cannot be silently promoted to approval.")
        page = canonical_source_page(case.get("source_page"))
        digest = case.get("source_sha256", case.get("smoke_source_sha256"))
        if (not isinstance(digest, str)
                or not re.fullmatch(r"[0-9a-f]{64}", digest)
                or page in pages or digest in hashes):
            raise SourceMemoryError("Repeated or invalid source evidence.")
        pages.add(page)
        hashes.add(digest)
    return {
        "blocked_pages": pages,
        "historic_rejections": len(historic),
        "diagnostic_quarantine": len(quarantine),
        "can_publish": False,
        "can_sign_visual_release": False,
    }


def veto_source(candidate: dict, memory: dict) -> bool:
    """Unknown/invalid source pages are not eligible for automated production."""
    if not isinstance(candidate, dict):
        return True
    try:
        page = canonical_source_page(candidate.get("source_page"))
    except (SourceMemoryError, ValueError):
        return True
    return page in memory["blocked_pages"]
