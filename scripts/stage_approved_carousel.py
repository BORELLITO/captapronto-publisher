"""Stage one explicitly approved six-slide carousel. No Instagram POST/DELETE here.

Inputs are versioned Git blobs approved by the user. DRY_RUN never uploads
or modifies queue, registry, approval state or publication ledger.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import date, datetime, datetime as stable_datetime, timedelta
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
from scripts.release_guard import (  # noqa: E402
    ReleaseHold, check_automated_release, load_visual_review, assert_ig_numeric_binding,
)

TZ = ZoneInfo("America/Sao_Paulo")
BATCH_PATH = ROOT / "content/approved_batches/2026-11-18.json"  # historical regression fixture


def batch_path_for_date(day: str) -> Path:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) or date.fromisoformat(day).isoformat() != day:
        raise ValueError("Data editorial inválida.")
    return ROOT / "content" / "approved_batches" / f"{day}.json"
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
    """Validate dated premium media; tests do not constitute human approval."""
    target = str(batch.get("date") or "")
    batch_path_for_date(target)
    media_type = str(batch.get("media_type") or "").upper()
    sequence = batch.get("expected_sequence")
    batch_id = str(batch.get("batch_id") or "")
    automated = batch.get("status") == "AUTO_QA_APPROVED"
    if (batch.get("status") not in {"HUMAN_APPROVED", "AUTO_QA_APPROVED"}
            or batch.get("account") != "@metodocaptapronto"
            or batch.get("post_id") != f"captapronto-{target}-001"
            or not re.fullmatch(r"CAPTAPRONTO-PREMIUM-\d{4}-\d{2}-\d{2}-V[1-9]\d*", batch_id)
            or not batch_id.startswith(f"CAPTAPRONTO-PREMIUM-{target}-")
            or type(sequence) is not int or sequence < 0
            or media_type not in {"IMAGE", "CAROUSEL"}
            or media_type != ("IMAGE" if sequence % 2 == 0 else "CAROUSEL")
            or batch.get("caption_count") != 1):
        raise ValueError("Manifesto difere da data, conta, aprovação ou alternância.")
    if target != "2026-11-18":
        editorial = batch.get("editorial") or {}
        required = {"blueprint_id", "pillar", "series_id", "visual_family", "objective", "topic_id", "layout_id"}
        if not isinstance(editorial, dict) or not all(
            isinstance(editorial.get(key), str) and editorial[key].strip() for key in required
        ):
            raise ValueError("Novo lote exige briefing editorial individual.")
        from scripts.editorial_brief import ANGLES, LAYOUTS
        topic = next((item for item in ANGLES if item[0] == editorial.get("topic_id")), None)
        if topic is None or editorial.get("layout_id") not in {item[0] for item in LAYOUTS}:
            raise ValueError("Tema ou composição não constam do acervo editorial auditado.")
        if editorial.get("pillar") != topic[1] or editorial.get("series_id") != topic[2]:
            raise ValueError("Pilar/série incompatível com o assunto real do briefing.")
        if automated:
            from scripts.auto_premium import validate_generated_manifest
            validate_generated_manifest(batch)
        else:
            approval = batch.get("human_review") or {}
            if (approval.get("decision") != "APPROVED"
                    or not str(approval.get("review_reference") or "").strip()
                    or not str(approval.get("reviewed_at") or "").strip()):
                raise ValueError("Novo lote precisa de aprovação visual humana rastreável.")
        design = batch.get("design_qa") or {}
        checks = ("mobile_360px", "text_alignment", "safe_margins", "optical_balance",
                  "proportions_4x5", "brand_logo", "spelling", "rights_review")
        if not all(design.get(key) is True for key in checks):
            raise ValueError("Checklist visual/editorial premium incompleto.")
        facts = batch.get("factual_review") or {}
        if facts.get("status") != "VERIFIED" or facts.get("unsupported_claims") is not False:
            raise ValueError("Conteúdo sem auditoria factual ou com alegações não comprovadas.")
    slides = batch.get("slide_files") or []
    allowed_counts = {1} if media_type == "IMAGE" else {5, 6}
    if len(slides) not in allowed_counts or [s.get("index") for s in slides] != list(range(1, len(slides) + 1)):
        raise ValueError("Post único exige 1 arte; carrossel exige 5 ou 6 slides ordenados.")
    if not isinstance(batch.get("caption"), str) or not batch["caption"].strip():
        raise ValueError("Uma legenda complementar obrigatória.")
    if any(k in batch for k in ("slide_captions", "captions", "captions_by_slide")):
        raise ValueError("Proibidas legendas separadas para slides.")
    result = []
    image_hashes = set()
    for item in slides:
        relative = Path(str(item.get("path") or ""))
        if (relative.is_absolute() or ".." in relative.parts
                or relative.suffix.lower() not in {".jpg", ".jpeg"}
                or relative.parent.as_posix() != f"content/approved_media/{target}"):
            raise ValueError("Arte fora da biblioteca datada do lote.")
        path = ROOT / relative
        raw = path.read_bytes()
        if git_blob_hash(raw) != item.get("git_blob_sha"):
            raise ValueError(f"Arte adulterada após aprovação: {path.name}")
        sha256 = hashlib.sha256(raw).hexdigest()
        if sha256 in image_hashes:
            raise ValueError("Slides binariamente idênticos.")
        image_hashes.add(sha256)
        with Image.open(path) as img:
            img.verify()
        with Image.open(path) as img:
            if img.size != (2160, 2700) or img.format != "JPEG":
                raise ValueError(f"Arte não é JPEG 2160x2700: {path.name}")
        result.append((path, sha256))
    return result


def approved_publish_at(config: dict, target_date: str, now: datetime | None = None) -> str:
    """Select researched slot; for late approvals use next feasible candidate.

    A late-approval fallback is not called the statistically best posting time.
    If all windows ended, fail closed (no backdated scheduling).
    """
    policy = (config.get("cadence") or {}).get("time_policy") or {}
    fallback = str(policy.get("fallback_slot") or "19:00")
    candidates = sorted(set(str(v) for v in policy.get("candidate_windows") or []))
    chosen = str(policy.get("current_slot") or "")
    if policy.get("selected_for_date") != target_date or chosen not in candidates:
        chosen = fallback
    try:
        target = stable_datetime.fromisoformat(f"{target_date}T{chosen}:00-03:00")
    except ValueError as exc:
        raise ValueError("Horário de publicação inválido.") from exc
    if target.utcoffset() != timedelta(hours=-3):
        raise ValueError("Fuso horário de publicação inesperado.")
    if now is not None:
        current = now.astimezone(TZ)
        if current.date().isoformat() == target_date:
            min_preparation = current + timedelta(minutes=8)
            if target < min_preparation:
                available = []
                for slot in candidates:
                    try:
                        candidate = stable_datetime.fromisoformat(f"{target_date}T{slot}:00-03:00")
                    except ValueError as exc:
                        raise ValueError(f"Janela candidata inválida: {slot}") from exc
                    if candidate >= min_preparation:
                        available.append(candidate)
                if not available:
                    raise ValueError("TODAY_WINDOWS_EXHAUSTED: última janela editorial do dia já passou.")
                target = min(available)
    return target.isoformat()


def stage() -> int:
    now = datetime.now(TZ)
    path = batch_path_for_date(now.date().isoformat())
    if not path.is_file():
        print(f"NO_APPROVED_BATCH: {now.date().isoformat()} — sem mídia aprovada, não publicar.")
        return 0
    batch = load_json(path, {})
    images = validate_batch(batch)
    config = load_config()
    if batch.get("status") == "AUTO_QA_APPROVED" and not DRY_RUN:
        try:
            check_automated_release(
                config, batch, images, load_visual_review(ROOT, batch["date"])
            )
        except ReleaseHold as exc:
            print(f"AUTO_PREMIUM_RELEASE_HOLD: {exc}; nenhuma mídia enviada.")
            return 0
    publish_at = approved_publish_at(config, batch["date"])
    post_id = batch["post_id"]
    caption = batch["caption"].strip()
    caption_fingerprint = hashlib.sha256(" ".join(caption.lower().split()).encode("utf-8")).hexdigest()[:16]
    media_digest = hashlib.sha256("|".join(sha for _p, sha in images).encode("ascii")).hexdigest()
    visual_fingerprint = "approved-art-sha256:" + media_digest
    print(f"PREMIUM_ASSETS_VALIDATED: {post_id}, {len(images)} image(s), 1 caption, digest={media_digest[:16]}")
    if DRY_RUN:
        print("DRY_RUN: no Cloudinary uploads, Instagram writes or state changes.")
        return 0
    ledger = load_json(PUBLISHED_PATH, {"published": {}})
    if post_id in ledger.get("published", {}):
        print("Already published: no staging.")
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
    try:
        publish_at = approved_publish_at(config, batch["date"], now=now)
    except ValueError as exc:
        if str(exc).startswith("TODAY_WINDOWS_EXHAUSTED"):
            print(f"PREMIUM_DEFERRED: {exc}; nenhuma publicação disparada.")
            return 0
        raise
    if publish_at != approved_publish_at(config, batch["date"]):
        print(f"LATE_APPROVAL_CATCHUP: próxima janela viável {publish_at}, não declarar melhor horário comprovado.")

    inflight = load_json(INFLIGHT_PATH, {"inflight": {}})
    if post_id in (inflight.get("inflight") or {}):
        raise ValueError(
            "UNKNOWN_REMOTE_STATE: tentativa anterior registrada; "
            "staging e uploads bloqueados até reconciliação."
        )
    queue = load_json(QUEUE_PATH, {"posts": []})
    existing = [p for p in queue.get("posts", []) if p.get("id") == post_id]
    if len(existing) > 1:
        raise ValueError("ID duplicado na fila, bloquear.")
    if existing:
        if existing[0].get("status") == "READY_USER_APPROVED":
            if existing[0].get("editorial", {}).get("visual_fingerprint") == visual_fingerprint:
                print("Approved batch already staged; no duplicate upload.")
                return 0
            raise ValueError("Conflito entre lotes aprovados.")
        if existing[0].get("status") != batch.get("legacy_replaced_status") or existing[0].get("enabled", True):
            raise ValueError("Recusar substituição de publicação ativa ou estado inesperado.")
    else:
        from scripts.editorial_brief import effective_editorial_state
        state = effective_editorial_state(
            load_json(EDITORIAL_PATH, {"sequence": 0, "history": []}),
            queue, ledger,
        )
        if batch["expected_sequence"] != state.get("sequence"):
            raise ValueError("Sequência não confere com o ciclo REMOTO confirmado.")
    registry_snapshot = load_json(REGISTRY_PATH, {"items": []})
    sha_set = {digest for _path, digest in images}
    if any(item.get("approved_sha256") in sha_set and item.get("post_id") != post_id
           for item in registry_snapshot.get("items", [])):
        raise ValueError("Mídia já usada em outra publicação; anti-repetição ativo.")
    history = load_json(EDITORIAL_PATH, {"history": []}).get("history", [])
    if any(entry.get("visual_fingerprint") == visual_fingerprint and entry.get("id") != post_id
           for entry in history):
        raise ValueError("Composição visual repetida no histórico.")
    if batch["date"] != "2026-11-18":
        current = batch["editorial"]
        if any(entry.get("topic_id") == current["topic_id"] for entry in history[-12:]):
            raise ValueError("Tema repetido nas últimas 12 publicações.")
        if any(entry.get("layout_id") == current["layout_id"] for entry in history[-3:]):
            raise ValueError("Composição repetida nas últimas 3 publicações.")

    # Read-only Meta verification: never upload a new batch if account already posted today.
    from publisher import resolve_instagram_user, assert_no_existing_publication_today
    ig_id, username = resolve_instagram_user()
    if username.lstrip("@").lower() != "metodocaptapronto":
        raise ValueError("Conta Instagram alvo não corresponde ao CAPTAPRONTO.")
    assert_ig_numeric_binding(ig_id, os.getenv("CAPTAPRONTO_EXPECTED_IG_ID"))
    assert_no_existing_publication_today(ig_id, now.date(), ledger.get("published", {}))

    from carousel_renderer import _upload
    registry = registry_snapshot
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
            "approved": True,
            "quality_score": 9 if batch.get("status") == "HUMAN_APPROVED" else None,
            "media_type": "approved_premium_media", "post_id": post_id,
            "approval_id": batch["batch_id"], "approved_sha256": sha,
            "resampled_from": batch.get("original_dimensions"),
            "origin": ("human-approved-original-art" if batch.get("status") == "HUMAN_APPROVED"
                       else "independently-reviewed-licensed-photo-art"),
            "approval_class": ("HUMAN" if batch.get("status") == "HUMAN_APPROVED"
                               else "INDEPENDENTLY_SIGNED_VISUAL_RELEASE"),
        })
    if len(urls) != len(images) or len(set(urls)) != len(images):
        raise ValueError("URLs do carrossel duplicadas/incompletas.")
    context = batch.get("editorial") or {}
    roles = ["single"] if batch["media_type"] == "IMAGE" else (
        ["cover", "context", "tension", "interpretation", "turn", "cta"] if len(images) == 6
        else ["cover", "context", "tension", "turn", "cta"])
    editorial = {
        **((existing[0].get("editorial") or {}) if existing else {}),
        **context,
        "brand": "CAPTAPRONTO", "account": "@metodocaptapronto",
        "sequence": batch["expected_sequence"], "blueprint_id": context.get("blueprint_id", "premium-field-6-2026-11-18"),
        "pillar": context.get("pillar", "pratica"), "format": context.get("format", "editorial"),
        "content_format": batch["media_type"].lower(),
        "visual_family": context.get("visual_family", "premium-documental"),
        "asset_id": batch["batch_id"], "base_asset_id": batch["batch_id"],
        "slide_roles": roles,
        "slide_count": len(images), "caption_unit_count": 1, "content_unit_id": post_id,
        "visual_fingerprint": visual_fingerprint,
        "caption_fingerprint": caption_fingerprint,
        "approved_batch_id": batch["batch_id"],
        "generated_by": "automated_premium_batch" if batch.get("status") == "AUTO_QA_APPROVED" else "human_approved_batch",
        "quality_score": 9, "asset_width": 2160, "asset_height": 2700,
    }
    new_post = {
        "id": post_id, "enabled": True, "status": "READY_USER_APPROVED",
        "publish_at": publish_at,
        "media_type": batch["media_type"], "image_url": urls[0],
        "media_items": urls, "caption": caption, "editorial": editorial,
        "visual_approval": "APPROVED_BY_AUTOMATED_QA" if batch.get("status") == "AUTO_QA_APPROVED" else "APPROVED_BY_USER",
    }
    validate_content_unit(new_post, config)
    registry = merge_media_registry(registry, entries)
    validate_post(new_post, {}, config, registry)
    queue["posts"] = [new_post if p.get("id") == post_id else p for p in queue["posts"]]
    if not existing:
        queue["posts"].append(new_post)
    # A sequência editorial acompanha somente a publicação REMOTA confirmada.
    # Um lote preparado que não for publicado não deve consumir o próximo formato.
    refresh = load_json(REFRESH_PATH, {})
    if refresh.get("post_id") == post_id:
        refresh["status"] = "COMPLETED"
        refresh["new_visual_fingerprint"] = visual_fingerprint
        refresh["superseded_by_approved_batch"] = batch["batch_id"]
        refresh["confirmed_at"] = now.isoformat()
    archive = ROOT / "archive" / batch["date"][:4] / batch["date"][5:7] / post_id / "manifest.json"
    manifest = {
        "post_id": post_id, "scheduled_for": new_post["publish_at"],
        "status": "PREPARED", "media_type": batch["media_type"],
        "caption": caption, "image_urls": urls,
        "visual_fingerprint": visual_fingerprint,
        "caption_fingerprint": caption_fingerprint,
        "approval_id": batch["batch_id"],
        "drive_backup_folder_id": batch.get("drive_folder_id"),
        "drive_sync_status": "PENDING_VERIFICATION" if batch.get("drive_folder_id") else "NOT_CONFIGURED",
        "source_native_4k": False,
    }
    # Persist the approved batch; the Publisher must still confirm PUBLISHED via Meta.
    save_json(REGISTRY_PATH, registry)
    save_json(QUEUE_PATH, queue)
    save_json(archive, manifest)
    if refresh:
        save_json(REFRESH_PATH, refresh)
    print(f"PREMIUM_STAGED: {post_id} / {len(images)} image(s) / 1 caption / {publish_at}, NOT published.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(stage())
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(f"PREMIUM_STAGING_BLOCKED: {exc}", file=sys.stderr)
        raise SystemExit(1)
