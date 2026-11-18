"""Offline end-to-end contract test using an actual newly encoded JPEG.

Approval assertions here prove only schema/integrity enforcement, never
substitute for a real person's visual review of production artwork.
"""
from __future__ import annotations

import json
import tempfile
import unittest
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import publisher
from scripts import stage_approved_carousel as premium


class RealPremiumFixtureTests(unittest.TestCase):
    def test_single_image_full_integrity_and_staging_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            day = "2026-11-19"
            media_dir = root / "content" / "approved_media" / day
            media_dir.mkdir(parents=True)
            filepath = media_dir / "slide_01.jpg"
            Image.new("RGB", (2160, 2700), (235, 232, 223)).save(
                filepath, format="JPEG", quality=89
            )
            digest = premium.git_blob_hash(filepath.read_bytes())
            batch = {
                "schema_version": 1,
                "batch_id": "CAPTAPRONTO-PREMIUM-2026-11-19-V1",
                "post_id": "captapronto-2026-11-19-001",
                "date": day,
                "account": "@metodocaptapronto",
                "status": "HUMAN_APPROVED",
                "media_type": "IMAGE",
                "expected_sequence": 48,
                "caption_count": 1,
                "caption": ("Captação profissional exige critério.\n\n"
                            "Registrar fatos verificáveis facilita o trabalho conjunto.\n\n"
                            "Conheça o CAPTAPRONTO. Link na bio ✅\n\n"
                            "#captaçãodeimóveis #metodocaptapronto"),
                "slide_files": [{"index": 1,
                                 "path": f"content/approved_media/{day}/slide_01.jpg",
                                 "git_blob_sha": digest}],
                "editorial": {
                    "blueprint_id": "individual-01",
                    "pillar": "posicionamento",
                    "series_id": "duas-leituras",
                    "visual_family": "editorial",
                    "objective": "share",
                    "topic_id": "parceria-corretor",
                    "layout_id": "material-macro",
                },
                "human_review": {
                    "decision": "APPROVED",
                    "review_reference": "SYNTHETIC_CI_FIXTURE_NOT_USER_APPROVAL",
                    "reviewed_at": "2026-11-19T07:00:00-03:00",
                },
                "design_qa": {
                    key: True for key in (
                        "mobile_360px", "text_alignment", "safe_margins",
                        "optical_balance", "proportions_4x5", "brand_logo",
                        "spelling", "rights_review"
                    )
                },
                "factual_review": {"status": "VERIFIED", "unsupported_claims": False},
            }
            manifest_path = root / "content" / "approved_batches" / f"{day}.json"
            manifest_path.parent.mkdir(parents=True)
            manifest_path.write_text(json.dumps(batch, ensure_ascii=False), encoding="utf-8")
            real_load = premium.load_json
            records = {}

            def load_fixture(path, default):
                if path == manifest_path:
                    return deepcopy(batch)
                if path == premium.QUEUE_PATH:
                    return {"posts": []}
                if path == premium.PUBLISHED_PATH:
                    return {"published": {}}
                if path == premium.INFLIGHT_PATH:
                    return {"inflight": {}}
                if path == premium.REGISTRY_PATH:
                    return {"items": []}
                if path == premium.EDITORIAL_PATH:
                    return {"sequence": 48, "history": []}
                if path == premium.REFRESH_PATH:
                    return {}
                return real_load(path, default)

            with (
                patch.object(premium, "ROOT", root),
                patch.object(premium, "DRY_RUN", False),
                patch.object(premium, "datetime") as clock,
                patch.object(premium, "load_json", side_effect=load_fixture),
                patch.object(premium, "save_json", side_effect=lambda path, data: records.update({
                    str(path): deepcopy(data)
                })),
                patch("publisher.resolve_instagram_user",
                      return_value=("ig-synthetic", "metodocaptapronto")),
                patch("publisher.assert_no_existing_publication_today"),
                patch("scripts.stage_approved_carousel.assert_ig_numeric_binding"),
                patch("carousel_renderer._upload",
                      return_value="https://res.cloudinary.com/test/only-approved.jpg"),
                patch.object(publisher, "DRY_RUN", False),
            ):
                clock.now.return_value = datetime.fromisoformat("2026-11-19T10:00:00-03:00")
                self.assertEqual(len(premium.validate_batch(batch)), 1)
                self.assertEqual(premium.stage(), 0)
                queue = next(value for path, value in records.items()
                             if path.endswith("content/queue.json"))
                registry = next(value for path, value in records.items()
                                if path.endswith("content/media_registry.json"))
                self.assertEqual(len(queue["posts"]), 1)
                self.assertEqual(queue["posts"][0]["media_type"], "IMAGE")
                self.assertEqual(queue["posts"][0]["publish_at"], "2026-11-19T19:00:00-03:00")
                self.assertFalse(any(path.endswith("content/editorial_state.json")
                                     for path in records))
                by_url = {
                    item["image_url"]: item for item in registry["items"]
                }
                publisher.validate_queue(
                    queue, publisher.approved_assets(), by_url, set()
                )
                broken = deepcopy(batch)
                broken["slide_files"][0]["git_blob_sha"] = "f" * 40
                with self.assertRaisesRegex(ValueError, "adulterada"):
                    premium.validate_batch(broken)


if __name__ == "__main__":
    unittest.main()
