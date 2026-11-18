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


    visual_config_path = ROOT / "content" / "editorial_config.json"
    try:
        visual_config = json.loads(visual_config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"configuração visual inválida: {exc}")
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
