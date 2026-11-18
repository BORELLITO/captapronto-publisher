"""Safety regressions for dated premium publishing and controlled editorial variety."""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from scripts import stage_approved_carousel as premium
from scripts.editorial_brief import ANGLES, make_brief


ROOT = Path(__file__).resolve().parents[1]


def future_batch():
    return {
        "schema_version": 1,
        "batch_id": "CAPTAPRONTO-PREMIUM-2026-11-19-V1",
        "date": "2026-11-19",
        "post_id": "captapronto-2026-11-19-001",
        "account": "@metodocaptapronto",
        "media_type": "IMAGE",
        "status": "HUMAN_APPROVED",
        "expected_sequence": 48,
        "caption_count": 1,
        "caption": "Uma escolha exige critério.\n\nObserve antes de afirmar.\n\nConheça o CAPTAPRONTO. Link na bio ✅\n\n#captaçãodeimóveis #metodocaptapronto",
        "slide_files": [{"index": 1, "path": "content/approved_media/2026-11-19/slide_01.jpg",
                         "git_blob_sha": "a" * 40}],
    }


class PremiumDailyTests(unittest.TestCase):
    def test_date_path_rejects_traversal_and_fake_dates(self):
        for value in ("../2026-11-19", "2026-02-30", "2026-11-19/../../", "20261119"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                premium.batch_path_for_date(value)
        self.assertEqual(premium.batch_path_for_date("2026-11-19").name, "2026-11-19.json")

    def test_future_batch_rejects_automatic_human_approval(self):
        batch = future_batch()
        with self.assertRaisesRegex(ValueError, "briefing"):
            premium.validate_batch(batch)
        batch["editorial"] = {
            **{x: x for x in ("blueprint_id", "pillar", "series_id", "visual_family", "objective")},
            "topic_id": "parceria-corretor",
            "layout_id": "material-macro",
            "pillar": "posicionamento",
            "series_id": "duas-leituras",
        }
        with self.assertRaisesRegex(ValueError, "aprovação visual humana"):
            premium.validate_batch(batch)
        batch["human_review"] = {"decision": "APPROVED", "review_reference": "chat:manual",
                                 "reviewed_at": "2026-11-18T16:00:00-03:00"}
        with self.assertRaisesRegex(ValueError, "Checklist"):
            premium.validate_batch(batch)
        batch["design_qa"] = {x: True for x in (
            "mobile_360px", "text_alignment", "safe_margins", "optical_balance",
            "proportions_4x5", "brand_logo", "spelling", "rights_review"
        )}
        with self.assertRaisesRegex(ValueError, "auditoria factual"):
            premium.validate_batch(batch)

    def test_format_and_sequence_cannot_be_forced(self):
        batch = future_batch()
        batch["media_type"] = "CAROUSEL"
        with self.assertRaisesRegex(ValueError, "alternância"):
            premium.validate_batch(batch)
        batch = future_batch()
        batch["post_id"] = "captapronto-2026-11-18-001"
        with self.assertRaisesRegex(ValueError, "data"):
            premium.validate_batch(batch)

    def test_planner_reproducible_and_not_approved(self):
        config = json.loads((ROOT / "content/editorial_config.json").read_text(encoding="utf-8"))
        state = {"sequence": 48, "history": []}
        a = make_brief(date(2026, 11, 19), state, {"posts": []}, {"published": {}}, config)
        b = make_brief(date(2026, 11, 19), state, {"posts": []}, {"published": {}}, config)
        self.assertEqual(a, b)
        self.assertEqual(a["media_type"], "IMAGE")
        self.assertEqual(a["expected_sequence"], 48)
        self.assertEqual(a["status"], "BRIEF_ONLY_NOT_APPROVED")
        self.assertFalse(a["gates"]["ready_to_publish"])
        self.assertEqual(len(a["visual"]["slides_roles"]), 1)
        self.assertNotIn("caption", a)

    def test_topic_anti_repeat(self):
        cfg = json.loads((ROOT / "content/editorial_config.json").read_text(encoding="utf-8"))
        pool = {a[0] for a in ANGLES}
        history = [{"topic_id": tid, "series_id": "recent-series"} for tid in sorted(pool)[:12]]
        brief = make_brief(date(2026, 11, 20), {"sequence": 49, "history": history},
                           {"posts": []}, {"published": {}}, cfg)
        self.assertNotIn(brief["topic_id"], {h["topic_id"] for h in history})
        self.assertEqual(brief["media_type"], "CAROUSEL")
        self.assertEqual(len(brief["visual"]["slides_roles"]), 6)

    def test_planner_rejects_existing_post_or_publication(self):
        cfg = json.loads((ROOT / "content/editorial_config.json").read_text(encoding="utf-8"))
        pid = "captapronto-2026-11-19-001"
        with self.assertRaisesRegex(ValueError, "já publicada"):
            make_brief(date(2026, 11, 19), {"sequence": 48, "history": []},
                       {"posts": []}, {"published": {pid: {}}}, cfg)
        with self.assertRaisesRegex(ValueError, "fila"):
            make_brief(date(2026, 11, 19), {"sequence": 48, "history": []},
                       {"posts": [{"id": pid}]}, {"published": {}}, cfg)

    def test_publisher_rejects_reordered_approved_urls(self):
        from copy import deepcopy
        import publisher
        queue = json.loads((ROOT / "content/queue.json").read_text(encoding="utf-8"))
        original = next(p for p in queue["posts"] if p["id"] == "captapronto-2026-11-18-001")
        altered = deepcopy(original)
        # Historical production item is now correctly disabled/PUBLISHED.
        # Reactivate only the isolated fixture to exercise pre-publication validation.
        altered["enabled"] = True
        altered["status"] = "READY_USER_APPROVED"
        altered["media_items"][1], altered["media_items"][2] = (
            altered["media_items"][2], altered["media_items"][1]
        )
        with patch.object(publisher, "DRY_RUN", False):
            with self.assertRaisesRegex(publisher.PublisherError, "vínculo mídia/hash/lote"):
                publisher.validate_queue(
                    {"posts": [altered]},
                    publisher.approved_assets(),
                    publisher.approved_media_registry(),
                    set(),
                )

    def test_premium_generator_pauses_without_approval(self):
        import content_engine
        config = json.loads((ROOT / "content/editorial_config.json").read_text(encoding="utf-8"))
        with (
            patch.object(content_engine, "DRY_RUN", False),
            patch.object(content_engine, "REGENERATE_POST_ID", ""),
            patch.object(content_engine, "load_config", return_value=config),
            patch.object(content_engine, "load_json", side_effect=[
                {"posts": []}, {"sequence": 48, "history": []}, {"published": {}}
            ]),
            patch.object(content_engine, "make_post") as legacy_renderer,
        ):
            self.assertEqual(content_engine.main(), 0)
            legacy_renderer.assert_not_called()

    def test_publisher_uses_dated_batch_not_historical_constant(self):
        text = (ROOT / "publisher.py").read_text(encoding="utf-8")
        self.assertIn("batch_path_for_date(match.group(1))", text)
        self.assertIn("validate_batch(batch)", text)
        self.assertNotIn("ROOT / 'content/approved_batches/2026-11-18.json'", text)


if __name__ == "__main__":
    unittest.main()
