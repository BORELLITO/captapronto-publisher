"""Read-only review dossier for actual dated CAPTAPRONTO JPEGs.

Produces contact sheet and unsigned request; never approves, signs or publishes.
This is a handoff to a genuinely independent reviewer, not that reviewer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.release_guard import REVIEW_CHECKS, approved_image_digest  # noqa: E402


def build_review_dossier(root: Path, day: str, output: Path) -> dict:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        raise ValueError("Data inválida.")
    from datetime import date
    try:
        if date.fromisoformat(day).isoformat() != day:
            raise ValueError("Data inválida.")
    except ValueError as exc:
        raise ValueError("Data inválida.") from exc
    batch_file = root / "content" / "approved_batches" / f"{day}.json"
    batch = json.loads(batch_file.read_text(encoding="utf-8"))
    # Use the exact production validator, but temporarily point it at the
    # checkout provided to this read-only tool (tests may use temporary roots).
    from scripts import stage_approved_carousel as staging
    original = staging.ROOT
    try:
        staging.ROOT = root
        images = staging.validate_batch(batch)
    finally:
        staging.ROOT = original
    if batch.get("status") != "AUTO_QA_APPROVED":
        raise ValueError("Dossiê independente é exclusivo de lote AUTO não aprovado.")
    output.mkdir(parents=True, exist_ok=True)
    width, height, pad, header = 360, 450, 16, 50
    cols = 2 if len(images) > 1 else 1
    rows = (len(images) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (width + pad) + pad, rows * (height + header + pad) + pad), "#F5F1E9")
    draw = ImageDraw.Draw(sheet)
    rows_data = []
    for idx, (path, sha) in enumerate(images):
        x = pad + (idx % cols) * (width + pad)
        y = pad + (idx // cols) * (height + header + pad)
        with Image.open(path) as img:
            thumb = ImageOps.fit(img.convert("RGB"), (width, height), method=Image.Resampling.LANCZOS)
            sheet.paste(thumb, (x, y + header))
        draw.text((x, y + 8), f"SLIDE {idx+1} - NOT APPROVED", fill="#101719")
        rows_data.append({"index": idx + 1, "filename": path.name, "sha256": sha,
                          "size": [2160, 2700]})
    contact = output / "review_contact_sheet.jpg"
    sheet.save(contact, "JPEG", quality=90, optimize=True)
    unsigned = {
        "status": "PENDING_INDEPENDENT_VISUAL_REVIEW",
        "release_signature_sha256": None,
        "account": batch["account"],
        "post_id": batch["post_id"],
        "batch_id": batch["batch_id"],
        "media_digest_sha256": approved_image_digest(images),
        "caption_sha256": hashlib.sha256(batch["caption"].encode("utf-8")).hexdigest(),
        "caption": batch["caption"],
        "media": rows_data,
        "checks": {name: None for name in REVIEW_CHECKS},
        "reviewer_class": None,
        "review_reference": None,
        "reviewed_at": None,
        "source_proof": None,
        "limitations": [
            "Thumbnail is only a navigation aid; inspect each original JPEG at 2160x2700.",
            "Inspect photo-topic relevance, truthful copy, privacy, trademarks and exact license attribution.",
            "Review evidence must come from a separate reviewer; the generator cannot self-approve.",
            "Do not treat PENDING status or generated JSON as approval.",
        ],
    }
    (output / "review_request.json").write_text(
        json.dumps(unsigned, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return {"status": unsigned["status"], "count": len(images),
            "digest": unsigned["media_digest_sha256"], "output": str(output)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", required=True)
    parser.add_argument("--out", default="reports/visual_review_request")
    args = parser.parse_args()
    result = build_review_dossier(ROOT, args.date, ROOT / args.out)
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
