"""Real-photo full-scale editorial smoke test. NEVER writes approved content or posts to Meta."""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.auto_premium_design import render_approved_media, make_frames
from scripts.auto_premium_sources import DEFAULT_TERMS, SEARCH_TERMS, download_photograph, search_sources, load_usable_photographs
from scripts.editorial_brief import effective_editorial_state, make_brief, next_available_day


def read_json(path: Path, default: dict) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def main() -> int:
    queue = read_json(ROOT / "content/queue.json", {"posts": []})
    published = read_json(ROOT / "state/published.json", {"published": {}})
    state = effective_editorial_state(
        read_json(ROOT / "content/editorial_state.json", {"sequence": 0, "history": []}),
        queue, published
    )
    config = read_json(ROOT / "content/editorial_config.json", {})
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    start = next_available_day(today + timedelta(days=1), queue, published)
    if start is None:
        raise RuntimeError("Sem data livre para uma simulação.")
    outputs = []
    seen_source_ids = set()
    for offset, sequence in enumerate([state["sequence"], state["sequence"] + 1]):
        test_date = start + timedelta(days=offset)
        sim_state = {"sequence": sequence, "history": state.get("history", [])}
        brief = make_brief(test_date, sim_state, queue, published, config)
        needed = 1 if brief["media_type"] == "IMAGE" else 3
        candidates = search_sources(
            SEARCH_TERMS.get(brief["topic_pillar"], DEFAULT_TERMS), seen_source_ids,
            needed, test_date.isoformat()
        )
        sources, photos = load_usable_photographs(candidates, needed, download_photograph)
        seen_source_ids.update(s["id"] for s in sources)
        try:
            preview_dir = ROOT / "reports/auto_live_smoke" / brief["media_type"].lower()
            preview_dir.mkdir(parents=True, exist_ok=True)
            local_source_files = []
            for number, photo in enumerate(photos, 1):
                source_file = preview_dir / f"source_photo_{number:02d}.jpg"
                photo.save(source_file, format="JPEG", quality=89, optimize=True)
                local_source_files.append(
                    str(source_file.relative_to(ROOT))
                )
            slides, checks = render_approved_media(
                brief, photos, preview_dir
            )
        finally:
            for photo in photos:
                photo.close()
        if not slides or not all(result.get("geometry_passed") for result in checks):
            raise RuntimeError("Renderização com fotos reais não passou nos testes.")
        outputs.append({
            "date": test_date.isoformat(), "post_id": brief["post_id"],
            "format": brief["media_type"], "topic_id": brief["topic_id"],
            "source_pages": [s["source_page"] for s in sources],
            "source_titles": [s["title"] for s in sources],
            "scene_families": [s.get("scene_family") for s in sources],
            "source_local_paths": local_source_files,
            "source_sha256": [
                hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
                for p in local_source_files
            ],
            "layout_id": brief["visual"]["layout_id"],
            "licenses": [s["license_name"] for s in sources],
            "preview_paths": [str(Path(s["path"]).relative_to(ROOT)) for s in slides],
            "preview_sha256": [
                hashlib.sha256(Path(s["path"]).read_bytes()).hexdigest()
                for s in slides
            ],
            "expected_frames": make_frames(brief),
            "checks": checks,
            "status": "SMOKE_ONLY_NO_APPROVAL_NO_PUBLICATION",
        })
    report = ROOT / "reports" / "auto_live_smoke" / "report.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(outputs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("AUTO_LIVE_SMOKE_PASSED: " + json.dumps([
        {"format": out["format"], "count": len(out["preview_paths"]), "sources": len(out["source_pages"])}
        for out in outputs
    ]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
