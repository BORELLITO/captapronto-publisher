"""Independent release contract for CAPTAPRONTO, not a second publisher.

A generated AUTO_QA_APPROVED manifest is NOT proof of artistic review.
This file is read-only and never creates endorsements, uploads or posts.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
from pathlib import Path


class ReleaseHold(ValueError):
    pass


REVIEW_CHECKS = (
    "rendered_image_inspected", "mobile_readability", "safe_margins",
    "text_not_clipped", "optical_balance", "brand_logo",
    "claim_sources", "rights_and_personality", "non_repetition",
)


def approved_image_digest(images: list[tuple[Path, str]]) -> str:
    if not images or len({digest for _, digest in images}) != len(images):
        raise ReleaseHold("Mídia vazia ou repetida.")
    if any(not re.fullmatch(r"[0-9a-f]{64}", digest) for _, digest in images):
        raise ReleaseHold("Hash de mídia inválido.")
    return hashlib.sha256("|".join(digest for _, digest in images).encode("ascii")).hexdigest()


def check_automated_release(config: dict, batch: dict,
                            images: list[tuple[Path, str]],
                            review: dict | None = None) -> None:
    """Fail closed before Cloudinary or Meta writes; a visual review must be separate."""
    if batch.get("status") != "AUTO_QA_APPROVED":
        return  # Historical HUMAN_APPROVED has its own existing approval gate.
    if batch.get("account") != "@metodocaptapronto":
        raise ReleaseHold("PUBLISH_HOLD: conta do lote automático divergente.")
    policy = config.get("auto_publication") or {}
    if policy.get("enabled") is not True or policy.get("release_state") != "VERIFIED":
        raise ReleaseHold("PUBLISH_HOLD: produtor automático não liberado para publicação.")
    if not isinstance(review, dict):
        raise ReleaseHold("PUBLISH_HOLD: ausência de laudo visual independente da mídia real.")
    if (review.get("status") != "APPROVED"
            or review.get("post_id") != batch.get("post_id")
            or review.get("batch_id") != batch.get("batch_id")
            or review.get("account") != "@metodocaptapronto"
            or review.get("media_digest_sha256") != approved_image_digest(images)):
        raise ReleaseHold("PUBLISH_HOLD: laudo visual não corresponde aos hashes do lote.")
    caption = str(batch.get("caption") or "")
    caption_hash = hashlib.sha256(caption.encode("utf-8")).hexdigest()
    if review.get("caption_sha256") != caption_hash:
        raise ReleaseHold("PUBLISH_HOLD: legenda alterada após revisão.")
    if review.get("reviewer_class") not in {"human_verifiable", "independent_visual_provider"}:
        raise ReleaseHold("PUBLISH_HOLD: origem da revisão visual não reconhecida.")
    if not all(str(review.get(k) or "").strip() for k in (
        "review_reference", "reviewed_at", "source_proof",
    )):
        raise ReleaseHold("PUBLISH_HOLD: ausência de evidência de revisão independente.")
    checks = review.get("checks") or {}
    if not all(checks.get(k) is True for k in REVIEW_CHECKS):
        raise ReleaseHold("PUBLISH_HOLD: revisão visual/factual/direitos incompleta.")
    if (review.get("automated_generator") is True
            or review.get("review_reference") == "SELF_ATTESTED"
            or review.get("source_proof") == "GENERATED_FROM_GEOMETRY_ONLY"):
        raise ReleaseHold("PUBLISH_HOLD: autodeclaração do gerador não aprova estética.")
    signing_key = os.getenv("CAPTAPRONTO_VISUAL_RELEASE_HMAC_KEY", "")
    if len(signing_key) < 32:
        raise ReleaseHold("PUBLISH_HOLD: chave independente do revisor não configurada.")
    signature = review.get("release_signature_sha256")
    if not isinstance(signature, str) or not re.fullmatch(r"[0-9a-f]{64}", signature):
        raise ReleaseHold("PUBLISH_HOLD: laudo sem assinatura verificável.")
    signed_fields = {k: v for k, v in review.items() if k != "release_signature_sha256"}
    canonical = json.dumps(signed_fields, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    expected = hmac.new(signing_key.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise ReleaseHold("PUBLISH_HOLD: assinatura de aprovação inválida.")


def load_visual_review(root: Path, date: str) -> dict | None:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise ReleaseHold("Data de revisão inválida.")
    path = root / "content" / "visual_reviews" / f"{date}.json"
    if not path.is_file():
        return None
    result = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(result, dict):
        raise ReleaseHold("Laudo visual inválido.")
    return result


def assert_ig_numeric_binding(actual_id: str, expected_id: str | None) -> None:
    """Never send media to a token-selected account based on @username only."""
    if not expected_id or not re.fullmatch(r"[0-9]{8,25}", str(expected_id)):
        raise ReleaseHold("TARGET_IG_ID_MATCH: ID numérico verificado não configurado.")
    if not re.fullmatch(r"[0-9]{8,25}", str(actual_id)) or str(actual_id) != str(expected_id):
        raise ReleaseHold("TARGET_IG_ID_MATCH: conta numérica remota divergente.")
