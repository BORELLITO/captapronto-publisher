"""Offline regression tests for next-day creative preview with no publication route."""
from __future__ import annotations

import copy
import hashlib
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

from scripts.daily_creative_preview import CandidateError, prepare_candidate, STATUS
from scripts.auto_premium_sources import AssetSourceError

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime.fromisoformat("2026-11-19T08:10:00-03:00")


def source(i: int) -> dict:
    return {
        "id": f"{i:040x}", "title": f"Modern residential building facade with architecture {i}",
        "provider": "Wikimedia Commons",
        "source_page": f"https://commons.wikimedia.org/wiki/File:Desk_{i}.jpg",
        "download_url": f"https://upload.wikimedia.org/fake/{i}.jpg",
        "artist": f"Photographer {i}",
        "license_name": "CC0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "width": 2500, "height": 3000,
    }


def mock_facade_photo(item=None, *, base=(91, 100, 105)):
    """Texture-bearing offline fixture; uniform flat panels must fail QA."""
    im = Image.new("RGB", (2400, 3000), base)
    draw = ImageDraw.Draw(im)
    # Building-like repeating facade slats covering the measured pixel region.
    # This is TEST DATA, never a licensed/approved production photo.
    for x in range(0, 2400, 126):
        draw.rectangle((x, 0, x + 48, 2999),
                       fill=tuple(min(255, c + 36) for c in base))
    for y in range(120, 3000, 340):
        draw.rectangle((0, y, 2399, y + 30),
                       fill=tuple(max(0, c - 22) for c in base))
    return im


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cp-creative-test-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for folder in ("content", "state"):
            (self.root / folder).mkdir()
        self.config = json.loads(
            (ROOT / "content/editorial_config.json").read_text(encoding="utf-8")
        )
        (self.root / "content/editorial_config.json").write_text(json.dumps(self.config))
        (self.root / "content/editorial_state.json").write_text(
            json.dumps({"sequence": 48, "history": []}))
        (self.root / "content/queue.json").write_text(json.dumps({"posts": []}))
        (self.root / "state/published.json").write_text(json.dumps({"published": {}}))
        self.day = NOW.date().fromisoformat("2026-11-20")

    def files_unchanged(self):
        return {
            name: hashlib.sha256((self.root / name).read_bytes()).hexdigest()
            for name in (
                "content/editorial_config.json", "content/editorial_state.json",
                "content/queue.json", "state/published.json",
            )
        }

    def test_tomorrow_image_candidate_real_jpeg_sha_no_content_mutation(self):
        baseline = self.files_unchanged()
        result = prepare_candidate(
            root=self.root, current=NOW,
            search=lambda terms, block, need, day: [source(1), source(2)],
            download=mock_facade_photo,
        )
        self.assertEqual(result["status"], STATUS)
        self.assertEqual(result["date"], "2026-11-20")
        self.assertEqual(result["format"], "IMAGE")
        self.assertEqual(result["sequence_snapshot"], 48)
        self.assertEqual(result["provenance"], "UNAPPROVED_PROPOSAL_NO_INSTAGRAM_WRITE")
        self.assertFalse(result["can_publish"])
        self.assertFalse(result["can_stage"])
        self.assertFalse(result["can_sign_visual_release"])
        self.assertEqual(len(result["media"]), 1)
        self.assertEqual(self.files_unchanged(), baseline)
        self.assertFalse((self.root / "content/approved_batches").exists())
        self.assertFalse((self.root / "content/approved_media").exists())
        self.assertFalse((self.root / "content/media_registry.json").exists())
        saved = self.root / "reports/daily_creative_preview/2026-11-20"
        self.assertTrue((saved / "candidate.json").exists())
        media = result["media"][0]
        with Image.open(saved / media["original"]) as im:
            self.assertEqual(im.size, (2160, 2700))
            self.assertEqual(im.format, "JPEG")
        with Image.open(saved / media["mobile"]) as im:
            self.assertEqual(im.size, (360, 450))
        self.assertEqual(
            hashlib.sha256((saved / media["original"]).read_bytes()).hexdigest(),
            media["original_sha256"],
        )
        self.assertEqual(
            hashlib.sha256((saved / media["mobile"]).read_bytes()).hexdigest(),
            media["mobile_sha256"],
        )
        self.assertEqual(result["style_lock"]["version"], "approved-photo-editorial-v1")
        self.assertTrue(result["style_lock"]["render_diagnostics"][0]["full_bleed_photo"])
        self.assertTrue(result["style_lock"]["render_diagnostics"][0]["serif_headline"])
        self.assertFalse(result["style_lock"]["render_diagnostics"][0]["dominant_flat_panel"])
        self.assertTrue(all(value == "PENDING" for key, value in
                            result["review_requirements"].items()
                            if key != "caption_exact_sha256"))
        duplicate = prepare_candidate(
            root=self.root, current=NOW,
            search=lambda *_: self.fail("search must be idempotent"),
        )
        self.assertEqual(duplicate["status"], "EXISTING_CANDIDATE_NOT_APPROVED")

    def test_six_slide_carousel_stays_unapproved(self):
        (self.root / "content/editorial_state.json").write_text(
            json.dumps({"sequence": 49, "history": []})
        )
        original = self.files_unchanged()
        def unique_scene(row):
            """Six distinct geometric source fixtures; never reused backgrounds."""
            code = int(row["id"], 16)
            canvas = Image.new("RGB", (2600, 3100), (230, 215, 199))
            draw = ImageDraw.Draw(canvas)
            for k in range(11):
                x = (code * 311 + k * 503 + k * k * 47) % 2370
                y = (code * 491 + k * 311 + k * k * 119) % 2790
                draw.rectangle((x, y, x + 115, y + 250),
                               fill=((code * 29 + k * 23) % 230,
                                     (code * 41 + k * 13) % 220,
                                     (code * 59 + k * 37) % 220))
            return canvas

        result = prepare_candidate(
            root=self.root, current=NOW,
            # Fixture isolates multi-slide rendering from semantic discovery.
            # Deliberately rich metadata supports each of the new scene gates;
            # no invented real-world licensing or aesthetic approval is implied.
            search=lambda _t, _b, need, _d: [
                {**source(i), "title": (
                    "Modern residential building entrance on residential street; "
                    "real estate camera, vacant property exterior, for sale sign, "
                    "professional office meeting and work desk"
                )} for i in range(1, need + 2)
            ],
            download=unique_scene,
        )
        self.assertEqual(result["status"], STATUS)
        self.assertEqual(result["format"], "CAROUSEL")
        self.assertEqual(result["sequence_snapshot"], 49)
        self.assertEqual(len(result["media"]), 6)
        self.assertEqual(len(result["sources_unverified_for_release"]), 6)
        self.assertEqual(len({x["original_sha256"] for x in result["media"]}), 6)
        self.assertEqual(self.files_unchanged(), original)
        self.assertFalse((self.root / "content/approved_media").exists())

    def test_blocks_any_already_queued_published_or_approved_date(self):
        orig = self.files_unchanged()
        for scenario in ("queue", "published", "approved"):
            with self.subTest(scenario=scenario):
                queue = self.root / "content/queue.json"
                ledger = self.root / "state/published.json"
                approved = self.root / "content/approved_batches/2026-11-20.json"
                queue.write_text(json.dumps({"posts": []}))
                ledger.write_text(json.dumps({"published": {}}))
                approved.unlink(missing_ok=True)
                if scenario == "queue":
                    queue.write_text(json.dumps({
                        "posts": [{"id": "captapronto-2026-11-20-001"}]
                    }))
                elif scenario == "published":
                    ledger.write_text(json.dumps({"published": {
                        "captapronto-2026-11-20-001": {"verified": True}
                    }}))
                else:
                    approved.parent.mkdir(parents=True, exist_ok=True)
                    approved.write_text("{}")
                report = prepare_candidate(
                    root=self.root, current=NOW,
                    search=lambda *_: self.fail("Must not search for occupied date"),
                )
                self.assertIn("NO_PREVIEW", report["status"])
                self.assertNotEqual(report["status"], STATUS)
                self.assertFalse((self.root / "content/approved_media").exists())

    def test_wrong_account_or_disabled_hold_blocks_without_preview(self):
        for mutation in ("account", "enabled", "release", "gate"):
            with self.subTest(mutation=mutation):
                wrong = copy.deepcopy(self.config)
                if mutation == "account":
                    wrong["account"] = "@victorborelli.imoveis"
                elif mutation == "enabled":
                    wrong["auto_publication"]["enabled"] = True
                elif mutation == "release":
                    wrong["auto_publication"]["release_state"] = "VERIFIED"
                else:
                    wrong["visual_engine"]["production_approval_gate"] = (
                        "human_or_verified_automation"
                    )
                (self.root / "content/editorial_config.json").write_text(
                    json.dumps(wrong)
                )
                with self.assertRaises(CandidateError):
                    prepare_candidate(root=self.root, current=NOW)
                self.assertFalse((self.root / "reports").exists())
        (self.root / "content/editorial_config.json").write_text(json.dumps(self.config))

    def test_retries_scenic_references_after_rejected_generic_notebook(self):
        calls = []
        def discovery(terms, blocked, needed, date_key):
            calls.append(tuple(terms))
            if len(calls) == 1:
                return [{
                    **source(88),
                    "id": "ov-d58d11e1-1863-461c-9511-3c0b2087b965",
                    "title": "writing text, random text, text, paper, notebook, pen.",
                    "source_page": "https://wordpress.org/photos/photo/632620a981/",
                }]
            return [source(1),source(2)]
        result = prepare_candidate(
            root=self.root, current=NOW, search=discovery,
            download=lambda item: mock_facade_photo(item, base=(122, 135, 140)),
        )
        self.assertEqual(len(calls),2)
        self.assertEqual(result["status"],STATUS)
        self.assertEqual(result["source_photo_ids"],[source(1)["id"]])
        self.assertNotIn("632620a981",json.dumps(result))
        self.assertFalse(result["can_publish"])

    def test_repeated_generic_sources_get_style_veto_no_preview(self):
        generic = {
            **source(77),
            "title":"writing text, random text, text, paper, notebook, pen.",
        }
        report=prepare_candidate(
            root=self.root,current=NOW,
            search=lambda *_:[generic],
            download=lambda item: self.fail("Rejected scene cannot be downloaded"),
        )
        self.assertEqual(report["status"],"STYLE_SOURCE_VETO_NO_PREVIEW")
        self.assertFalse(report["can_publish"])
        self.assertFalse((self.root/"reports/daily_creative_preview/2026-11-20").exists())

    def test_old_artifact_title_auto_rotates_to_distinct_new_topic(self):
        original = self.files_unchanged()
        prior = [{
            "post_id": "captapronto-2026-11-19-001",
            "topic_id": "promessa-preco",
            "source_photo_ids": ["used"],
            "source_pages": ["https://wordpress.org/photos/photo/010101aaa/"],
            "headline": "A diferença entre hipótese e preço",
            "caption": "Legacy rejected copy",
            "photo_dhash64": [],
        }]
        result = prepare_candidate(
            root=self.root, current=NOW, candidate_history=prior,
            # This fixture tests editorial rotation, not a mismatched photo;
            # it must contain a context-rich professional scene that remains
            # valid for the rotated topic without relaxing production gates.
            search=lambda _terms, _blocked, _count, _day: [
                {**source(i), "title": (
                    "Modern residential facade beside professional meeting "
                    "in real estate office interior around office desk"
                )} for i in (1, 2, 3)
            ],
            download=mock_facade_photo,
        )
        self.assertEqual(result["status"], STATUS)
        self.assertNotEqual(result["topic_id"], "promessa-preco")
        self.assertNotEqual(result["brief"]["hook_draft"],
                            "A diferença entre hipótese e preço")
        self.assertEqual(result["sequence_snapshot"], 48)
        self.assertEqual(result["format"], "IMAGE")
        self.assertFalse(result["can_publish"])
        self.assertEqual(self.files_unchanged(), original)
        self.assertFalse((self.root / "content/approved_media").exists())

    def test_topic_exhaustion_never_falls_back_to_repetition(self):
        from scripts.editorial_brief import ANGLES
        prior = [{
            "post_id": f"captapronto-2026-11-{i+1:02d}-001",
            "topic_id": a[0],
            "headline": a[3],
            "source_photo_ids": [f"used-{i}"],
            "source_pages": [f"https://wordpress.org/photos/photo/aaa{i:03x}/"],
            "photo_dhash64": [],
        } for i, a in enumerate(ANGLES)]
        out = prepare_candidate(
            root=self.root, current=NOW, candidate_history=prior,
            search=lambda *_: self.fail("No topic may be reused"),
        )
        self.assertEqual(out["status"], "REPEATED_EDITORIAL_NO_PREVIEW")
        self.assertFalse(out["can_publish"])
        self.assertFalse((self.root / "reports/daily_creative_preview/2026-11-20").exists())

    def test_private_draft_source_rejected_even_with_alternate_photo_id(self):
        # Use distinct editorial wording so that source veto is independently exercised.
        used = source(101)
        prior = [{
            "post_id": "captapronto-2026-11-17-001",
            "source_photo_ids": ["different-identity"],
            "source_pages": [used["source_page"]],
            "headline": "Completely unrelated prior topic",
            "photo_dhash64": [],
        }]
        def discovery(*_):
            return [used, source(2)]
        actual = prepare_candidate(
            root=self.root, current=NOW, candidate_history=prior,
            search=discovery, download=lambda item: mock_facade_photo(item, base=(90, 115, 130)),
        )
        self.assertEqual(actual["status"],STATUS)
        self.assertEqual(actual["source_photo_ids"],[source(2)["id"]])
        self.assertEqual(actual["prior_candidate_artifacts_seen"],1)
        self.assertEqual(len(actual["source_photo_dhash64"]),1)
        self.assertRegex(actual["source_photo_dhash64"][0],r"^[0-9a-f]{16}$")
        self.assertFalse(actual["can_publish"])

    def test_memory_read_failure_blocks_candidate(self):
        from scripts.candidate_memory import CandidateMemoryError
        before = self.files_unchanged()
        with patch("scripts.daily_creative_preview.retrieve_history",
                   side_effect=CandidateMemoryError("Github API unavailable")), \
             patch.dict("os.environ", {"CAPTAPRONTO_REQUIRE_CANDIDATE_MEMORY":"1"}):
            result=prepare_candidate(
                root=self.root,current=NOW,
                search=lambda *_: self.fail("Must not generate with missing private memory"),
            )
        self.assertEqual(result["status"], "CANDIDATE_MEMORY_UNAVAILABLE_NO_PREVIEW")
        self.assertFalse((self.root / "reports/daily_creative_preview/2026-11-20").exists())
        self.assertEqual(self.files_unchanged(), before)

    def test_source_unavailable_is_reported_not_staged(self):
        before = self.files_unchanged()
        report = prepare_candidate(
            root=self.root, current=NOW,
            search=lambda *_: (_ for _ in ()).throw(
                AssetSourceError("provider currently unavailable")
            ),
        )
        self.assertEqual(report["status"], "SOURCE_UNAVAILABLE_NO_PREVIEW")
        self.assertFalse(report["can_publish"])
        self.assertFalse((self.root / "reports/daily_creative_preview/2026-11-20").exists())
        self.assertEqual(self.files_unchanged(), before)
        self.assertFalse((self.root / "content/approved_batches").exists())

    def test_day_outside_week_rejected_before_sources(self):
        from datetime import date
        for bad_day in (date(2026, 11, 18), date(2026, 11, 27)):
            with self.subTest(day=bad_day), self.assertRaises(CandidateError):
                prepare_candidate(root=self.root, current=NOW, date_override=bad_day)
        self.assertFalse((self.root / "reports").exists())


if __name__ == "__main__":
    unittest.main()
