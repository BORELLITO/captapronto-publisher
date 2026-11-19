"""Conservative visual source-memory regressions, offline and without publishing."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from scripts.visual_source_memory import (
    ROOT, SourceMemoryError, canonical_source_page,
    load_visual_source_vetoes, veto_source,
)
from scripts.auto_premium_sources import search_sources, load_usable_photographs
from scripts.auto_premium import AutoPremiumError, validate_generated_manifest


HISTORICAL_PAGES = (
    "https://wordpress.org/photos/photo/92462f3690/",
    "https://wordpress.org/photos/photo/74263489a6/",
    "https://wordpress.org/photos/photo/35062f5555/",
    "https://wordpress.org/photos/photo/9586206e7f/",
)
QUARANTINED_PAGES = (
    "https://wordpress.org/photos/photo/96263ef372/",
    "https://wordpress.org/photos/photo/893636f70e/",
    "https://wordpress.org/photos/photo/85637fa217/",
)
SAFE = "https://wordpress.org/photos/photo/632620a981/"


class SourceMemoryTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.memory = load_visual_source_vetoes(ROOT)

    def test_grounded_historical_and_flagged_sources_are_distinct(self):
        self.assertEqual(self.memory["historic_rejections"], 4)
        self.assertEqual(self.memory["diagnostic_quarantine"], 3)
        self.assertEqual(self.memory["blocked_pages"], set(HISTORICAL_PAGES + QUARANTINED_PAGES))
        self.assertFalse(self.memory["can_publish"])
        self.assertFalse(self.memory["can_sign_visual_release"])
        old = json.loads((ROOT / "content/visual_qa_calibration_v1.json").read_text())
        new = json.loads((ROOT / "content/visual_source_quarantine_v1.json").read_text())
        self.assertTrue(all(row["expert_label"] == "REJECTED_SCENE_CONTEXT"
                            for row in old["negative_observations"]))
        self.assertTrue(all(row["status"] == "QUARANTINED_VISUAL_RISK"
                            for row in new["quarantined"]))
        self.assertEqual(new["evidence"]["workflow_run_id"], 44506199051)
        self.assertEqual(new["evidence"]["artifact_id"], 14519332518)

    def test_known_bad_pages_blocked_but_unflagged_source_is_not_promoted(self):
        for url in HISTORICAL_PAGES + QUARANTINED_PAGES:
            self.assertTrue(veto_source({"source_page": url}, self.memory))
        self.assertFalse(veto_source({"source_page": SAFE}, self.memory))
        self.assertFalse(veto_source({
            "source_page": "https://commons.wikimedia.org/wiki/File:Photo.jpg"
        }, self.memory))
        self.assertEqual(
            canonical_source_page(HISTORICAL_PAGES[0][:-1]),
            HISTORICAL_PAGES[0],
        )

    def test_invalid_origin_query_userinfo_fragment_cannot_bypass_veto(self):
        for url in (
            "https://wordpress.org.evil.test/photos/photo/92462f3690/",
            "http://wordpress.org/photos/photo/92462f3690/",
            HISTORICAL_PAGES[0] + "?variant=other",
            HISTORICAL_PAGES[0] + "#new",
            "https://evil@wordpress.org/photos/photo/92462f3690/",
            "https://wordpress.org/photos/photo/%39%32%34/",
            "https://wordpress.org/photos/photo/../92462f3690/",
            "ftp://wordpress.org/photos/photo/92462f3690/",
        ):
            with self.subTest(url=url):
                self.assertTrue(veto_source({"source_page": url}, self.memory))
        self.assertTrue(veto_source({}, self.memory))

    def test_memory_missing_or_tampered_fails_closed(self):
        old = json.loads((ROOT / "content/visual_qa_calibration_v1.json").read_text())
        new = json.loads((ROOT / "content/visual_source_quarantine_v1.json").read_text())
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "content").mkdir()
            (root / "content/visual_qa_calibration_v1.json").write_text(json.dumps(old))
            with self.assertRaisesRegex(SourceMemoryError, "missing"):
                load_visual_source_vetoes(root)
            file = root / "content/visual_source_quarantine_v1.json"
            file.write_text(json.dumps(new))
            self.assertEqual(len(load_visual_source_vetoes(root)["blocked_pages"]), 7)
            modified = copy.deepcopy(new)
            modified["quarantined"][1]["source_page"] = modified["quarantined"][0]["source_page"]
            file.write_text(json.dumps(modified))
            with self.assertRaisesRegex(SourceMemoryError, "Repeated"):
                load_visual_source_vetoes(root)
            modified = copy.deepcopy(new)
            modified["account"] = "@otherprofile"
            file.write_text(json.dumps(modified))
            with self.assertRaisesRegex(SourceMemoryError, "mismatch"):
                load_visual_source_vetoes(root)
            modified = copy.deepcopy(new)
            modified["quarantined"][0]["status"] = "HUMAN_APPROVED"
            file.write_text(json.dumps(modified))
            with self.assertRaisesRegex(SourceMemoryError, "silently"):
                load_visual_source_vetoes(root)

    def test_search_quarantines_before_downloading_and_uses_allowed_fallback(self):
        def row(n, page):
            return {
                "id": "id-" + str(n),
                "source_page": page,
                "provider": "WordPress Photo Directory",
            }
        primary = [row(1, QUARANTINED_PAGES[0]), row(2, SAFE)]
        backup = [row(3, "https://commons.wikimedia.org/wiki/File:Safe_photo.jpg")]
        with (
            patch("scripts.auto_premium_sources.search_wordpress_cc0", return_value=primary) as wp,
            patch("scripts.auto_premium_sources.search_wikimedia_sources", return_value=backup) as fallback,
        ):
            selected = search_sources(["door"], set(), 2, "2026-11-19")
        self.assertEqual([x["id"] for x in selected], ["id-2", "id-3"])
        wp.assert_called_once()
        fallback.assert_called_once()

    def test_bypassed_search_cannot_download_quarantined_page(self):
        downloader_calls = []
        def downloader(candidate):
            downloader_calls.append(candidate["source_page"])
            return Image.new("RGB", (1200, 1600), "white")
        candidates = [
            {"source_page": QUARANTINED_PAGES[0]},
            {"source_page": SAFE},
        ]
        photos, images = load_usable_photographs(candidates, 1, downloader)
        self.assertEqual([p["source_page"] for p in photos], [SAFE])
        self.assertEqual(downloader_calls, [SAFE])
        for image in images:
            image.close()
        with self.assertRaisesRegex(Exception, "insuficientes"):
            load_usable_photographs(candidates[:1], 1, downloader)

    def test_automated_batch_cannot_claim_quarantined_photo(self):
        batch = {
            "status": "AUTO_QA_APPROVED", "media_type": "IMAGE",
            "automation": {
                "engine_version": "captapronto-auto-photo-editorial-v1",
                "quality_gate": "GEOMETRY_AND_RIGHTS_PASSED",
            },
            "source_licensing": [{
                "id": "fake", "provider": "WordPress Photo Directory",
                "source_page": QUARANTINED_PAGES[1],
                "license_name": "CC0",
                "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
            }],
            "design_qa": {x: True for x in (
                "mobile_360px", "text_alignment", "safe_margins",
                "optical_balance", "proportions_4x5", "brand_logo",
                "spelling", "rights_review",
            )},
        }
        with self.assertRaisesRegex(AutoPremiumError, "quarentenada"):
            validate_generated_manifest(batch)
        batch["source_licensing"][0]["source_page"] = SAFE
        validate_generated_manifest(batch)


if __name__ == "__main__":
    unittest.main()
