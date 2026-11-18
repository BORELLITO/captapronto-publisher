"""Contact-sheet preview at realistic mobile width. Does NOT approve any slide."""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
MEDIA_ROOT = ROOT / "content" / "approved_media"
REPORT_ROOT = ROOT / "reports"


def select_day(explicit: str | None) -> str:
    if explicit:
        date.fromisoformat(explicit)
        if date.fromisoformat(explicit).isoformat() != explicit:
            raise ValueError("Data inválida.")
        return explicit
    days = sorted(p.name for p in MEDIA_ROOT.iterdir() if p.is_dir())
    if not days:
        raise ValueError("Não existem pastas de mídia para revisão.")
    return days[-1]


def contact_sheet(day: str, output: Path) -> dict:
    if not output.resolve().is_relative_to(REPORT_ROOT.resolve()):
        raise ValueError("Preview deve ficar em reports/.")
    folder = MEDIA_ROOT / day
    if not folder.is_dir() or folder.resolve().parent != MEDIA_ROOT.resolve():
        raise ValueError("Pasta de mídia inexistente ou inválida.")
    files = sorted(p for p in folder.glob("*.jpg") if p.is_file())
    if not 1 <= len(files) <= 6:
        raise ValueError("Revisão exige 1 até 6 imagens JPEG.")
    width, height = 360, 450
    gutter = 24
    columns = min(3, len(files))
    rows = (len(files) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * width + (columns + 1) * gutter,
                               rows * height + (rows + 1) * gutter), "#EFEDE8")
    for i, file in enumerate(files):
        with Image.open(file) as raw:
            if raw.size != (2160, 2700) or raw.format != "JPEG":
                raise ValueError(f"Formato não conforme: {file.name}")
            mobile = ImageOps.fit(raw.convert("RGB"), (width, height), method=Image.Resampling.LANCZOS)
        x = gutter + (i % columns) * (width + gutter)
        y = gutter + (i // columns) * (height + gutter)
        sheet.paste(mobile, (x, y))
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output, "JPEG", quality=90, optimize=True)
    return {
        "date": day, "images": [f.name for f in files],
        "mobile_width_px": width,
        "status": "VISUAL_REVIEW_REQUIRED",
        "note": "Prévia fiel reduzida ao tamanho mobile, não comprovação automática de simetria, texto ou aprovação.",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date")
    parser.add_argument("--output", default="reports/premium_mobile_contact_sheet.jpg")
    args = parser.parse_args()
    day = select_day(args.date)
    output = ROOT / args.output
    record = contact_sheet(day, output)
    (REPORT_ROOT / "premium_preview_report.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("PREMIUM_MOBILE_PREVIEW_ONLY: " + json.dumps(record, ensure_ascii=False))


if __name__ == "__main__":
    main()
