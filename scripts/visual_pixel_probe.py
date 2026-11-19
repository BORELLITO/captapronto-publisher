"""Independent *diagnostic* pixel inspection for CAPTAPRONTO image sourcing.

Runs ONNX CLIP text and vision encoders via FastEmbed on CPU. It can flag scene
mismatches, but can NEVER approve art, sign a release, certify trademarks or
claim that commercial/photo/personality rights have been fully reviewed.

Production policy remains PUBLISH_HOLD. This is a separate read-only observer:
no GitHub writes, no Cloudinary, no Meta, no access to HMAC credentials.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGE_MODEL = "Qdrant/clip-ViT-B-32-vision"
TEXT_MODEL = "Qdrant/clip-ViT-B-32-text"
ENGINE = "captapronto-pixel-probe-clip-v1"
# Historical audit: at 0.012, 0/4 rejected scene photos were flagged;
# at 0.04 the same archived scores flag 4/4. This raises diagnostic
# sensitivity ONLY, with unknown false-positive rate and NO approval rights.
RISK_MARGIN = 0.04

# Short English prompts match CLIP's original English-centric training.
POSITIVE_SCENES = {
    "office desk": (
        "A photograph of an office desk with notebook and pen used for professional field notes.",
        "A simple work table with paper documents, pen and notebook in an office.",
    ),
    "notebook": (
        "A close-up photograph of a paper notebook with handwritten notes and a pen.",
        "A blank paper notepad on a neat office table.",
    ),
    "desk": (
        "A quiet professional desk with notepad and paper for organizing real estate contacts.",
        "A work surface with stationary notebook and pen.",
    ),
    "door": (
        "A close photograph of a normal modern residential house entrance door.",
        "A practical residential doorway in a modest house.",
    ),
    "house": (
        "An ordinary contemporary residential house exterior photographed on a sunny day.",
        "A small residential building facade with windows, garage and entrance.",
    ),
    "residential": (
        "An ordinary residential housing street with modern everyday homes.",
        "A modern suburban residential building facade.",
    ),
    "street": (
        "An ordinary residential urban street in warm weather with private home entrances.",
        "A neighborhood street with everyday residential buildings and normal houses.",
    ),
}

RISK_SCENES = {
    "astronomy": (
        "A photo of the Milky Way, outer space stars and galaxies.",
        "An astronomy photograph of a star field or a colorful nebula.",
    ),
    "miniature": (
        "A photograph of small decorative miniature toy houses, a model of a village.",
        "A photograph of a toy dollhouse or holiday miniature architecture.",
    ),
    "snow": (
        "A snowy winter street with roofs covered in snow.",
        "A snow-covered European village with cold winter landscape.",
    ),
    "landmark": (
        "A historic tourist landmark or monument in a famous city.",
        "An ornate old European palace, castle, cathedral or tourist destination.",
    ),
    "flowers": (
        "A flower pot or large orchid plant is the main subject of this photograph.",
        "A bouquet of colorful flowers and plants as the main subject of the picture.",
    ),
    "advertisement": (
        "An advertisement prominently shows a brand logo or product label.",
        "A technology product advertisement with a recognizable commercial logo.",
    ),
    "people": (
        "A portrait photograph showing a person's face as the main subject.",
        "A group of people photographed at an event.",
    ),
    "food": (
        "A plate of food on a restaurant table.",
        "A close-up photograph of coffee beans and a cup of coffee.",
    ),
    "religious": (
        "A church, mosque or cathedral with religious architecture.",
        "A religious temple exterior and decorated historic sacred facade.",
    ),
    "computer_workstation": (
        "A software developer desk with a large computer monitor showing programming code.",
        "An office desk with laptop and two computer screens, cables and electronics.",
    ),
    "welcome_sign": (
        "Close-up photo of a large WELCOME sign painted on a white wooden board.",
        "A decorative Welcome sign attached to a doorway.",
    ),
    "ornate_historic_door": (
        "A tall ornate wooden cathedral door surrounded by ancient stone carvings and statues.",
        "A historic church or palace entrance with elaborate stone architecture.",
    ),
    "barn_padlock": (
        "An old rusty padlock hanging from a metal latch on a weathered barn door.",
        "A metal security lock on an ancient rough wooden barn gate.",
    ),
    "commercial_push_door": (
        "Close-up of commercial storefront glass doors with a PUSH sign and brass handles.",
        "An office or shop entry door with a sign saying PUSH near the handle.",
    ),
    "elevator_door": (
        "An ornate metal elevator door inside a historic building.",
        "Decorated elevator doors with embossed metal panels in a public building.",
    ),
}

# Clear policy separation: this threshold is just a *flag* criterion.
# No diagnostic score grants approval; a missing flag does not prove absence of logos.
MAX_SOURCE_PHOTOS = 8
MAX_IMAGE_BYTES = 18_000_000
# Independent metadata cross-check supplements CLIP, never substitutes pixel review.
KNOWN_SCENE_MISMATCHES = (
    "welcome sign", "lisbon", "portugal", "barn", "padlock",
    "ancient door", "cathedral", "computer monitor", "two monitors",
    "software developer", "programming", "coding workstation",
    "elevator", "lift door", "push", "storefront", "commercial door",
)


def sha256_image(path: Path) -> str:
    if not path.is_file() or path.stat().st_size > MAX_IMAGE_BYTES or path.stat().st_size <= 0:
        raise ValueError("Pixel probe: source photo missing or oversized.")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cosine(a, b) -> float:
    if len(a) != len(b) or not a:
        raise ValueError("Embeddings incompatible or empty.")
    dot = sum(float(x) * float(y) for x, y in zip(a, b))
    norma = math.sqrt(sum(float(x) * float(x) for x in a))
    normb = math.sqrt(sum(float(y) * float(y) for y in b))
    if not (norma > 0 and normb > 0 and math.isfinite(dot)):
        raise ValueError("Non-finite CLIP embedding.")
    return dot / (norma * normb)


def compare_embedding(image_embedding, text_embeddings: dict[str, list],
                      family: str, margin: float = RISK_MARGIN) -> dict:
    """Classify *potential* scene risk based on true pixel-text similarity."""
    if family not in POSITIVE_SCENES:
        return {
            "finding": "REVIEW_REQUIRED",
            "reason": "UNRECOGNIZED_SCENE_FAMILY",
            "preferred_similarity": None,
            "top_risk_similarity": None,
            "top_risk": None,
        }
    positives = [cosine(image_embedding, text_embeddings[p]) for p in POSITIVE_SCENES[family]]
    risks = {
        name: max(cosine(image_embedding, text_embeddings[p]) for p in phrases)
        for name, phrases in RISK_SCENES.items()
    }
    preferred = max(positives)
    risk_name, risk_sim = max(risks.items(), key=lambda x: x[1])
    if risk_sim >= preferred - margin:
        return {
            "finding": "FLAGGED_FOR_REVIEW",
            "reason": "VISUAL_SCENE_RISK",
            "preferred_similarity": round(preferred, 5),
            "top_risk_similarity": round(risk_sim, 5),
            "top_risk": risk_name,
        }
    return {
        "finding": "REVIEW_REQUIRED",
        "reason": "PIXEL_SCORE_IS_NOT_APPROVAL",
        "preferred_similarity": round(preferred, 5),
        "top_risk_similarity": round(risk_sim, 5),
        "top_risk": risk_name,
    }


def all_prompts() -> list[str]:
    entries = [
        sentence for group in POSITIVE_SCENES.values() for sentence in group
    ] + [sentence for group in RISK_SCENES.values() for sentence in group]
    return list(dict.fromkeys(entries))


def embed_actual_photos(paths: list[Path], *, model_cache: Path) -> tuple[list, dict]:
    """Load models lazily; unit tests never download or import ONNX models."""
    from fastembed import ImageEmbedding, TextEmbedding
    prompts = all_prompts()
    model_cache.mkdir(parents=True, exist_ok=True)
    text = TextEmbedding(model_name=TEXT_MODEL, cache_dir=str(model_cache))
    vision = ImageEmbedding(model_name=IMAGE_MODEL, cache_dir=str(model_cache))
    texts = list(text.embed(prompts))
    images = list(vision.embed([str(p) for p in paths]))
    if len(texts) != len(prompts) or len(images) != len(paths):
        raise ValueError("ONNX model returned an incomplete batch.")
    return images, {p: list(vector) for p, vector in zip(prompts, texts)}


def audit_smoke_report(smoke: list[dict], root: Path,
                       *, inference=embed_actual_photos, cache: Path) -> dict:
    if not isinstance(smoke, list) or not smoke or len(smoke) > 3:
        raise ValueError("Pixel probe requires one or two smoke formats.")
    samples = []
    for entry in smoke:
        if entry.get("status") != "SMOKE_ONLY_NO_APPROVAL_NO_PUBLICATION":
            raise ValueError("Pixel probe is limited to explicitly non-publishing smoke tests.")
        paths = entry.get("source_local_paths") or []
        families = entry.get("scene_families") or []
        pages = entry.get("source_pages") or []
        titles = entry.get("source_titles") or [""] * len(paths)
        if not paths or not (len(paths) == len(families) == len(pages) == len(titles)):
            raise ValueError("Source photographs must be present and mapped to scene families.")
        if len(paths) > MAX_SOURCE_PHOTOS:
            raise ValueError("Excessive number of images.")
        for index, (file_name, family, page, title) in enumerate(zip(paths, families, pages, titles), 1):
            rel = Path(file_name)
            if rel.is_absolute() or ".." in rel.parts or rel.suffix.lower() not in {".jpg", ".jpeg"}:
                raise ValueError("Invalid relative source photograph path.")
            p = (root / rel).resolve()
            if not p.is_relative_to(root.resolve()):
                raise ValueError("Source photograph escaped ROOT.")
            sha = sha256_image(p)
            samples.append({
                "post_id": str(entry["post_id"]),
                "source_photo_index": index,
                "path": rel.as_posix(),
                "source_sha256": sha,
                "source_page": str(page),
                "source_title": str(title)[:180],
                "family": str(family),
                "absolute_path": p,
            })
    image_embs, text_embs = inference(
        [s["absolute_path"] for s in samples], model_cache=cache
    )
    if len(image_embs) != len(samples):
        raise ValueError("Missing image embeddings.")
    observations = []
    for image_emb, sample in zip(image_embs, samples):
        scored = compare_embedding(list(image_emb), text_embs, sample["family"])
        title_norm = " ".join(sample["source_title"].lower().replace("_", " ").split())
        matches = [term for term in KNOWN_SCENE_MISMATCHES if term in title_norm]
        if matches:
            scored = {
                **scored,
                "finding": "FLAGGED_FOR_REVIEW",
                "reason": "METADATA_SCENE_CONFLICT",
                "metadata_match": matches,
            }
        observations.append({
            **{k: v for k, v in sample.items() if k != "absolute_path"},
            **scored,
            "model": f"{IMAGE_MODEL} + {TEXT_MODEL}",
        })
    return {
        "schema_version": 1,
        "engine": ENGINE,
        "status": "DIAGNOSTIC_ONLY_NEVER_AUTO_APPROVED",
        "findings": observations,
        "flagged_count": sum(v["finding"] == "FLAGGED_FOR_REVIEW" for v in observations),
        "review_required_count": len(observations),
        "can_publish": False,
        "can_sign_visual_release": False,
        "rights_and_personality_review": "UNKNOWN_NOT_REVIEWED",
        "trademark_review": "UNKNOWN_NOT_REVIEWED",
        "full_rendered_art_review": "UNKNOWN_NOT_REVIEWED",
        "limitation": (
            "CLIP comparisons are probabilistic pixel signals, not a reliable "
            "human-quality visual or legal clearance of final slides."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--smoke", type=Path,
                        default=ROOT / "reports/auto_live_smoke/report.json")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "reports/auto_live_smoke/visual_pixel_probe.json")
    parser.add_argument("--cache", type=Path,
                        default=Path(os.getenv("FASTEMBED_CACHE_PATH", "/tmp/captapronto-fastembed")))
    args = parser.parse_args()
    try:
        smoke = json.loads(args.smoke.read_text(encoding="utf-8"))
        report = audit_smoke_report(smoke, args.root, cache=args.cache)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("PIXEL_PROBE_RESULT: " + json.dumps({
            "status": report["status"], "sources": len(report["findings"]),
            "flagged": report["flagged_count"], "publish": False,
        }))
        return 0
    except Exception as exc:
        print(f"PIXEL_PROBE_UNAVAILABLE: {type(exc).__name__}: {str(exc)[:200]}")
        return 2  # An unavailable diagnostic is never approval.


if __name__ == "__main__":
    sys.exit(main())
