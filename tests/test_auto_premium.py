"""Offline regression tests for unattended licensed-photo premium production."""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from scripts.auto_premium import create_caption, generate_daily, validate_generated_manifest
from scripts.auto_premium_design import DesignQualityError, render_approved_media
from scripts.auto_premium_sources import candidate_from_api, license_allowed
from scripts import stage_approved_carousel as staging

ROOT = Path(__file__).resolve().parents[1]
LICENSE = "https://creativecommons.org/publicdomain/zero/1.0/"


def fake_source(index: int) -> dict:
    return {
        "id": f"{index:040x}",
        "title": f"Photographic architectural detail {index}",
        "source_page": f"https://commons.wikimedia.org/wiki/File:Photographic_detail_{index}.jpg",
        "download_url": "https://upload.wikimedia.org/fake/" + str(index) + ".jpg",
        "artist": "Commons contributor " + str(index),
        "license_name": "CC0", "license_url": LICENSE,
        "provider": "Wikimedia Commons", "width": 2400, "height": 2700,
    }


def simple_brief(day: str, seq: int, media_type: str) -> dict:
    return {
        "date": day, "post_id": f"captapronto-{day}-001",
        "expected_sequence": seq, "media_type": media_type,
        "topic_id": "parceria-corretor", "topic_pillar": "posicionamento",
        "series_id": "duas-leituras",
        "hook_draft": "Captação e negociação não são a mesma função",
        "factual_boundary": "Informações verificadas ajudam o corretor responsável no atendimento",
        "visual": {"layout_id": "material-macro"},
    }


class AutomatedPremiumTests(unittest.TestCase):
    def test_rejects_licenses_without_reuse_rights(self):
        meta = {"LicenseShortName": {"value": "CC BY-SA 4.0"},
                "LicenseUrl": {"value": "https://creativecommons.org/licenses/by-sa/4.0/"}}
        self.assertFalse(license_allowed(meta))
        meta = {"LicenseShortName": {"value": "CC0"},
                "LicenseUrl": {"value": LICENSE}}
        self.assertTrue(license_allowed(meta))
        page = {"title": "File:Office notebook.jpg", "imageinfo": [{
            "sha1": "a" * 40, "width": 3200, "height": 2100, "mime": "image/jpeg",
            "url": "https://upload.wikimedia.org/foo.jpg",
            "extmetadata": {**meta, "Artist": {"value": "<span>Photographer</span>"}}}]}
        found = candidate_from_api(page, set())
        self.assertEqual(found["artist"], "Photographer")
        self.assertIsNone(candidate_from_api(page, {"a" * 40}))
        self.assertIsNone(candidate_from_api({
            **page, "imageinfo": [{**page["imageinfo"][0], "url": "https://random.invalid/x.jpg"}]
        }, set()))

    def test_every_topic_has_unique_bounded_carousel_story(self):
        from scripts.editorial_brief import ANGLES
        from scripts.auto_premium_narrative import TOPIC_SCRIPT
        self.assertEqual({item[0] for item in ANGLES}, set(TOPIC_SCRIPT))
        first_headlines = []
        for topic_id, slides in TOPIC_SCRIPT.items():
            self.assertEqual(len(slides), 4, topic_id)
            self.assertEqual(len({part[0] for part in slides}), 4, topic_id)
            for headline, body in slides:
                self.assertTrue(8 <= len(headline) <= 85)
                self.assertTrue(12 <= len(body) <= 200)
            first_headlines.append(slides[0][0])
        self.assertEqual(len(first_headlines), len(set(first_headlines)))

    def test_original_editorial_renderer_has_one_or_six_files_with_safe_geometry(self):
        samples = [Image.new("RGB", (2350, 2600), color) for color in
                   [(118, 129, 139), (150, 157, 163), (180, 170, 160)]]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for media_type, seq, count in (("IMAGE", 48, 1), ("CAROUSEL", 49, 6)):
                brief = simple_brief("2026-11-19", seq, media_type)
                slides, layouts = render_approved_media(
                    brief, samples, root / media_type.lower()
                )
                self.assertEqual(len(slides), count)
                self.assertEqual(len(layouts), count)
                for slide in slides:
                    self.assertEqual(len(slide["git_blob_sha"]), 40)
                    with Image.open(slide["path"]) as opened:
                        self.assertEqual(opened.size, (2160, 2700))
                        self.assertEqual(opened.format, "JPEG")
                self.assertTrue(all(x["geometry_passed"] for x in layouts))
        for photo in samples:
            photo.close()

    def test_auto_caption_is_qualitative_attributed_and_single_unit(self):
        brief = simple_brief("2026-11-19", 48, "IMAGE")
        caption = create_caption(brief, [fake_source(1)])
        self.assertIn("Wikimedia Commons", caption)
        self.assertIn("CC0", caption)
        self.assertEqual(len(caption.split("\n\n")), 5)
        self.assertLess(len(caption), 2200)
        self.assertEqual(caption.count("#"), 2)

    def test_daily_generator_creates_new_manifest_without_automatic_human_claim(self):
        cfg = json.loads((ROOT / "content/editorial_config.json").read_text(encoding="utf-8"))
        self.assertTrue(cfg["auto_publication"]["enabled"])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "content").mkdir()
            (root / "state").mkdir()
            (root / "content/editorial_config.json").write_text(json.dumps(cfg), encoding="utf-8")
            (root / "content/editorial_state.json").write_text(
                json.dumps({"sequence": 48, "history": []}), encoding="utf-8"
            )
            (root / "content/queue.json").write_text('{"posts":[]}', encoding="utf-8")
            (root / "state/published.json").write_text('{"published":{}}', encoding="utf-8")
            sources = [fake_source(1)]
            with (
                patch("scripts.auto_premium.search_sources") as unused,
                patch("scripts.auto_premium.make_brief",
                      return_value={
                          **simple_brief("2026-11-19", 48, "IMAGE"),
                          "status": "BRIEF_ONLY_NOT_APPROVED",
                      }),
            ):
                def search(_terms, _blocked, required, _day):
                    self.assertEqual(required, 1)
                    return sources
                result = generate_daily(
                    root=root, current=datetime.fromisoformat("2026-11-19T08:15:00-03:00"),
                    search=search,
                    download=lambda _: Image.new("RGB", (2300, 2900), (104, 108, 111)),
                )
            self.assertEqual(result["status"], "AUTO_QA_APPROVED")
            manifest = root / "content/approved_batches/2026-11-19.json"
            self.assertTrue(manifest.exists())
            batch = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertNotIn("human_review", batch)
            self.assertEqual(batch["approval_mode"], "AUTOMATIC_CHECKS_NOT_HUMAN")
            self.assertEqual(batch["media_type"], "IMAGE")
            self.assertEqual(batch["expected_sequence"], 48)
            validate_generated_manifest(batch)
            with patch.object(staging, "ROOT", root):
                items = staging.validate_batch(batch)
                self.assertEqual(len(items), 1)
            # The generator may not touch the publication ledger or queue.
            self.assertEqual(json.loads((root / "state/published.json").read_text()),
                             {"published": {}})
            self.assertEqual(json.loads((root / "content/queue.json").read_text()),
                             {"posts": []})
            # Complete flow: automatic batch -> Cloudinary URL simulation -> queue ->
            # Publisher production validation, with no Meta POST.
            import publisher
            with (
                patch.object(staging, "ROOT", root),
                patch.object(staging, "DRY_RUN", False),
                patch.object(staging, "datetime") as clock,
                patch.object(staging, "QUEUE_PATH", root / "content/queue.json"),
                patch.object(staging, "REGISTRY_PATH", root / "content/media_registry.json"),
                patch.object(staging, "EDITORIAL_PATH", root / "content/editorial_state.json"),
                patch.object(staging, "PUBLISHED_PATH", root / "state/published.json"),
                patch.object(staging, "INFLIGHT_PATH", root / "state/publishing.json"),
                patch.object(staging, "REFRESH_PATH", root / "content/refresh_request.json"),
                patch.object(publisher, "DRY_RUN", False),
                patch("publisher.resolve_instagram_user", return_value=("fake-ig", "metodocaptapronto")),
                patch("publisher.assert_no_existing_publication_today"),
                patch("carousel_renderer._upload", return_value="https://res.cloudinary.com/test/verified.jpg"),
            ):
                clock.now.return_value = datetime.fromisoformat("2026-11-19T08:20:00-03:00")
                self.assertEqual(staging.stage(), 0)
                queue = json.loads((root / "content/queue.json").read_text(encoding="utf-8"))
                register = json.loads((root / "content/media_registry.json").read_text(encoding="utf-8"))
                registry = {x["image_url"]: x for x in register["items"]}
                self.assertEqual(queue["posts"][0]["visual_approval"], "APPROVED_BY_AUTOMATED_QA")
                self.assertEqual(queue["posts"][0]["editorial"]["generated_by"], "automated_premium_batch")
                publisher.validate_queue(queue, {}, registry, set())
                self.assertEqual(json.loads((root / "content/editorial_state.json").read_text())["sequence"], 48)
            # Idempotency: no source fetch or file regeneration after successful batch.
            again = generate_daily(root=root, current=datetime.fromisoformat("2026-11-19T08:30:00-03:00"),
                                   search=lambda *_: self.fail("should not call source"),
                                   download=lambda *_: self.fail("should not download"))
            self.assertEqual(again["status"], "BATCH_ALREADY_EXISTS")

    def test_auto_manifest_cannot_be_passed_off_as_human_or_unlicensed(self):
        batch = {"status": "AUTO_QA_APPROVED", "media_type": "IMAGE",
                 "automation": {"engine_version": "captapronto-auto-photo-editorial-v1",
                                "quality_gate": "GEOMETRY_AND_RIGHTS_PASSED"},
                 "source_licensing": [fake_source(1)],
                 "design_qa": {x: True for x in (
                     "mobile_360px", "text_alignment", "safe_margins",
                     "optical_balance", "proportions_4x5", "brand_logo",
                     "spelling", "rights_review",
                 )}}
        validate_generated_manifest(batch)
        batch["source_licensing"][0]["license_name"] = "All Rights Reserved"
        with self.assertRaisesRegex(Exception, "licença"):
            validate_generated_manifest(batch)


if __name__ == "__main__":
    unittest.main()
