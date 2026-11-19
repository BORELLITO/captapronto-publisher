from __future__ import annotations

import fnmatch
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MANIFEST_PATH = ROOT / "motor_manifest.json"
CANONICAL_PYTHON_FILES = {
    "content_engine.py",
    "publisher.py",
    "carousel_renderer.py",
    "motor_guard.py",
}
FORBIDDEN_PATH_PATTERNS = (
    "*legacy*.py",
    "*old*.py",
    "*backup*.py",
    "*deprecated*.py",
    "*.bak",
    "*.disabled",
)
FORBIDDEN_PATH_OVERRIDE_VARS = (
    "EDITORIAL_CONFIG_PATH",
    "QUEUE_PATH",
    "EDITORIAL_STATE_PATH",
    "PUBLISHED_STATE_PATH",
    "MEDIA_REGISTRY_PATH",
    "STATE_PATH",
    "INFLIGHT_PATH",
)


def fail(message: str) -> None:
    raise SystemExit(f"CANONICAL MOTOR BLOCKED: {message}")


def load_manifest() -> dict:
    if not MANIFEST_PATH.is_file():
        fail("motor_manifest.json ausente")
    try:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"manifesto inválido: {exc}")
    if manifest.get("status") != "ACTIVE_CANONICAL":
        fail("manifesto não está ACTIVE_CANONICAL")
    if manifest.get("motor_id") != "captapronto-one-engine-v1":
        fail("motor_id não corresponde ao motor vigente")
    return manifest


def validate_content_unit(post: dict, config: dict) -> None:
    """One canonical Instagram publication owns exactly one caption, even with 6 slides."""
    policy = config.get("context_first_contract") or {}
    if (policy.get("active") is not True
            or policy.get("scope") != "post_not_slide"
            or policy.get("carousel_is_one_publication") is not True
            or policy.get("single_caption_per_post") is not True
            or policy.get("no_slide_captions") is not True):
        raise ValueError("Contrato editorial CONTEXT_FIRST inativo ou inconsistente.")

    post_id = str(post.get("id") or "").strip()
    media_type = str(post.get("media_type") or "").upper().strip()
    caption = post.get("caption")
    if not post_id or media_type not in {"IMAGE", "CAROUSEL"}:
        raise ValueError("Publicação sem ID ou formato editorial reconhecido.")
    if not isinstance(caption, str) or not caption.strip():
        raise ValueError("Cada publicação exige exatamente uma legenda textual.")
    if caption != caption.strip() or "\n\n\n" in caption:
        raise ValueError("Legenda precisa de espaçamento regular, sem linhas em branco excessivas.")
    if any(key in post for key in ("captions", "slide_captions", "captions_by_slide", "per_slide_captions")):
        raise ValueError("Carrossel não admite coleção de legendas por slide.")

    items = post.get("media_items")
    if items is not None and (not isinstance(items, list) or any(not isinstance(u, str) or not u.strip() for u in items)):
        raise ValueError("media_items deve ser uma lista de URLs válidas.")
    urls = items if items is not None else [post.get("image_url")]
    if len(urls) != len(set(urls)):
        raise ValueError("Uma publicação não pode repetir a mesma imagem entre slides.")
    if media_type == "CAROUSEL":
        bounds = config.get("carousel_rules") or {}
        minimum, maximum = int(bounds.get("min_slides", 5)), int(bounds.get("max_slides", 6))
        if not (minimum <= len(urls) <= maximum):
            raise ValueError("Carrossel exige quantidade canônica de slides em uma única publicação.")
        if urls[0] != post.get("image_url"):
            raise ValueError("A capa do carrossel deve ser o primeiro slide.")
    elif len(urls) != 1 or urls[0] != post.get("image_url"):
        raise ValueError("Post único deve conter exatamente uma imagem.")

    editorial = post.get("editorial") or {}
    if editorial.get("content_unit_id") and editorial["content_unit_id"] != post_id:
        raise ValueError("ID do conteúdo não corresponde ao ID da publicação.")
    if "caption_unit_count" in editorial and editorial["caption_unit_count"] != 1:
        raise ValueError("Uma publicação deve ter apenas uma legenda.")
    if "slide_count" in editorial and editorial["slide_count"] != len(urls):
        raise ValueError("Contagem de slides divergente do contexto editorial.")
    roles = editorial.get("slide_roles")
    if media_type == "CAROUSEL" and isinstance(roles, list) and len(roles) != len(urls):
        raise ValueError("Papéis dos slides não correspondem ao carrossel atual.")




def validate_account_isolation(manifest: dict, config: dict) -> None:
    """Protect the official account and the explicit profile exclusion."""
    canonical_account = "@metodocaptapronto"
    excluded_account = "@victorborelli.imoveis"
    if manifest.get("target_account") != canonical_account:
        fail("conta de destino do manifesto não é a conta canônica")
    if manifest.get("excluded_account") != excluded_account:
        fail("perfil excluído do manifesto incorreto ou ausente")
    if config.get("account") != canonical_account:
        fail("configuração editorial aponta para conta diferente da canônica")
    if manifest["target_account"] == manifest["excluded_account"]:
        fail("conta alvo não pode ser simultaneamente excluída")


def assert_canonical_motor() -> dict:
    manifest = load_manifest()

    for variable in FORBIDDEN_PATH_OVERRIDE_VARS:
        if os.getenv(variable):
            fail(f"override de caminho proibido: {variable}")

    expected_username = os.getenv("EXPECTED_INSTAGRAM_USERNAME")
    if expected_username and expected_username != manifest["target_account"].lstrip("@"):
        fail("conta de destino diferente da conta canônica")

    declared_motor = os.getenv("CAPTAPRONTO_MOTOR_ID")
    if declared_motor and declared_motor != manifest["motor_id"]:
        fail("CAPTAPRONTO_MOTOR_ID diferente do manifesto")

    python_files = {
        path.relative_to(ROOT).as_posix()
        for path in ROOT.glob("*.py")
    }
    if python_files != CANONICAL_PYTHON_FILES:
        fail(f"entrypoints Python fora da lista canônica: {sorted(python_files - CANONICAL_PYTHON_FILES)}")

    workflows_dir = ROOT / ".github" / "workflows"
    workflows = sorted(
        path.name
        for path in workflows_dir.iterdir()
        if path.is_file() and path.suffix in {".yml", ".yaml"}
    )
    if workflows != ["publish.yml"]:
        fail(f"workflows fora do único workflow canônico: {workflows}")

    for relative_path in manifest["canonical_config"]:
        if not (ROOT / relative_path).is_file():
            fail(f"arquivo canônico ausente: {relative_path}")

    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(ROOT).as_posix()
        if any(fnmatch.fnmatch(relative, pattern) for pattern in FORBIDDEN_PATH_PATTERNS):
            fail(f"artefato legado detectado: {relative}")

    workflow_text = (ROOT / manifest["canonical_workflow"]).read_text(encoding="utf-8")
    for required_step in (
        "python motor_guard.py",
        "python content_engine.py",
        "python publisher.py",
    ):
        if required_step not in workflow_text:
            fail(f"workflow sem etapa obrigatória: {required_step}")


    protocol = manifest.get("master_operational_protocol")
    if protocol and not (ROOT / protocol).is_file():
        fail("PROMPT MASTER V2 canônico ausente")
    visual_config_path = ROOT / "content" / "editorial_config.json"
    try:
        visual_config = json.loads(visual_config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"configuração visual inválida: {exc}")
    validate_account_isolation(manifest, visual_config)
    # A missing/corrupt rejection memory must never restore previously flagged photos.
    from scripts.visual_source_memory import load_visual_source_vetoes, SourceMemoryError
    try:
        source_memory = load_visual_source_vetoes(ROOT)
    except SourceMemoryError as exc:
        fail(f"fonte visual de quarentena inválida: {exc}")
    if source_memory["historic_rejections"] != 4 or source_memory["diagnostic_quarantine"] != 3:
        fail("memória de fontes visuais incompleta")
    # Evidence labels are immutable within each cohort: CI must never silently
    # promote prior smoke art into human-approved production artwork.
    from scripts.final_art_evidence import load_registry, EvidenceError
    try:
        _final_art_evidence = load_registry(ROOT)
    except EvidenceError as exc:
        fail(f"registro de evidência visual inválido: {exc}")
    if len(_final_art_evidence["smoke_cohorts"]) != 2:
        fail("registro de JPGs finais incompleto")
    auto_policy = visual_config.get("auto_publication") or {}
    approval_gate = (visual_config.get("visual_engine") or {}).get("production_approval_gate")
    if auto_policy.get("enabled") is True:
        if (auto_policy.get("release_state") != "VERIFIED"
                or approval_gate != "human_or_verified_automation"):
            fail("PUBLISH_HOLD: autopublicação sem release verificável não pode ser ativada")
    elif (auto_policy.get("release_state") == "PUBLISH_HOLD"
          and approval_gate != "human_approved_only"):
        fail("PUBLISH_HOLD exige aprovação humana no publisher")
    context = visual_config.get("context_first_contract") or {}
    if (context.get("current_state_read_before_creation") is not True
            or context.get("one_publication_per_day") is not True
            or context.get("caption_complements_full_carousel") is not True
            or context.get("caption_not_one_per_slide") is not True):
        fail("CONTEXT_FIRST deve consultar estado atual: um carrossel = um post = uma legenda.")

    brand_mark = ((visual_config.get("visual_rules") or {}).get("brand_mark") or {})
    required_brand_mark = {"required", "replace_date_counter", "no_background", "anchor"}
    if not required_brand_mark.issubset(brand_mark) or any(brand_mark.get(key) is not True for key in {"required", "replace_date_counter", "no_background"}):
        fail("contrato da logo discreta/transparente ausente ou inválido")
    renderer_text = (ROOT / "carousel_renderer.py").read_text(encoding="utf-8")
    if not (ROOT / "content" / "brand_avatar.png.b64").is_file():
        fail("asset da marca oficial CAPTAPRONTO ausente")
    if "def _official_brand_icon" not in renderer_text or "def _draw_discreet_logo" not in renderer_text:
        fail("renderizador sem logo CAPTAPRONTO oficial")
    if "number:02d" in renderer_text or "_footer(draw," in renderer_text:
        fail("contador de carrossel legado ainda participa do renderizador")
    if "/06" in renderer_text or re.search(r"\b\d{2}/\d{2}\b", renderer_text):
        fail("contador ou data de rodapé detectado no renderizador")

    print(f"Canonical motor guard passed: {manifest['motor_id']}")
    return manifest


if __name__ == "__main__":
    assert_canonical_motor()
