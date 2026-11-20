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
from scripts.auto_premium_sources import candidate_from_api, license_allowed, title_context_relevant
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

    def test_rejected_visual_sources_never_reappear_via_search_titles(self):
        # Actual bad examples observed in GitHub artifact 14476158668.
        for filename in (
            "Milky_Way_IR_Spitzer.jpg",
            "Entrée_Institut_de_France_23_quai_de_Conti.jpg",
            "Office_with_orchid.jpg",
        ):
            self.assertFalse(title_context_relevant(filename), filename)
        self.assertTrue(title_context_relevant(
            "Bohaterów Getta residential area in Tomaszów Mazowiecki.jpg"
        ))
        self.assertTrue(title_context_relevant("Office notebook and pen.jpg"))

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
                self.assertEqual(
                    [metric["source_photo_index"] for metric in layouts],
                    [0] if media_type == "IMAGE" else [0, 1, 2, None, None, None],
                )
                for result in layouts:
                    # Metrics are for headline + body; body must remain >=12 px
                    # when the 2160 px master is rendered at 360 px width.
                    self.assertGreaterEqual(result["typography"][-1]["font_size"], 72)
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

    def test_real_notebook_source_credit_has_whole_author_url_and_license(self):
        # Real 21-Nov preview previously exposed a 42-char cut:
        # "Copper pen lying on a notebook in focus, t".
        brief = {
            "topic_id": "processo-sem-notas",
            "hook_draft": "Memória não é método",
            "factual_boundary": "Uma nota objetiva permite retomar o contato com contexto",
        }
        source = {
            "title": "Copper pen lying on a notebook in focus, the rest blurry.",
            "artist": "soycelycruz",
            "license_name": "CC0",
            "provider": "WordPress Photo Directory",
            "source_page": "https://wordpress.org/photos/photo/2664712340/",
            "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        }
        caption = create_caption(brief, [source])
        self.assertIn(
            "soycelycruz (CC0) — https://wordpress.org/photos/photo/2664712340/ "
            "| https://creativecommons.org/publicdomain/zero/1.0/", caption
        )
        self.assertNotIn("in focus, t —", caption)
        self.assertNotIn("Copper pen lying", caption)
        self.assertIn("Fotografia ilustrativa, recortada e editada", caption)
        self.assertIn("não representa um imóvel anunciado.", caption)
        self.assertNotIn("Fotografias ilustrativas", caption)
        self.assertEqual(len(caption.split("\n\n")), 5)
        self.assertLess(len(caption), 2051)

    def test_multi_source_caption_has_plural_photo_note_without_chopped_title(self):
        brief = simple_brief("2026-11-19", 49, "CAROUSEL")
        source = fake_source(1)
        source["title"] = "A very long image description that should never be cut midword"
        sources = [{**source, "artist": f"Attribution Holder {n}",
                    "source_page": f"https://wordpress.org/photos/photo/123456789{n}/"}
                   for n in range(2)]
        caption = create_caption(brief, sources)
        self.assertIn("Fotografias ilustrativas, recortadas e editadas", caption)
        self.assertIn("não representam imóveis anunciados.", caption)
        self.assertNotIn("description that should", caption)
        self.assertIn("Attribution Holder 0", caption)
        self.assertIn("Attribution Holder 1", caption)
        self.assertEqual(len(caption.split("\n\n")), 5)

    def test_question_caption_keeps_question_without_double_punctuation(self):
        from scripts.editorial_brief import ANGLES
        item = next(a for a in ANGLES if a[0] == "preparo-documental")
        brief = {
            "topic_id": item[0], "hook_draft": item[3],
            "factual_boundary": item[4],
        }
        caption = create_caption(brief, [fake_source(1)])
        self.assertTrue(caption.startswith("O que você sabe antes de perguntar?\n\n"))
        self.assertNotIn("?.", caption)
        self.assertNotIn("!.", caption)
        self.assertNotIn("..", caption)
        self.assertIn("Registre pendências com a fonte correspondente", caption)
        self.assertNotIn("Uma captação responsável pede mais do que", caption)
        self.assertEqual(len(caption.split("\n\n")), 5)
        self.assertIn("CC0", caption)

    def test_all_24_editorial_topics_produce_distinct_contextual_captions(self):
        from scripts.editorial_brief import ANGLES
        captions = []
        for topic, pillar, series, hook, boundary, layout in ANGLES:
            caption = create_caption({
                "topic_id":topic, "hook_draft":hook, "factual_boundary":boundary,
            }, [fake_source(1)])
            self.assertLess(len(caption), 2051, topic)
            self.assertEqual(len(caption.split("\n\n")), 5, topic)
            self.assertNotIn("?.", caption, topic)
            self.assertNotIn("!.", caption, topic)
            self.assertNotIn("Uma captação responsável pede mais do que", caption, topic)
            self.assertIn(hook, caption, topic)
            captions.append(caption)
        self.assertEqual(len(captions), 24)
        self.assertEqual(len(set(captions)), 24)

    def test_unknown_editorial_topic_has_no_generic_fallback(self):
        with self.assertRaisesRegex(Exception, "microtexto editorial canônico"):
            create_caption({
                "topic_id": "unknown", "hook_draft": "Uma pergunta?",
                "factual_boundary": "Sem informação"
            }, [fake_source(1)])

    def test_daily_generator_creates_new_manifest_without_automatic_human_claim(self):
        cfg = json.loads((ROOT / "content/editorial_config.json").read_text(encoding="utf-8"))
        self.assertFalse(cfg["auto_publication"]["enabled"])
        # An isolated fixture may exercise *generation*, not production release.
        cfg["auto_publication"]["enabled"] = True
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
            # Deliberately do NOT fake independent visual review of a synthetic
            # image. A valid generated file must never reach Cloudinary/Meta
            # until a matching external visual review exists.
            with (
                patch.object(staging, "ROOT", root),
                patch.object(staging, "DRY_RUN", False),
                patch.object(staging, "datetime") as clock,
                patch("carousel_renderer._upload") as uploader,
            ):
                clock.now.return_value = datetime.fromisoformat("2026-11-19T08:20:00-03:00")
                self.assertEqual(staging.stage(), 0)
                uploader.assert_not_called()
            self.assertFalse((root / "content/media_registry.json").exists())
            self.assertEqual(
                json.loads((root / "content/queue.json").read_text(encoding="utf-8")),
                {"posts": []},
            )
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
