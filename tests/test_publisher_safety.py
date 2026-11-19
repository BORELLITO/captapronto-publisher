"""Safety regressions. Tests use mocks; no external provider calls or publishing."""
from __future__ import annotations

import unittest
from contextlib import contextmanager, ExitStack
from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

import content_engine
import publisher


class PublicationSafetyTests(unittest.TestCase):
    @contextmanager
    def publisher_env(self, queue, published=None, cycle=None, refresh=None, inflight=None):
        values = [
            {"posts": queue},
            {"published": published or {}},
            {"inflight": inflight if inflight is not None else {}},
            cycle or {},
            refresh or {},
        ]
        with ExitStack() as stack:
            stack.enter_context(patch.object(publisher, "acquire_lock", return_value=99))
            stack.enter_context(patch.object(publisher, "release_lock"))
            stack.enter_context(patch.object(publisher, "load_json", side_effect=values))
            stack.enter_context(patch.object(publisher, "approved_assets", return_value={}))
            stack.enter_context(patch.object(publisher, "approved_media_registry", return_value={}))
            stack.enter_context(patch.object(publisher, "validate_queue"))
            stack.enter_context(patch.object(publisher, "save_json"))
            api_mock = stack.enter_context(patch.object(publisher, "api"))
            yield api_mock

    def test_live_replacement_preserves_ledger(self):
        with (
            patch.object(content_engine, "REGENERATE_POST_ID", "captapronto-2026-11-17-001"),
            patch.object(content_engine, "DRY_RUN", False),
            patch.object(content_engine, "load_config", return_value={}),
            patch.object(content_engine, "load_json", side_effect=[
                {"posts": []}, {"sequence": 47, "history": []},
                {"published": {"captapronto-2026-11-17-001": {"remote_id": "123"}}},
            ]),
            patch.object(content_engine, "save_json") as save_json,
        ):
            self.assertEqual(content_engine.main(), 1)
            save_json.assert_not_called()

    def test_remote_delete_is_blocked_before_provider_request(self):
        with (
            patch.object(publisher, "REPLACE_REMOTE_ID", "123456"),
            patch.object(publisher, "DRY_RUN", False),
            self.publisher_env([]) as api_mock,
        ):
            self.assertEqual(publisher.main(), 1)
            api_mock.assert_not_called()

    def test_duplicate_today_is_blocked(self):
        now_local = datetime.now(ZoneInfo("America/Sao_Paulo"))
        queue = [
            {"id": "A", "enabled": True, "publish_at": now_local.isoformat()},
            {"id": "B", "enabled": True, "publish_at": now_local.isoformat()},
        ]
        with (
            patch.object(publisher, "REPLACE_REMOTE_ID", ""),
            patch.object(publisher, "PUBLISH_NOW", True),
            patch.object(publisher, "DRY_RUN", False),
            self.publisher_env(queue) as api_mock,
        ):
            self.assertEqual(publisher.main(), 1)
            api_mock.assert_not_called()

    def test_force_run_cannot_backfill_yesterday(self):
        yesterday = datetime.now(ZoneInfo("America/Sao_Paulo")) - timedelta(days=1)
        queue = [{"id": "old", "enabled": True, "publish_at": yesterday.isoformat()}]
        with (
            patch.object(publisher, "REPLACE_REMOTE_ID", ""),
            patch.object(publisher, "PUBLISH_NOW", True),
            patch.object(publisher, "DRY_RUN", False),
            self.publisher_env(queue) as api_mock,
        ):
            self.assertEqual(publisher.main(), 0)
            api_mock.assert_not_called()

    def test_cycle_reset_old_remote_blocks_duplicate(self):
        now_local = datetime.now(ZoneInfo("America/Sao_Paulo"))
        queue = [{"id": "prev", "enabled": True, "publish_at": now_local.isoformat()}]
        cycle = {"publisher_state": {"last_published": {"post_id": "prev", "remote_id": "123"}}}
        with (
            patch.object(publisher, "REPLACE_REMOTE_ID", ""),
            patch.object(publisher, "PUBLISH_NOW", True),
            patch.object(publisher, "DRY_RUN", False),
            self.publisher_env(queue, cycle=cycle) as api_mock,
        ):
            self.assertEqual(publisher.main(), 1)
            api_mock.assert_not_called()

    def test_workflow_does_not_force_image_for_every_run(self):
        from pathlib import Path

        workflow = (Path(__file__).resolve().parents[1] / ".github" /
                    "workflows" / "publish.yml").read_text(encoding="utf-8")
        self.assertNotIn('REGENERATE_MEDIA_TYPE: "IMAGE"', workflow)
        self.assertIn("inputs.replacement_post_id && 'IMAGE' || ''", workflow)

    def test_remote_media_same_local_day_blocks_create(self):
        today = datetime.now(ZoneInfo("America/Sao_Paulo"))
        with patch.object(publisher, "api", return_value={
            "data": [{"id": "remote-123", "timestamp": today.isoformat(),
                      "permalink": "https://www.instagram.com/p/test/"}]
        }) as api_mock:
            with self.assertRaises(publisher.PublisherError):
                publisher.assert_no_existing_publication_today("ig-id", today.date(), {})
            self.assertEqual(api_mock.call_args.args[0], "GET")

    def test_ledger_same_local_day_blocks_without_api_request(self):
        today = datetime.now(ZoneInfo("America/Sao_Paulo"))
        ledger = {"another-id": {"published_at": today.isoformat(), "remote_id": "abc"}}
        with patch.object(publisher, "api") as api_mock:
            with self.assertRaises(publisher.PublisherError):
                publisher.assert_no_existing_publication_today("ig-id", today.date(), ledger)
            api_mock.assert_not_called()

    def test_empty_provider_media_allows_publish_precheck(self):
        today = datetime.now(ZoneInfo("America/Sao_Paulo"))
        with patch.object(publisher, "api", return_value={"data": []}) as api_mock:
            publisher.assert_no_existing_publication_today("ig-id", today.date(), {})
            api_mock.assert_called_once()

    def test_missing_provider_media_data_blocks_create(self):
        today = datetime.now(ZoneInfo("America/Sao_Paulo"))
        with patch.object(publisher, "api", return_value={}) as api_mock:
            with self.assertRaises(publisher.PublisherError):
                publisher.assert_no_existing_publication_today("ig-id", today.date(), {})
            api_mock.assert_called_once()

    def test_official_brand_icon_and_dynamic_slide_rendering(self):
        from carousel_renderer import _official_brand_icon, _render_slide
        from content_engine import BLUEPRINTS

        icon = _official_brand_icon()
        self.assertEqual(icon.size, (64, 64))
        self.assertEqual(icon.mode, "RGBA")
        self.assertEqual(icon.getpixel((0, 0))[3], 0)
        blueprint = next(item for item in BLUEPRINTS if item["id"] == "followup-01")
        self.assertEqual(len(blueprint["carousel_slides"]), 5)
        frames = []
        for index in range(1, 6):
            slide = _render_slide(index, 6, blueprint, "Conheça o CAPTAPRONTO. Link na bio ✅", variant=1)
            self.assertEqual(slide.size, (2160, 2700))
            frames.append(slide.getpixel((165, 245)))
        self.assertEqual(len(frames), 5)

    def test_followup_caption_has_independent_complete_opening(self):
        from content_engine import BLUEPRINTS, build_caption

        blueprint = next(item for item in BLUEPRINTS if item["id"] == "followup-01")
        caption = build_caption(blueprint, "Conheça o CAPTAPRONTO. Link na bio ✅")
        self.assertTrue(caption.startswith("Acompanhar uma conversa não significa"))
        self.assertNotEqual(caption.split("\n\n")[0], blueprint["headline"])
        self.assertLessEqual(len(caption.split("\n\n")), 5)

    def test_visual_safe_area_on_followup_last_slide(self):
        from carousel_renderer import _render_slide, _wrap, _font
        from content_engine import BLUEPRINTS
        from PIL import ImageDraw, Image

        blueprint = next(x for x in BLUEPRINTS if x['id'] == 'followup-01')
        headline = blueprint['carousel_slides'][-1]['headline']
        draw = ImageDraw.Draw(Image.new('RGB', (2160, 2700)))
        lines = _wrap(draw, headline, _font(110, True), 1450)
        self.assertGreaterEqual(len(lines), 2)
        image = _render_slide(5, 6, blueprint, 'Conheça o CAPTAPRONTO. Link na bio ✅', variant=1)
        for bbox in ((1710, 550, 1770, 1400), (1710, 2480, 1770, 2650)):
            colors = image.crop(bbox).getcolors(maxcolors=2)
            self.assertIsNotNone(colors, 'Texto ou logo sobrepôs faixa de respiro.')
            self.assertEqual(len(colors), 1, 'Texto ou logo sobrepôs faixa de respiro.')

    def test_renderer_contains_no_legacy_pagination(self):
        from pathlib import Path

        renderer = (Path(__file__).resolve().parents[1] /
                    "carousel_renderer.py").read_text(encoding="utf-8")
        self.assertNotIn("number:02d", renderer)
        self.assertNotIn("_footer(draw,", renderer)
        self.assertIn("brand_avatar.png.b64", renderer)

    def test_live_refresh_without_meta_preflight_cannot_mutate(self):
        with (
            patch.object(content_engine, "REGENERATE_POST_ID", "captapronto-2026-11-18-001"),
            patch.object(content_engine, "REFRESH_UNPUBLISHED_ONLY", True),
            patch.object(content_engine, "DRY_RUN", False),
            patch.dict("os.environ", {"REFRESH_PREFLIGHT_OK": ""}),
            patch.object(content_engine, "load_config", return_value={}),
            patch.object(content_engine, "load_json", side_effect=[
                {"posts": [{"id": "captapronto-2026-11-18-001"}]},
                {"sequence": 48, "history": []},
                {"published": {}},
            ]),
            patch.object(content_engine, "save_json") as save_json,
        ):
            self.assertEqual(content_engine.main(), 1)
            save_json.assert_not_called()

    def test_refresh_workflow_never_runs_publisher(self):
        from pathlib import Path

        workflow = (Path(__file__).resolve().parents[1] /
                    ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")
        self.assertIn("refresh_unpublished_post_id", workflow)
        self.assertIn("inputs.refresh_unpublished_post_id == ''", workflow)
        self.assertIn("REFRESH_PREFLIGHT_OK=1", workflow)
        self.assertIn('REQUIRE_EMPTY_TODAY: "true"', workflow)

    def test_scheduled_refresh_never_calls_publisher(self):
        with (
            patch.dict("os.environ", {"AUTO_REFRESH_REQUEST": "1"}),
            patch.object(publisher, "acquire_lock") as lock_mock,
            patch.object(publisher, "api") as api_mock,
        ):
            self.assertEqual(publisher.main(), 0)
            lock_mock.assert_not_called()
            api_mock.assert_not_called()

    def test_scheduled_refresh_is_gated_by_meta_read_only_preflight(self):
        from pathlib import Path

        workflow = (Path(__file__).resolve().parents[1] /
                    ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")
        self.assertIn("AUTO_REFRESH_REQUEST=1", workflow)
        self.assertIn("REQUIRE_EMPTY_TODAY", workflow)
        self.assertIn("subprocess.run(['python', 'scripts/meta_preflight.py']", workflow)
        self.assertIn("REFRESH_PREFLIGHT_OK=1", workflow)
        self.assertIn("if now.hour >= 19:", workflow)

    def test_pending_refresh_blocks_old_carousel_before_meta(self):
        today = datetime.now(ZoneInfo("America/Sao_Paulo"))
        post_id = "captapronto-" + today.date().isoformat() + "-001"
        queue = [{"id": post_id, "enabled": True, "publish_at": today.isoformat(),
                  "editorial": {"visual_fingerprint": "old"}}]
        refresh = {"post_id": post_id, "target_date": today.date().isoformat(),
                   "status": "PENDING"}
        with (
            patch.object(publisher, "REPLACE_REMOTE_ID", ""),
            patch.object(publisher, "PUBLISH_NOW", True),
            patch.object(publisher, "DRY_RUN", False),
            self.publisher_env(queue, refresh=refresh) as api_mock,
        ):
            self.assertEqual(publisher.main(), 1)
            api_mock.assert_not_called()

    def test_completed_refresh_requires_matching_visual_fingerprint(self):
        today = datetime.now(ZoneInfo("America/Sao_Paulo"))
        post_id = "captapronto-" + today.date().isoformat() + "-001"
        queue = [{"id": post_id, "enabled": True, "publish_at": today.isoformat(),
                  "editorial": {"visual_fingerprint": "old"}}]
        refresh = {"post_id": post_id, "target_date": today.date().isoformat(),
                   "status": "COMPLETED", "new_visual_fingerprint": "new"}
        with (
            patch.object(publisher, "REPLACE_REMOTE_ID", ""),
            patch.object(publisher, "PUBLISH_NOW", True),
            patch.object(publisher, "DRY_RUN", False),
            self.publisher_env(queue, refresh=refresh) as api_mock,
        ):
            self.assertEqual(publisher.main(), 1)
            api_mock.assert_not_called()

    def test_matching_refresh_permits_normal_safe_publisher(self):
        today = datetime.now(ZoneInfo("America/Sao_Paulo"))
        post_id = "captapronto-" + today.date().isoformat() + "-001"
        queue = [{"id": post_id, "enabled": True, "publish_at": today.isoformat(),
                  "editorial": {"visual_fingerprint": "new"}}]
        refresh = {"post_id": post_id, "target_date": today.date().isoformat(),
                   "status": "COMPLETED", "new_visual_fingerprint": "new"}
        with (
            patch.object(publisher, "REPLACE_REMOTE_ID", ""),
            patch.object(publisher, "PUBLISH_NOW", True),
            patch.object(publisher, "DRY_RUN", False),
            patch.object(publisher, "resolve_instagram_user", return_value=("ig-id", "metodocaptapronto")),
            patch.object(publisher, "assert_ig_numeric_binding"),
            patch.object(publisher, "assert_no_existing_publication_today"),
            patch.object(publisher, "publish_post", return_value="media-id") as do_publish,
            patch.object(publisher, "verify_public_permalink", return_value={
                "id":"media-id", "username":"metodocaptapronto",
                "permalink":"https://www.instagram.com/p/verified/",
                "timestamp":today.isoformat(),
            }),
            patch.object(publisher, "finalize_verified_publication"),
            self.publisher_env(queue, refresh=refresh),
        ):
            self.assertEqual(publisher.main(), 0)
            do_publish.assert_called_once()

    def test_refresh_contract_preserves_original_subject_and_asset(self):
        from pathlib import Path
        workflow = (Path(__file__).resolve().parents[1] /
                    ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")
        for expression in (
            "REGENERATE_BLUEPRINT_ID={blueprint}",
            "REGENERATE_ASSET_ID={asset}",
            "REGENERATE_SEQUENCE={sequence}",
            "REGENERATE_MEDIA_TYPE={media_type}",
            "if blueprint != 'followup-01' or media_type != 'CAROUSEL':",
            "data['status'] = 'EXPIRED'",
            "steps.publisher.outputs.published == 'true'",
        ):
            self.assertIn(expression, workflow)

    def test_refresh_requires_new_media_and_six_slides(self):
        from pathlib import Path
        engine = (Path(__file__).resolve().parents[1] /
                  "content_engine.py").read_text(encoding="utf-8")
        self.assertIn("if new_urls == prior_urls", engine)
        self.assertIn("len(new_urls) != 6", engine)
        self.assertIn("post.get('media_type') != replacement.get('media_type')", engine)

    def test_scheduler_has_off_hour_staging_and_19h_fallback(self):
        from pathlib import Path

        workflow = (Path(__file__).resolve().parents[1] /
                    ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")
        for window in ("10 11", "30 11", "30 14", "30 17", "30 21", "0 22", "30 23"):
            self.assertIn(f'cron: "{window} * * *"', workflow)
        self.assertIn('"19:00"', (Path(__file__).resolve().parents[1] / "content" / "editorial_config.json").read_text(encoding="utf-8"))
        self.assertEqual(workflow.count("      - name: Executar publisher"), 1)
        self.assertNotIn('cron: "0 11 * * *"', workflow)

    def test_insights_lookup_requires_exact_instagram_username(self):
        from pathlib import Path

        workflow = (Path(__file__).resolve().parents[1] /
                    ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")
        self.assertIn('EXPECTED_INSTAGRAM_USERNAME', workflow)
        self.assertIn('len(matches) != 1', workflow)
        self.assertIn('Instagram alvo não encontrado exclusivamente', workflow)
        self.assertNotIn('pages = matching +', workflow)

    def test_meta_public_permalink_verified_before_acceptance(self):
        with patch.object(publisher, "api", return_value={
            "id": "123", "permalink":"https://www.instagram.com/p/REAL/",
            "username":"metodocaptapronto", "timestamp":"2026-11-18T22:02:00+0000",
        }) as api_mock:
            proof = publisher.verify_public_permalink("123", "metodocaptapronto")
        self.assertEqual(proof["id"], "123")
        self.assertEqual(api_mock.call_args.args[0], "GET")

    def test_missing_public_permalink_keeps_verify_pending(self):
        with (
            patch.object(publisher, "api", return_value={"id":"123", "username":"metodocaptapronto"}),
            patch.object(publisher.time, "sleep"),
        ):
            with self.assertRaises(publisher.PublisherError) as ctx:
                publisher.verify_public_permalink("123", "metodocaptapronto")
        self.assertIn("VERIFY_PENDING", str(ctx.exception))

    def test_verify_pending_reconciles_without_new_post(self):
        today = datetime.now(ZoneInfo("America/Sao_Paulo"))
        post_id = "captapronto-" + today.date().isoformat() + "-001"
        queue = [{"id":post_id, "enabled":True,"publish_at":today.isoformat(),
                  "editorial":{"visual_fingerprint":"valid"}}]
        pending = {post_id: {"status":"VERIFY_PENDING","remote_id":"remote-1"}}
        with (
            patch.object(publisher,"REPLACE_REMOTE_ID",""),
            patch.object(publisher,"PUBLISH_NOW",True),
            patch.object(publisher,"DRY_RUN",False),
            patch.object(publisher,"resolve_instagram_user",return_value=("ig-id","metodocaptapronto")),
            patch.object(publisher,"assert_ig_numeric_binding"),
            patch.object(publisher,"assert_no_existing_publication_today") as precheck,
            patch.object(publisher,"publish_post") as create,
            patch.object(publisher,"verify_public_permalink",return_value={
                "id":"remote-1","permalink":"https://www.instagram.com/p/REAL/",
                "username":"metodocaptapronto","timestamp":today.isoformat(),
            }),
            patch.object(publisher,"finalize_verified_publication") as finalize,
            self.publisher_env(queue, inflight=pending),
        ):
            self.assertEqual(publisher.main(),0)
            create.assert_not_called()
            precheck.assert_not_called()
            finalize.assert_called_once()

    def test_new_post_is_verify_pending_when_remote_readback_fails(self):
        today = datetime.now(ZoneInfo("America/Sao_Paulo"))
        post_id = "captapronto-" + today.date().isoformat() + "-001"
        queue = [{"id":post_id,"enabled":True,"publish_at":today.isoformat(),
                  "editorial":{"visual_fingerprint":"new"}}]
        pending = {}
        with (
            patch.object(publisher,"REPLACE_REMOTE_ID",""),
            patch.object(publisher,"PUBLISH_NOW",True),
            patch.object(publisher,"DRY_RUN",False),
            patch.object(publisher,"resolve_instagram_user",return_value=("ig-id","metodocaptapronto")),
            patch.object(publisher,"assert_ig_numeric_binding"),
            patch.object(publisher,"assert_no_existing_publication_today"),
            patch.object(publisher,"publish_post",return_value="remote-accepted"),
            patch.object(publisher,"verify_public_permalink",side_effect=publisher.PublisherError("VERIFY_PENDING")),
            patch.object(publisher,"finalize_verified_publication") as finalize,
            self.publisher_env(queue, inflight=pending),
        ):
            self.assertEqual(publisher.main(),1)
            self.assertEqual(pending[post_id]["status"],"VERIFY_PENDING")
            self.assertEqual(pending[post_id]["remote_id"],"remote-accepted")
            finalize.assert_not_called()

    def test_published_archive_only_after_confirmed_provider_url(self):
        from pathlib import Path
        wf = (Path(__file__).resolve().parents[1] / ".github" /
              "workflows" / "publish.yml").read_text(encoding="utf-8")
        self.assertIn("id: publisher",wf)
        self.assertIn("steps.publisher.outputs.published == 'true'",wf)
        self.assertNotIn("if: always() && env.DRY_RUN != 'true'\n        uses: actions/upload-artifact",wf)

    def test_carousel_six_slides_is_one_post_one_caption(self):
        import json
        from pathlib import Path
        from motor_guard import validate_content_unit

        config = json.loads((Path(__file__).resolve().parents[1] /
                             "content" / "editorial_config.json").read_text(encoding="utf-8"))
        urls = [f"https://example.com/slide-{number}.png" for number in range(6)]
        post = {
            "id": "captapronto-2026-11-18-001",
            "media_type": "CAROUSEL",
            "image_url": urls[0],
            "media_items": urls,
            "caption": "Ideia central.\n\nConsequência útil.\n\nConheça o CAPTAPRONTO. Link na bio.",
            "editorial": {"content_unit_id": "captapronto-2026-11-18-001",
                          "caption_unit_count": 1, "slide_count": 6,
                          "slide_roles": ["cover", "context", "tension", "interpretation", "turn", "cta"]},
        }
        validate_content_unit(post, config)
        self.assertEqual(post["editorial"]["caption_unit_count"], 1)
        self.assertEqual(len(post["media_items"]), 6)
        post["captions"] = ["seis legendas individuais"] * 6
        with self.assertRaisesRegex(ValueError, "legendas por slide"):
            validate_content_unit(post, config)

    def test_carousel_rejects_two_captions_or_duplicate_images(self):
        import json
        from pathlib import Path
        from motor_guard import validate_content_unit

        config = json.loads((Path(__file__).resolve().parents[1] /
                             "content" / "editorial_config.json").read_text(encoding="utf-8"))
        urls = [f"https://example.com/slide-{number}.png" for number in range(6)]
        post = {"id": "one", "media_type": "CAROUSEL", "image_url": urls[0],
                "media_items": urls, "caption": "Legenda geral.",
                "editorial": {"caption_unit_count": 2}}
        with self.assertRaisesRegex(ValueError, "apenas uma legenda"):
            validate_content_unit(post, config)
        post["editorial"]["caption_unit_count"] = 1
        post["media_items"][-1] = post["media_items"][0]
        with self.assertRaisesRegex(ValueError, "repetir a mesma imagem"):
            validate_content_unit(post, config)

    def test_single_post_does_not_accept_six_image_carousel(self):
        import json
        from pathlib import Path
        from motor_guard import validate_content_unit

        config = json.loads((Path(__file__).resolve().parents[1] /
                             "content" / "editorial_config.json").read_text(encoding="utf-8"))
        urls = [f"https://example.com/slide-{number}.png" for number in range(6)]
        post = {"id": "one", "media_type": "IMAGE", "image_url": urls[0],
                "media_items": urls, "caption": "Legenda geral."}
        with self.assertRaisesRegex(ValueError, "Post único"):
            validate_content_unit(post, config)

    def test_existing_scheduled_carousel_respects_one_caption(self):
        import json
        from pathlib import Path
        from motor_guard import validate_content_unit

        root = Path(__file__).resolve().parents[1]
        config = json.loads((root / "content/editorial_config.json").read_text(encoding="utf-8"))
        posts = json.loads((root / "content/queue.json").read_text(encoding="utf-8"))["posts"]
        carousels = [post for post in posts if post.get("media_type") == "CAROUSEL"]
        self.assertTrue(carousels)
        for post in carousels:
            validate_content_unit(post, config)
            self.assertIsInstance(post["caption"], str)
            self.assertNotIn("slide_captions", post)

    def test_context_policy_is_active_and_reconciles_current_state(self):
        import json
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        config = json.loads((root / "content/editorial_config.json").read_text(encoding="utf-8"))
        policy = config.get("context_first_contract") or {}
        self.assertTrue(policy["active"])
        self.assertTrue(policy["current_state_read_before_creation"])
        self.assertTrue(policy["respect_current_approved_visuals"])
        self.assertTrue(policy["carousel_is_one_publication"])
        self.assertTrue(policy["caption_complements_full_carousel"])
        self.assertEqual(policy["scope"], "post_not_slide")
        self.assertEqual(config["caption_rules"]["caption_scope"], "per_post")

    def test_approved_premium_sources_have_verified_binary_integrity(self):
        from scripts.stage_approved_carousel import BATCH_PATH, validate_batch
        import json

        manifest = json.loads(BATCH_PATH.read_text(encoding="utf-8"))
        checked = validate_batch(manifest)
        self.assertEqual(len(checked), 6)
        self.assertEqual(len(set(sha for _file, sha in checked)), 6)
        self.assertEqual(manifest["caption_count"], 1)

    def test_approved_batch_dry_run_never_writes_or_uploads(self):
        from scripts import stage_approved_carousel as approved
        with (
            patch.object(approved, "DRY_RUN", True),
            patch.object(approved, "save_json") as save_mock,
            patch("carousel_renderer._upload") as upload_mock,
        ):
            self.assertEqual(approved.stage(), 0)
            save_mock.assert_not_called()
            upload_mock.assert_not_called()

    def test_approval_gate_refuses_old_deterministic_visuals(self):
        import json
        from pathlib import Path

        cfg = json.loads((Path(__file__).resolve().parents[1] /
                          "content" / "editorial_config.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["visual_engine"]["production_approval_gate"], "human_approved_only")
        post = {
            "id": "new", "enabled": True,
            "image_url": "https://example.com/post.jpg",
            "media_items": ["https://example.com/post.jpg"],
            "publish_at": datetime.now(ZoneInfo("America/Sao_Paulo")).isoformat(),
            "media_type": "IMAGE", "caption": "A single caption.",
            "editorial": {
                "sequence": 46, "generated_by": "deterministic-visual-engine",
                "visual_fingerprint": "content-hash",
            },
        }
        approved = {"https://example.com/post.jpg": {
            "approved": True, "width": 2160, "height": 2700
        }}
        with patch.object(publisher, "DRY_RUN", False):
            with self.assertRaisesRegex(publisher.PublisherError, "origem/qualidade visual"):
                publisher.validate_queue({"posts": [post]}, approved, {})

    def test_approved_batch_is_single_post_with_single_caption(self):
        from scripts.stage_approved_carousel import BATCH_PATH
        import json

        data = json.loads(BATCH_PATH.read_text(encoding="utf-8"))
        self.assertEqual(data["media_type"], "CAROUSEL")
        self.assertEqual(data["caption_count"], 1)
        self.assertEqual(data["status"], "HUMAN_APPROVED")
        self.assertEqual(len(data["slide_files"]), 6)
        self.assertNotIn("slide_captions", data)
        self.assertIn("Conheça o CAPTAPRONTO. Link na bio", data["caption"])

    def test_unique_assets_never_recycle_legacy_backgrounds(self):
        from content_engine import choose_asset, load_assets, EngineError

        assets = load_assets()
        used = [{"asset_id": item["id"], "visual_family": item.get("visual_family")} for item in assets]
        with self.assertRaisesRegex(EngineError, "Sem imagem-base inédita"):
            choose_asset(assets, {"id": "method-01"}, used, 49, {"senior_design_gate": {"anti_similarity": {}}})

    def test_github_push_stages_only_while_schedule_publishes(self):
        from pathlib import Path

        wf = (Path(__file__).resolve().parents[1] /
              ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")
        self.assertIn("scripts/stage_approved_carousel.py", wf)
        self.assertIn("github.event_name != 'push'", wf)
        self.assertIn('branches:\n      - main', wf)
        self.assertIn("published == 'true'", wf)

    def test_approved_batch_schedule_prefers_researched_slot_then_fallback(self):
        from scripts.stage_approved_carousel import approved_publish_at

        base = {
            "cadence": {"time_policy": {
                "selected_for_date": "2026-11-18",
                "current_slot": "14:30",
                "candidate_windows": ["08:30", "14:30", "19:00"],
                "fallback_slot": "19:00",
            }}
        }
        self.assertEqual(approved_publish_at(base, "2026-11-18"), "2026-11-18T14:30:00-03:00")
        self.assertEqual(approved_publish_at(base, "2026-11-19"), "2026-11-19T19:00:00-03:00")
        base["cadence"]["time_policy"]["current_slot"] = "13:30"
        self.assertEqual(approved_publish_at(base, "2026-11-18"), "2026-11-18T19:00:00-03:00")

    def test_approved_premium_staging_full_integration_without_external_writes(self):
        from copy import deepcopy
        from datetime import datetime as real_datetime
        from scripts import stage_approved_carousel as staged

        writes = {}
        real_load = staged.load_json

        def fixture_load(path, default):
            value = deepcopy(real_load(path, default))
            if path == staged.QUEUE_PATH:
                # Simulate the rejected baseline; never depend on the mutable live queue.
                for post in value.get("posts", []):
                    if post.get("id") == "captapronto-2026-11-18-001":
                        post["enabled"] = False
                        post["status"] = "REJECTED_VISUAL_NOT_PUBLISHED"
            elif path == staged.REGISTRY_PATH:
                value["items"] = [item for item in value.get("items", [])
                                  if item.get("approval_id") != "CAPTAPRONTO-PREMIUM-2026-11-18-V1"]
            elif path == staged.PUBLISHED_PATH:
                # Production has genuinely published this item; fixture must represent
                # the historical pre-publication baseline without mutating live ledger.
                value.setdefault("published", {}).pop("captapronto-2026-11-18-001", None)
            return value

        fixed_time = real_datetime(2026, 11, 18, 14, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))
        with (
            patch.object(staged, "DRY_RUN", False),
            patch.object(staged, "datetime") as clock,
            patch.object(staged, "load_json", side_effect=fixture_load),
            patch.object(staged, "save_json", side_effect=lambda path, value: writes.update({str(path): value})),
            patch("publisher.resolve_instagram_user", return_value=("ig-123", "metodocaptapronto")),
            patch("scripts.stage_approved_carousel.assert_ig_numeric_binding"),
            patch("publisher.assert_no_existing_publication_today") as preflight,
            patch("carousel_renderer._upload",
                  side_effect=[f"https://res.cloudinary.com/test/approved{i}.jpg" for i in range(1, 7)]) as uploader,
        ):
            clock.now.return_value = fixed_time
            self.assertEqual(staged.stage(), 0)
            self.assertEqual(uploader.call_count, 6)
            preflight.assert_called_once()
        queue = next(value for path, value in writes.items() if path.endswith("content/queue.json"))
        post = next(p for p in queue["posts"] if p["id"] == "captapronto-2026-11-18-001")
        self.assertTrue(post["enabled"])
        self.assertEqual(post["status"], "READY_USER_APPROVED")
        self.assertEqual(post["media_type"], "CAROUSEL")
        self.assertEqual(len(post["media_items"]), 6)
        self.assertEqual(post["editorial"]["caption_unit_count"], 1)
        self.assertEqual(post["editorial"]["generated_by"], "human_approved_batch")
        archive = next(value for path, value in writes.items() if path.endswith("/manifest.json"))
        self.assertEqual(archive["status"], "PREPARED")
        self.assertNotIn("public_url", archive)

    def test_live_approved_batch_idempotent_no_reupload(self):
        from datetime import datetime as real_datetime
        from scripts import stage_approved_carousel as staged

        fixed_time = real_datetime(2026, 11, 18, 14, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))
        with (
            patch.object(staged, "DRY_RUN", False),
            patch.object(staged, "datetime") as clock,
            patch.object(staged, "save_json") as save_mock,
            patch("publisher.resolve_instagram_user") as meta_lookup,
            patch("carousel_renderer._upload") as uploader,
        ):
            clock.now.return_value = fixed_time
            self.assertEqual(staged.stage(), 0)
            meta_lookup.assert_not_called()
            uploader.assert_not_called()
            save_mock.assert_not_called()

    def test_after_19h_engine_cannot_block_publisher_with_tomorrow_plan(self):
        from datetime import datetime as real_datetime
        import json
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        config = json.loads((root / "content/editorial_config.json").read_text(encoding="utf-8"))
        config["cadence"]["slots"] = ["19:00"]
        config["cadence"]["time_policy"]["current_slot"] = "19:00"
        with (
            patch.object(content_engine, "DRY_RUN", False),
            patch.object(content_engine, "REGENERATE_POST_ID", ""),
            patch.object(content_engine, "load_config", return_value=config),
            patch.object(content_engine, "load_json", side_effect=[
                {"posts": []}, {"sequence": 48, "history": []},
                {"published": {}}, {"items": []},
            ]),
            patch.object(content_engine, "load_assets", return_value=[]),
            patch.object(content_engine, "make_post") as regenerate,
            patch.object(content_engine, "datetime") as clock,
        ):
            clock.now.return_value = real_datetime(2026, 11, 18, 22, 17, tzinfo=ZoneInfo("UTC"))
            self.assertEqual(content_engine.main(), 0)
            regenerate.assert_not_called()

    def test_missing_publish_id_retains_inflight(self):
        inflight = {}
        post = {"id": "test", "image_url": "https://example.com/image.png",
                "caption": "Safe caption", "media_type": "IMAGE"}
        with (
            patch.object(publisher, "DRY_RUN", False),
            patch.object(publisher, "api", side_effect=[{"id": "container"}, {}]),
            patch.object(publisher, "wait_until_ready"),
            patch.object(publisher, "save_json"),
            patch.object(publisher, "persist_publish_claim"),
        ):
            with self.assertRaises(publisher.PublisherError):
                publisher.publish_post("ig-id", post, inflight)
            self.assertEqual(inflight["test"]["status"], "publishing")


if __name__ == "__main__":
    unittest.main()
