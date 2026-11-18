"""Stage one explicitly approved six-slide carousel. No Instagram POST/DELETE here.

Inputs are versioned Git blobs approved by the user. DRY_RUN never uploads
or modifies queue, registry, approval state or publication ledger.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, datetime as stable_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from content_engine import (  # noqa: E402
    load_config, load_json, save_json, load_assets, validate_post,
    merge_media_registry,
)
from motor_guard import validate_content_unit  # noqa: E402

TZ = ZoneInfo("America/Sao_Paulo")
BATCH_PATH = ROOT / "content/approved_batches/2026-11-18.json"
QUEUE_PATH = ROOT / "content/queue.json"
REGISTRY_PATH = ROOT / "content/media_registry.json"
EDITORIAL_PATH = ROOT / "content/editorial_state.json"
PUBLISHED_PATH = ROOT / "state/published.json"
INFLIGHT_PATH = ROOT / "state/publishing.json"
REFRESH_PATH = ROOT / "content/refresh_request.json"
DRY_RUN = os.getenv("DRY_RUN", "false").lower() in {"1", "true", "yes"}


def git_blob_hash(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()


def validate_batch(batch: dict) -> list[tuple[Path, str]]:
    if (batch.get("status") != "HUMAN_APPROVED"
            or batch.get("account") != "@metodocaptapronto"
            or batch.get("media_type") != "CAROUSEL"
            or batch.get("caption_count") != 1
            or batch.get("expected_sequence") != 47
            or batch.get("post_id") != "captapronto-2026-11-18-001"):
        raise ValueError("Manifesto de aprovação não corresponde ao carrossel autorizado.")
    slides = batch.get("slide_files") or []
    if len(slides) != 6 or [item.get("index") for item in slides] != list(range(1, 7)):
        raise ValueError("Manifesto deve conter seis slides, na ordem autorizada.")
    if not isinstance(batch.get("caption"), str) or not batch["caption"].strip():
        raise ValueError("É obrigatória uma legenda complementar única.")
    if "slide_captions" in batch or "captions" in batch:
        raise ValueError("Legendas independentes por slide são proibidas.")
    result = []
    image_hashes = set()
    for item in slides:
        relative = Path(str(item.get("path") or ""))
        if (relative.is_absolute() or ".." in relative.parts
                or relative.suffix.lower() != ".jpg"
                or relative.parent.as_posix() != "content/approved_media/2026-11-18"):
            raise ValueError("Arquivo de arte fora da biblioteca de aprovação.")
        path = ROOT / relative
        raw = path.read_bytes()
        if git_blob_hash(raw) != item.get("git_blob_sha"):
            raise ValueError(f"Arte modificada em relação à aprovação: {path.name}")
        sha256 = hashlib.sha256(raw).hexdigest()
        if sha256 in image_hashes:
            raise ValueError("Duas imagens do carrossel são idênticas.")
        image_hashes.add(sha256)
        with Image.open(path) as img:
            img.verify()
        with Image.open(path) as img:
            if img.size != (2160, 2700):
                raise ValueError(f"Arte fora da dimensão de publicação: {path.name}")
        result.append((path, sha256))
    return result


def approved_publish_at(config: dict, target_date: str) -> str:
    """Use selected audience window only when researched for this date; 19h is fallback."""
    policy = (config.get("cadence") or {}).get("time_policy") or {}
    fallback = str(policy.get("fallback_slot") or "19:00")
    candidates = set(str(v) for v in policy.get("candidate_windows") or [])
    chosen = str(policy.get("current_slot") or "")
    if policy.get("selected_for_date") != target_date or chosen not in candidates:
        chosen = fallback
    target = stable_datetime.fromisoformat(f"{target_date}T{chosen}:00-03:00")
    if target.utcoffset().total_seconds() != -10800:
        raise ValueError("Fuso horário de publicação inesperado.")
    return target.isoformat()


def stage() -> int:
    batch = load_json(BATCH_PATH, {})
    images = validate_batch(batch)
    config = load_config()
    publish_at = approved_publish_at(config, batch["date"])
    post_id = batch["post_id"]
    caption = batch["caption"].strip()
    caption_fingerprint = hashlib.sha256(" ".join(caption.lower().split()).encode("utf-8")).hexdigest()[:16]
    media_digest = hashlib.sha256("|".join(sha for _p, sha in images).encode("ascii")).hexdigest()
    visual_fingerprint = "approved-art-sha256:" + media_digest
    now = datetime.now(TZ)
    print(f"PREMIUM_ASSETS_VALIDATED: {post_id}, 6 images, 1 caption, digest={media_digest[:16]}")
    if DRY_RUN:
        print("DRY_RUN: no Cloudinary uploads, Instagram writes or state changes.")
        return 0
    # Already-staged media remains idempotent; never re-upload after approval.
    current_queue = load_json(QUEUE_PATH, {"posts": []})
    already = [p for p in current_queue.get("posts", []) if p.get("id") == post_id]
    if len(already) == 1 and already[0].get("status") == "READY_USER_APPROVED":
        if already[0].get("editorial", {}).get("visual_fingerprint") == visual_fingerprint:
            print("Approved media already staged: keep current queue, never upload twice.")
            return 0
        raise ValueError("Approved media conflict: staged fingerprint differs.")
    if now.date().isoformat() != batch["date"]:
        print("Historical/future approval batch: no staging needed on this date.")
        return 0
    if now >= stable_datetime.fromisoformat(publish_at):
        print("BATCH_NOT_ELIGIBLE: janela adaptativa alcançada sem staging aprovado.", file=sys.stderr)
        return 1

    ledger = load_json(PUBLISHED_PATH, {"published": {}})
    inflight = load_json(INFLIGHT_PATH, {"inflight": {}})
    if post_id in ledger.get("published", {}):
        print("Already published: no staging.")
        return 0
    if (inflight.get("inflight", {}).get(post_id) or {}).get("status") in {"VERIFY_PENDING", "publishing"}:
        raise ValueError("Publicação remota em andamento: staging bloqueado.")
    queue = load_json(QUEUE_PATH, {"posts": []})
    existing = [p for p in queue.get("posts", []) if p.get("id") == post_id]
    if len(existing) != 1:
        raise ValueError("Exigir registro único para substituição visual segura.")
    if existing[0].get("status") == "READY_USER_APPROVED":
        if existing[0].get("editorial", {}).get("visual_fingerprint") == visual_fingerprint:
            print("Approved batch already staged; no duplicate upload.")
            return 0
        raise ValueError("Conflito: registro já aprovado usa fingerprint diferente.")
    if existing[0].get("status") != batch.get("legacy_replaced_status") or existing[0].get("enabled", True):
        raise ValueError("Recusar troca de publicação ativa ou com estado inesperado.")

    # Read-only Meta verification: never upload a new batch if account already posted today.
    from publisher import resolve_instagram_user, assert_no_existing_publication_today
    ig_id, username = resolve_instagram_user()
    if username.lstrip("@").lower() != "metodocaptapronto":
        raise ValueError("Conta Instagram alvo não corresponde ao CAPTAPRONTO.")
    assert_no_existing_publication_today(ig_id, now.date(), ledger.get("published", {}))

    from carousel_renderer import _upload
    registry = load_json(REGISTRY_PATH, {"items": []})
    existing_by_sha = {
        str(i.get("approved_sha256")): str(i.get("image_url"))
        for i in registry.get("items", [])
        if i.get("approval_id") == batch["batch_id"] and i.get("approved_sha256") and i.get("image_url")
    }
    urls = []
    entries = []
    for idx, (path, sha) in enumerate(images, 1):
        url = existing_by_sha.get(sha)
        if not url:
            url = _upload(path, f"captapronto/approved/{batch['date']}/{post_id}")
        if not url.startswith("https://"):
            raise ValueError("Cloudinary não retornou URL HTTPS.")
        urls.append(url)
        entries.append({
            "id": f"{batch['batch_id']}-slide-{idx}",
            "image_url": url, "width": 2160, "height": 2700,
            "approved": True, "quality_score": 9,
            "media_type": "approved_carousel_slide", "post_id": post_id,
            "approval_id": batch["batch_id"], "approved_sha256": sha,
            "resampled_from": [1122, 1402],
            "origin": "human-approved-original-art",
        })
    if len(urls) != 6 or len(set(urls)) != 6:
        raise ValueError("URLs do carrossel duplicadas/incompletas.")
    editorial = {
        **(existing[0].get("editorial") or {}),
        "brand": "CAPTAPRONTO", "account": "@metodocaptapronto",
        "sequence": 47, "blueprint_id": "premium-field-6-2026-11-18",
        "pillar": "pratica", "format": "editorial", "content_format": "carousel",
        "visual_family": "premium-documental",
        "asset_id": batch["batch_id"], "base_asset_id": batch["batch_id"],
        "slide_roles": ["cover", "context", "tension", "interpretation", "turn", "cta"],
        "slide_count": 6, "caption_unit_count": 1, "content_unit_id": post_id,
        "visual_fingerprint": visual_fingerprint,
        "caption_fingerprint": caption_fingerprint,
        "approved_batch_id": batch["batch_id"],
        "generated_by": "human_approved_batch",
        "quality_score": 9, "asset_width": 2160, "asset_height": 2700,
    }
    new_post = {
        "id": post_id, "enabled": True, "status": "READY_USER_APPROVED",
        "publish_at": publish_at,
        "media_type": "CAROUSEL", "image_url": urls[0],
        "media_items": urls, "caption": caption, "editorial": editorial,
        "visual_approval": "APPROVED_BY_USER",
    }
    validate_content_unit(new_post, config)
    registry = merge_media_registry(registry, entries)
    validate_post(new_post, {}, config, registry)
    queue["posts"] = [new_post if p.get("id") == post_id else p for p in queue["posts"]]
    editorial_state = load_json(EDITORIAL_PATH, {"sequence": 48, "history": []})
    editorial_state["history"] = [h for h in editorial_state.get("history", []) if h.get("id") != post_id]
    editorial_state["history"].append({"id": post_id, **editorial})
    editorial_state["sequence"] = max(int(editorial_state.get("sequence") or 0), 48)
    refresh = load_json(REFRESH_PATH, {})
    if refresh.get("post_id") == post_id:
        refresh["status"] = "COMPLETED"
        refresh["new_visual_fingerprint"] = visual_fingerprint
        refresh["superseded_by_approved_batch"] = batch["batch_id"]
        refresh["confirmed_at"] = now.isoformat()
    archive = ROOT / "archive" / "2026" / "11" / post_id / "manifest.json"
    manifest = {
        "post_id": post_id, "scheduled_for": new_post["publish_at"],
        "status": "PREPARED", "media_type": "CAROUSEL",
        "caption": caption, "image_urls": urls,
        "visual_fingerprint": visual_fingerprint,
        "caption_fingerprint": caption_fingerprint,
        "approval_id": batch["batch_id"],
        "drive_backup_folder_id": batch["drive_folder_id"],
        "source_native_4k": False,
    }
    # Persist the approved batch; the Publisher must still confirm PUBLISHED via Meta.
    save_json(REGISTRY_PATH, registry)
    save_json(QUEUE_PATH, queue)
    save_json(EDITORIAL_PATH, editorial_state)
    save_json(archive, manifest)
    if refresh:
        save_json(REFRESH_PATH, refresh)
    print(f"PREMIUM_STAGED: {post_id} / 6 slides / 1 caption / ready for {publish_at}, NOT published.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(stage())
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(f"PREMIUM_STAGING_BLOCKED: {exc}", file=sys.stderr)
        raise SystemExit(1)
