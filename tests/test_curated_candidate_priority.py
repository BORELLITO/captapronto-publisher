"""Preview-only integration: exact SHA-pinned catalog outranks random discovery."""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

from scripts.curated_photo_library import CuratedPhotoError
from scripts.daily_creative_preview import STATUS, prepare_candidate

ROOT=Path(__file__).resolve().parents[1]
NOW=datetime.fromisoformat("2026-11-19T08:10:00-03:00")


def brief(kind="IMAGE",topic="caderno-desorganizado"):
    return {
        "schema_version":1, "status":"BRIEF_ONLY_NOT_APPROVED",
        "post_id":"captapronto-2026-11-20-001", "date":"2026-11-20",
        "account":"@metodocaptapronto",
        "expected_sequence":48 if kind=="IMAGE" else 49,
        "media_type":kind,
        "topic_id":topic,"topic_pillar":"metodo",
        "hook_draft":"Anotar não basta",
        "factual_boundary":"Informação útil precisa ser localizável e atualizada",
        "visual":{"layout_id":"documental-close"},
        "gates":{"ready_to_publish":False},
    }


def mock_photo(source):
    # Distinct photographic-like pattern; no internet.
    im=Image.new("RGB",(1536,2048),(130,140,135))
    draw=ImageDraw.Draw(im)
    for i in range(12):
        draw.rectangle((105*i,132*i,105*i+150,132*i+230),
                       fill=(70+i*11,110+i*7,98+i*8))
    return im


class CuratedCandidateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="cp-curated-pipeline-")
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        for sub in ("content","state"):
            (self.root/sub).mkdir()
        for file in (
            "content/editorial_config.json",
            "content/curated_photo_shortlist_v1.json",
        ):
            target=self.root/file
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(ROOT/file,target)
        (self.root/"state/published.json").write_text('{"published":{}}')
        (self.root/"content/queue.json").write_text('{"posts":[]}')
        (self.root/"content/editorial_state.json").write_text(
            '{"sequence":48,"history":[]}'
        )

    def no_search(self,*_):
        self.fail("Pinned catalog must not silently fall back to random discovery.")

    def test_chooses_distinct_topic_with_pinned_photo_before_random_sources(self):
        calls = []
        def storyline(day, state, queue, ledger, cfg, *, excluded_topic_ids):
            calls.append(set(excluded_topic_ids))
            if "horario-abordagem" not in excluded_topic_ids:
                return brief(topic="horario-abordagem")
            return brief(topic="caderno-desorganizado")
        with patch("scripts.daily_creative_preview.make_brief",
                   side_effect=storyline):
            report=prepare_candidate(
                root=self.root,current=NOW,candidate_history=[],
                search=self.no_search,curated_downloader=mock_photo,
            )
        self.assertEqual(report["status"],STATUS)
        self.assertEqual(report["topic_id"],"caderno-desorganizado")
        self.assertEqual(report["topic_selection"],"CURATED_PINNED_SCENE_FIRST")
        self.assertEqual(report["source_photo_ids"],["curated-wp-2664712340"])
        self.assertEqual(calls[0],set())
        self.assertIn("horario-abordagem",calls[1])
        self.assertFalse(report["can_publish"])

    def test_if_all_pinned_photos_previously_used_never_choose_random_substitute(self):
        prior=[{
            "post_id":"captapronto-2026-11-19-001",
            "headline":"Diferente do tema de hoje",
            "topic_id":"historical-other",
            "source_photo_ids":[
                "curated-wp-2664712340","curated-wp-75966e418e",
                "curated-wp-2226a1fcdb", "curated-wp-54687c82e4"
            ],
            "source_pages":[
                "https://wordpress.org/photos/photo/2664712340/",
                "https://wordpress.org/photos/photo/75966e418e/",
                "https://wordpress.org/photos/photo/2226a1fcdb/",
                "https://wordpress.org/photos/photo/54687c82e4/"
            ],
            "photo_dhash64":[],
        }]
        with patch("scripts.daily_creative_preview.make_brief",
                   return_value=brief(topic="caderno-desorganizado")):
            report=prepare_candidate(
                root=self.root,current=NOW,candidate_history=prior,
                search=self.no_search,
                curated_downloader=lambda _: self.fail("Cannot reuse an old image"),
            )
        self.assertEqual(report["status"],
                         "CURATED_LIBRARY_NO_FRESH_MATCHING_TOPIC_NO_PREVIEW")
        self.assertFalse(report["can_publish"])
        self.assertFalse((self.root/"reports/daily_creative_preview/2026-11-20").exists())

    def test_notebook_source_selected_when_old_office_source_was_used(self):
        # Prior review uses one office source; exact ID and canonical page block
        # that old photo, while the genuinely distinct SHA-pin remains eligible.
        previous = [{
            "post_id": "captapronto-2026-11-19-001",
            "topic_id": "unrelated",
            "headline": "Another topic unrelated to notes",
            "source_photo_ids": ["curated-wp-54687c82e4"],
            "source_pages": ["https://wordpress.org/photos/photo/54687c82e4/"],
            "photo_dhash64": [],
        }]
        with patch("scripts.daily_creative_preview.make_brief", return_value=brief()):
            report = prepare_candidate(
                root=self.root, current=NOW, candidate_history=previous,
                search=self.no_search, curated_downloader=mock_photo,
            )
        self.assertEqual(report["status"], STATUS)
        self.assertEqual(report["source_photo_ids"], ["curated-wp-2664712340"])
        self.assertEqual(report["source_selection"],
                         "PINNED_CURATED_SOURCE_SHA256_REVIEW_ONLY")
        self.assertFalse(report["can_publish"])
        self.assertFalse(report["can_stage"])

    def test_pinned_notebook_selected_for_note_taking_and_remains_unapproved(self):
        with patch("scripts.daily_creative_preview.make_brief",return_value=brief()):
            report=prepare_candidate(
                root=self.root,current=NOW,candidate_history=[],
                search=self.no_search,curated_downloader=mock_photo,
            )
        self.assertEqual(report["status"],STATUS)
        self.assertEqual(report["source_selection"],
                         "PINNED_CURATED_SOURCE_SHA256_REVIEW_ONLY")
        self.assertEqual(report["source_photo_ids"],["curated-wp-2664712340"])
        self.assertEqual(report["source_photo_dhash64"].__len__(),1)
        self.assertEqual(len(report["media"]),1)
        self.assertFalse(report["can_publish"])
        self.assertFalse(report["can_stage"])
        self.assertFalse(report["can_sign_visual_release"])
        self.assertEqual(
            report["review_requirements"]["independent_final_art_qa"],"PENDING"
        )
        self.assertFalse((self.root/"content/approved_batches").exists())

    def test_pinned_image_hash_failure_blocks_entire_day_without_fallback(self):
        def mismatched(_):
            raise CuratedPhotoError("CURATED_CONTENT_SHA_CHANGED_FAIL_CLOSED")
        with patch("scripts.daily_creative_preview.make_brief",return_value=brief()):
            report=prepare_candidate(
                root=self.root,current=NOW,candidate_history=[],
                search=self.no_search,curated_downloader=mismatched,
            )
        self.assertEqual(report["status"],"CURATED_SOURCE_INVALID_NO_PREVIEW")
        self.assertFalse(report["can_publish"])
        self.assertFalse((self.root/"reports/daily_creative_preview/2026-11-20").exists())

    def test_insufficient_distinct_curated_photos_block_six_slide_carousel(self):
        with patch("scripts.daily_creative_preview.make_brief",
                   return_value=brief(kind="CAROUSEL")):
            report=prepare_candidate(
                root=self.root,current=NOW,candidate_history=[],
                search=self.no_search,
                curated_downloader=lambda _: self.fail("No download required"),
            )
        self.assertEqual(report["status"],
                         "CURATED_LIBRARY_NEEDS_MORE_DISTINCT_SCENES_NO_PREVIEW")
        self.assertFalse(report["can_publish"])
        self.assertFalse((self.root/"content/approved_media").exists())

    def test_same_day_revision_keeps_topic_photo_and_cannot_publish(self):
        # Two DIFFERENT rejected review attempts for the same date must not
        # permanently exhaust the photo library for a corrected private render.
        newer = {
            "post_id": "captapronto-2026-11-20-001", "date": "2026-11-20",
            "topic_id": "caderno-desorganizado", "layout_id": "documental-close",
            "headline": "Anotar não basta",
            "source_photo_ids": ["curated-wp-2664712340"],
            "source_pages": ["https://wordpress.org/photos/photo/2664712340/"],
            "photo_dhash64": [],
        }
        older = {**newer, "topic_id": "observacao-e-fato",
                 "source_photo_ids": ["curated-wp-75966e418e"],
                 "source_pages": ["https://wordpress.org/photos/photo/75966e418e/"]}
        with patch("scripts.daily_creative_preview.make_brief",
                   return_value=brief()):
            blocked = prepare_candidate(
                root=self.root, current=NOW, candidate_history=[newer, older],
                search=self.no_search,
                curated_downloader=lambda _: self.fail("Regular mode cannot repeat"),
            )
        self.assertEqual(blocked["status"],
                         "CURATED_LIBRARY_NO_FRESH_MATCHING_TOPIC_NO_PREVIEW")
        with patch("scripts.daily_creative_preview.make_brief",
                   return_value=brief()):
            revised = prepare_candidate(
                root=self.root, current=NOW, candidate_history=[newer, older],
                same_day_revision=True, search=self.no_search,
                curated_downloader=mock_photo,
            )
        self.assertEqual(revised["status"], STATUS)
        self.assertEqual(revised["topic_id"], newer["topic_id"])
        self.assertEqual(revised["source_photo_ids"], newer["source_photo_ids"])
        self.assertEqual(revised["brief"]["visual"]["layout_id"],
                         newer["layout_id"])
        self.assertEqual(revised["review_revision"]["mode"],
                         "SAME_DATE_SOURCE_AND_TOPIC_LOCKED_REVIEW_ONLY")
        self.assertFalse(revised["can_publish"])
        self.assertFalse(revised["can_stage"])
        self.assertFalse(revised["can_sign_visual_release"])

    def test_same_date_invalid_office_scene_replaced_with_real_notebook_review_only(self):
        # A historical preview may have correct copy but the WRONG photograph.
        # Replacing that photo is permitted only in PUBLISH_HOLD and only
        # when the old source now fails the explicit topic scene gate.
        old = {
            "post_id": "captapronto-2026-11-20-001",
            "date": "2026-11-20",
            "topic_id": "processo-sem-notas",
            "layout_id": "documental-close",
            "headline": "Memória não é método",
            "source_photo_ids": ["curated-wp-2226a1fcdb"],
            "source_pages": ["https://wordpress.org/photos/photo/2226a1fcdb/"],
            "photo_dhash64": [],
        }
        fixed_brief = {**brief(topic="processo-sem-notas"),
                       "hook_draft": "Memória não é método"}
        with patch("scripts.daily_creative_preview.make_brief",
                   return_value=fixed_brief):
            result = prepare_candidate(
                root=self.root, current=NOW,
                candidate_history=[old], same_day_revision=True,
                search=self.no_search, curated_downloader=mock_photo,
            )
        self.assertEqual(result["status"], STATUS)
        self.assertEqual(result["post_id"], old["post_id"])
        self.assertEqual(result["topic_id"], old["topic_id"])
        self.assertEqual(result["brief"]["hook_draft"], old["headline"])
        self.assertEqual(result["source_photo_ids"], ["curated-wp-2664712340"])
        self.assertEqual(
            result["review_revision"]["mode"],
            "SAME_DATE_INVALID_SCENE_SOURCE_REPLACED_REVIEW_ONLY",
        )
        self.assertEqual(
            result["review_revision"]["replacement_reason"],
            "OLD_SOURCE_FAILS_EXPLICIT_TOPIC_SCENE_GATE",
        )
        self.assertFalse(result["can_publish"])
        self.assertFalse(result["can_stage"])
        self.assertFalse(result["can_sign_visual_release"])
        self.assertFalse((self.root/"content/approved_batches").exists())

    def test_same_date_replacement_never_silently_changes_headline_or_fakes_missing_pin(self):
        old = {
            "post_id": "captapronto-2026-11-20-001", "date": "2026-11-20",
            "topic_id": "processo-sem-notas",
            "layout_id": "documental-close", "headline": "Memória não é método",
            "source_photo_ids": ["curated-wp-2226a1fcdb"],
            "source_pages": ["https://wordpress.org/photos/photo/2226a1fcdb/"],
            "photo_dhash64": [],
        }
        mismatched_brief = {**brief(topic="processo-sem-notas"),
                            "hook_draft": "Mudou o assunto sem aprovação"}
        with patch("scripts.daily_creative_preview.make_brief",
                   return_value=mismatched_brief):
            result = prepare_candidate(
                root=self.root, current=NOW, candidate_history=[old],
                same_day_revision=True, search=self.no_search,
                curated_downloader=lambda _: self.fail("Cannot download changed copy"),
            )
        self.assertEqual(result["status"], "REVISION_SOURCE_UNAVAILABLE_NO_PREVIEW")
        self.assertFalse(result["can_publish"])
        self.assertFalse((self.root/"reports/daily_creative_preview/2026-11-20").exists())

    def test_same_day_revision_never_bypasses_older_day_source_veto(self):
        same = {
            "post_id": "captapronto-2026-11-20-001", "date": "2026-11-20",
            "topic_id": "caderno-desorganizado", "layout_id": "documental-close",
            "headline": "Anotar não basta",
            "source_photo_ids": ["curated-wp-2664712340"],
            "source_pages": ["https://wordpress.org/photos/photo/2664712340/"],
            "photo_dhash64": [],
        }
        different_day = {**same, "post_id": "captapronto-2026-11-19-001",
                         "date": "2026-11-19", "headline": "Outra pauta"}
        with patch("scripts.daily_creative_preview.make_brief",
                   return_value=brief()):
            report = prepare_candidate(
                root=self.root, current=NOW,
                candidate_history=[same, different_day],
                same_day_revision=True, search=self.no_search,
                curated_downloader=lambda _: self.fail("Cross-day photo veto"),
            )
        self.assertEqual(report["status"],
                         "REVISION_SOURCE_UNAVAILABLE_NO_PREVIEW")
        self.assertFalse(report["can_publish"])

    def test_same_day_revision_rejects_corrupt_date_or_unpinned_source(self):
        same = {
            "post_id": "captapronto-2026-11-20-001", "date": "2026-11-19",
            "topic_id": "caderno-desorganizado", "layout_id": "documental-close",
            "headline": "Anotar não basta",
            "source_photo_ids": ["curated-wp-2664712340"],
            "source_pages": [], "photo_dhash64": [],
        }
        report = prepare_candidate(root=self.root, current=NOW,
                                   candidate_history=[same],
                                   same_day_revision=True, search=self.no_search)
        self.assertEqual(report["status"], "REVISION_HISTORY_DATE_MISMATCH_NO_PREVIEW")
        same["date"] = "2026-11-20"
        same["source_photo_ids"] = ["curated-wp-not-pinned"]
        with patch("scripts.daily_creative_preview.make_brief",
                   return_value=brief()):
            report = prepare_candidate(
                root=self.root, current=NOW, candidate_history=[same],
                same_day_revision=True, search=self.no_search,
                curated_downloader=lambda _: self.fail("Unpinned source"),
            )
        self.assertEqual(report["status"], "REVISION_SOURCE_UNAVAILABLE_NO_PREVIEW")
        self.assertFalse((self.root/"content/approved_batches").exists())

    def test_invalid_catalog_disables_candidate_creation(self):
        p=self.root/"content/curated_photo_shortlist_v1.json"
        j=json.loads(p.read_text())
        j["account"]="@victorborelli.imoveis"
        p.write_text(json.dumps(j))
        with patch("scripts.daily_creative_preview.make_brief",return_value=brief()):
            report=prepare_candidate(root=self.root,current=NOW,
                                     candidate_history=[],search=self.no_search)
        self.assertEqual(report["status"],"CURATED_LIBRARY_INVALID_NO_PREVIEW")
        self.assertFalse(report["can_publish"])


if __name__=="__main__":
    unittest.main()
