"""CAPTAPRONTO: originality and human-copy release gates (standard library + Pillow).

No model guesses or changing post IDs are considered evidence of originality.
New imagery must have a unique *source* SHA-256 and an audited scene fingerprint.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

from PIL import Image

class CreativeIntegrityError(ValueError):
    pass

def normalize(text: str) -> str:
    plain = unicodedata.normalize("NFKD", str(text or ""))
    plain = "".join(c for c in plain if not unicodedata.combining(c)).casefold()
    return " ".join(re.findall(r"[a-z0-9]+", plain))

def copy_digest(text: str) -> str:
    return hashlib.sha256(normalize(text).encode("utf-8")).hexdigest()

def editorial_core(caption: str) -> str:
    parts = [p.strip() for p in caption.strip().split("\n\n") if p.strip()]
    # Ignore hashtags and branded CTA: they are allowed to remain recognizable.
    parts = [p for p in parts if not p.startswith("#") and "link na bio" not in normalize(p)]
    return " ".join(parts[:2])

def scene_dhash(image: Image.Image) -> str:
    """64-bit scene signature based on the photographic part, not headline/footer."""
    w, h = image.size
    crop = image.convert("RGB").crop((0, int(h * 0.42), w, int(h * 0.93)))
    pixels = list(crop.resize((9, 8), Image.Resampling.LANCZOS).convert("L").getdata())
    bits = 0
    for y in range(8):
        for x in range(8):
            bits = (bits << 1) | int(pixels[y * 9 + x] > pixels[y * 9 + x + 1])
    return f"{bits:016x}"

def distance(first: str, second: str) -> int:
    try:
        return (int(first, 16) ^ int(second, 16)).bit_count()
    except (TypeError, ValueError) as exc:
        raise CreativeIntegrityError("Fingerprint visual inválido.") from exc

def verify_premium_golden_set(root: Path, manifest: dict) -> int:
    images = manifest.get("images") or []
    if manifest.get("status") != "HUMAN_APPROVED_VISUAL_REFERENCE" or len(images) != 6:
        raise CreativeIntegrityError("Golden Set sem seis referências humanas aprovadas.")
    sha_seen, scene_seen = set(), []
    for index, item in enumerate(images, start=1):
        file = root / item["path"]
        if file.resolve().is_relative_to((root / "content/golden_set").resolve()) is False:
            raise CreativeIntegrityError("Caminho do Golden Set fora da pasta protegida.")
        data = file.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != item["sha256"] or digest in sha_seen:
            raise CreativeIntegrityError(f"Golden Set #{index}: SHA inválido ou repetido.")
        sha_seen.add(digest)
        with Image.open(file) as image:
            width, height = image.size
            if (width, height) != (item["width"], item["height"]):
                raise CreativeIntegrityError(f"Golden Set #{index}: dimensão divergente.")
            if abs(width / height - 0.8) > 0.002:
                raise CreativeIntegrityError(f"Golden Set #{index}: não é 4:5.")
            scene = scene_dhash(image)
            if scene != item["scene_dhash"]:
                raise CreativeIntegrityError(f"Golden Set #{index}: cena diferente da aprovada.")
            if any(distance(scene, earlier) <= 10 for earlier in scene_seen):
                raise CreativeIntegrityError(f"Golden Set #{index}: fundo muito semelhante a outro slide.")
            scene_seen.append(scene)
    return len(images)

def check_human_caption(
    caption: str, artwork_texts: list[str], existing_captions: list[str] | None = None,
    emoji_limit: int = 1
) -> None:
    if caption != caption.strip() or "\r" in caption or "\t" in caption:
        raise CreativeIntegrityError("Legenda com caracteres ou margens desorganizados.")
    if "\n\n\n" in caption or "  " in caption or re.search(r"[!?]{2,}|\.{3,}|\s+[,;:.!?]", caption):
        raise CreativeIntegrityError("Legenda com pontuação ou espaçamento excessivo.")
    parts = caption.split("\n\n")
    if not (3 <= len(parts) <= 5) or any(not p.strip() for p in parts):
        raise CreativeIntegrityError("Legenda exige 3 a 5 blocos, com apenas uma linha vazia entre eles.")
    if not parts[-1].startswith("#") or any("#" in p for p in parts[:-1]):
        raise CreativeIntegrityError("Hashtags devem ficar somente no último bloco.")
    if any(not re.search(r"[.!?][\uFE0F\U0001F300-\U0001FAFF]*$", p) for p in parts[:-1]):
        raise CreativeIntegrityError("Parágrafos precisam terminar com pontuação natural.")
    if sum(1 for c in caption if ord(c) >= 0x1F300 or 0x2600 <= ord(c) <= 0x27BF) > emoji_limit:
        raise CreativeIntegrityError("Excesso de emojis na legenda.")
    core = normalize(editorial_core(caption))
    if len(core) < 70 or len(core) > 900:
        raise CreativeIntegrityError("Texto editorial curto demais ou excessivo.")
    for fragment in artwork_texts:
        art = normalize(fragment)
        if len(art) >= 18 and (art in core or core in art):
            raise CreativeIntegrityError("Legenda está copiando a frase da arte; deve complementá-la.")
    for earlier in existing_captions or []:
        old = normalize(editorial_core(earlier))
        if old and (core == old or SequenceMatcher(None, core, old).ratio() >= 0.86):
            raise CreativeIntegrityError("Legenda igual ou muito semelhante a uma já usada.")

def check_novel_concept_source(
    blueprint_id: str, asset: dict, history: list[dict], ledger: dict,
    excluding_post_id: str | None = None
) -> None:
    prior = [x for x in history + ledger.get("records", [])
             if str(x.get("id") or x.get("post_id") or "") != str(excluding_post_id or "")]
    used_blueprints = {str(x.get("blueprint_id") or "") for x in prior}
    used_assets = {str(x.get("base_asset_id") or x.get("asset_id") or "") for x in prior}
    if blueprint_id in used_blueprints:
        raise CreativeIntegrityError(f"Pauta '{blueprint_id}' já usada. Exigir ideia editorial inédita.")
    if asset["id"] in used_assets:
        raise CreativeIntegrityError(f"Imagem-base '{asset['id']}' já utilizada. Não recircular background.")
    digest = str(asset.get("source_sha256") or "").strip().lower()
    phash = str(asset.get("scene_dhash") or "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", digest) or not re.fullmatch(r"[0-9a-f]{16}", phash):
        raise CreativeIntegrityError("Nova foto exige SHA-256 da fonte e dHash da cena, não ID inventado.")
    past_hashes = {str(x.get("source_sha256") or "").lower() for x in prior}
    past_phashes = [str(x.get("scene_dhash") or "").lower() for x in prior if x.get("scene_dhash")]
    if digest in past_hashes or any(distance(phash, old) <= 10 for old in past_phashes):
        raise CreativeIntegrityError("Background duplicado ou visualmente semelhante ao histórico.")

def record_for_post(post: dict, source: dict) -> dict:
    editorial = post["editorial"]
    return {
        "post_id": post["id"],
        "blueprint_id": editorial["blueprint_id"],
        "base_asset_id": source["id"],
        "source_sha256": source.get("source_sha256"),
        "scene_dhash": source.get("scene_dhash"),
        "visual_fingerprint": editorial["visual_fingerprint"],
        "caption_fingerprint": editorial["caption_fingerprint"],
        "caption_core_sha256": copy_digest(editorial_core(post["caption"])),
        "caption": post["caption"],
        "headline": editorial.get("headline", ""),
        "status": "PREPARED",
    }
