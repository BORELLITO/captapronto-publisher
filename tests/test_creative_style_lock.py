"""CAPTAPRONTO style lock: use approved human art, never the rejected candidate."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from scripts.creative_style_lock import (
    ACC, CTA_BY_TOPIC, ROOT, StyleLockError, VERSION,
    assert_distinct_photos, eligible_sources, load_style_lock,
    audit_nonflat_photo_field, render_style_locked_preview, _photographic_base,
)
from scripts.editorial_brief import ANGLES

BLOCKED="https://wordpress.org/photos/photo/632620a981/"


def src(i, title="Modern residential building exterior with architecture"):
    return {
        "id": f"source-{i}",
        "source_page": f"https://wordpress.org/photos/photo/{i:08x}/",
        "title": title,
        "artist": f"Photo {i}",
        "license_name": "CC0",
        "provider": "WordPress Photo Directory",
    }


def scene(code):
    im=Image.new("RGB", (1300, 1650), (200, 191, 175))
    d=ImageDraw.Draw(im)
    for n in range(13):
        x=(code*123+n*311+n*n*23)%1120
        y=(code*223+n*79+n*n*31)%1390
        d.rectangle((x,y,x+110,y+230),fill=((code*37+n*33)%230, 100+n*9, (n*21+code*57)%230))
    return im


def sample_brief(topic="promessa-preco", typ="IMAGE"):
    return {
        "account":ACC,
        "post_id":"captapronto-2026-11-20-001",
        "media_type":typ,
        "expected_sequence":48 if typ=="IMAGE" else 49,
        "hook_draft":"A diferença entre hipótese e preço",
        "factual_boundary":"Valor estimado não deve ser apresentado como avaliação comprovada",
        "topic_id":topic,
        "visual":{"layout_id":"documental-close"},
    }


class StyleLockTests(unittest.TestCase):
    def test_reference_is_exact_one_human_approved_carousel(self):
        ref=load_style_lock()
        self.assertEqual(ref["style_lock_version"],VERSION)
        self.assertEqual(ref["approved_reference"]["approved_unit_count"],1)
        self.assertEqual(len(ref["approved_reference"]["expected_slide_blob_sha"]),6)
        self.assertEqual(len(ref["_anchor_digest_sha256"]),64)
        self.assertIn(BLOCKED,ref["_blocked_pages"])

    def test_rejection_cannot_become_positive_or_modified(self):
        ref=load_style_lock()
        with tempfile.TemporaryDirectory(prefix="cp-reference-") as tmp:
            root=Path(tmp)
            (root/"content/approved_batches").mkdir(parents=True)
            for rel in ("content/approved_batches/2026-11-18.json","content/creative_style_lock_v1.json"):
                dst=root/rel
                dst.parent.mkdir(parents=True,exist_ok=True)
                dst.write_bytes((ROOT/rel).read_bytes())
            local=root/"content/creative_style_lock_v1.json"
            blob=json.loads(local.read_text())
            blob["rejected_examples"][0]["decision"]="HUMAN_APPROVED"
            local.write_text(json.dumps(blob))
            with self.assertRaises(StyleLockError):
                load_style_lock(root)
            blob["rejected_examples"][0]["decision"]="USER_REJECTED_VISUAL"
            blob["approved_reference"]["expected_slide_blob_sha"][0]="a"*40
            local.write_text(json.dumps(blob))
            with self.assertRaises(StyleLockError):
                load_style_lock(root)

    def test_rejected_real_notebook_cannot_reenter_through_any_id(self):
        lock=load_style_lock()
        items=[src(1),src(2),src(3,title="writing text, random text, text, paper, notebook, pen")]
        items+=[{**src(4), "source_page":BLOCKED}, {**src(5), "id":"ov-d58d11e1-1863-461c-9511-3c0b2087b965"}]
        keep=eligible_sources(items,{"history":[]},lock)
        self.assertEqual([s["id"] for s in keep],["source-1","source-2"])

    def test_rejects_used_history_and_near_duplicate_pages(self):
        lock=load_style_lock()
        a,b=src(1),src(2)
        used={"history":[{"source_photo_ids":[a["id"]],"source_pages":[b["source_page"]]}]}
        rows=[a,b,{**src(3),"source_page":src(3)["source_page"]},
              {**src(4),"source_page":src(3)["source_page"]}]
        keep=eligible_sources(rows,used,lock)
        self.assertEqual([r["id"] for r in keep],["source-3"])

    def test_real_city_panorama_is_diagnostic_quarantine_not_user_vote(self):
        lock = load_style_lock()
        page = "https://wordpress.org/photos/photo/89163ef013/"
        self.assertIn(page, lock["_blocked_pages"])
        self.assertIn("ov-65e0ca64-c082-402b-be0c-26afb5e40df1",
                      lock["_blocked_ids"])
        source = {
            **src(9),
            "title": "A panoramic view of an urban landscape featuring residential buildings",
            "source_page": "https://wordpress.org/photos/photo/aaaa0001/",
        }
        kept = eligible_sources([source,src(7)], {"history":[]}, lock)
        self.assertEqual([item["id"] for item in kept], ["source-7"])
        self.assertEqual(lock["approved_reference"]["approved_unit_count"], 1)
        self.assertEqual(lock["diagnostic_source_quarantine"][0]["status"],
                         "ASSISTANT_VISUAL_DIAGNOSTIC_ONLY")

    def test_property_price_post_needs_professional_scene_not_country_house(self):
        lock=load_style_lock()
        country_house={**src(101),"title":"A house in Sikkim India"}
        valid={**src(102),"title":"Modern residential facade and architecture"}
        brief={"topic_id":"promessa-preco"}
        accepted=eligible_sources([country_house,valid],{"history":[]},lock,brief=brief)
        self.assertEqual([item["id"] for item in accepted],["source-102"])
        self.assertIn("https://wordpress.org/photos/photo/69162a2c4d/",
                      lock["_blocked_pages"])
        self.assertTrue(all(r["status"]=="ASSISTANT_VISUAL_DIAGNOSTIC_ONLY"
                            for r in lock["diagnostic_source_quarantine"]))

    def test_notebook_topics_veto_generic_open_plan_offices(self):
        lock = load_style_lock()
        examples = [
            ("processo-sem-notas",
             "Modern office space featuring rows of desks with computers", False),
            ("caderno-desorganizado",
             "Modern office space featuring rows of desks with computers", False),
            ("processo-sem-notas",
             "Copper pen lying on a notebook in focus, the rest blurry.", True),
            ("caderno-desorganizado",
             "Copper pen lying on a notebook in focus, the rest blurry.", True),
            ("processo-sem-notas",
             "Modern office with two large monitors", False),
            ("preparo-documental",
             "Modern office desk with documentation", True),
        ]
        for i, (topic, title, expected) in enumerate(examples, 220):
            with self.subTest(topic=topic, title=title):
                found = eligible_sources(
                    [src(i, title=title)], {"history": []}, lock,
                    brief={"topic_id": topic},
                )
                self.assertEqual(bool(found), expected)

    def test_sensitive_topics_require_contextual_scene_not_generic_building(self):
        lock = load_style_lock()
        checks = [
            ("foto-sem-consentimento", "Modern apartment building exterior", False),
            ("foto-sem-consentimento", "Camera near property with architectural detail", True),
            ("rota-ineficiente", "Modern office meeting", False),
            ("rota-ineficiente", "Residential street in a modern neighborhood", True),
            ("placa-desatualizada", "Modern residential facade", False),
            ("placa-desatualizada", "For sale sign near an apartment building", True),
            ("primeira-observacao", "Modern apartment building with balconies", True),
            ("portao-fechado", "Professional office meeting", False),
            ("portao-fechado", "Building entrance in a modern residential property", True),
            ("sinal-sem-prova", "Modern apartment building with balconies", False),
            ("sinal-sem-prova", "Vacant property exterior of a modern building", True),
        ]
        for i, (topic, title, eligible) in enumerate(checks, 101):
            with self.subTest(topic=topic, title=title):
                found = eligible_sources(
                    [src(i, title=title)], {"history": []}, lock,
                    brief={"topic_id": topic},
                )
                self.assertEqual(bool(found), eligible)
        self.assertTrue(all(row.get("status") != "HUMAN_APPROVED"
                            for row in lock["diagnostic_source_quarantine"]))

    def test_real_first_scout_rejection_is_assistant_diagnostic_only(self):
        lock = load_style_lock()
        page = "https://wordpress.org/photos/photo/1466205ba9/"
        self.assertIn(page, lock["_blocked_pages"])
        record = next(x for x in lock["diagnostic_source_quarantine"]
                      if x["source_page"] == page)
        self.assertEqual(record["status"], "ASSISTANT_VISUAL_DIAGNOSTIC_ONLY")
        self.assertEqual(record["publication"], "NOT_PUBLISHED")
        self.assertEqual(record["reference_use"],
                         "DIAGNOSTIC_QUARANTINE_NOT_USER_LABEL")
        self.assertEqual(record["audit_run_id"], 44660896126)
        self.assertEqual(record["original_sha256"],
                         "2be0a7fe9ed38a9a8feb495b8799b3e870c7c1a9941827a07c905c368261f40f")
        copied = {**src(200, title="Modern residential street of houses"),
                  "source_page": page, "id": "renamed-external-photo"}
        self.assertEqual(
            eligible_sources([copied], {"history": []}, lock,
                             brief={"topic_id": "primeira-observacao"}),
            [],
        )
        self.assertTrue(all(x.get("publication") == "NOT_PUBLISHED"
                            for x in lock["diagnostic_source_quarantine"]))

    def test_source_renaming_does_not_bypass_visual_repeat(self):
        im=scene(1)
        with self.assertRaisesRegex(StyleLockError,"Visually repeated"):
            assert_distinct_photos([im,im.copy()])
        im.close()

    def test_all_editorial_topics_receive_distinct_cta(self):
        self.assertEqual({row[0] for row in ANGLES},set(CTA_BY_TOPIC))
        self.assertEqual(len(CTA_BY_TOPIC),len(set(CTA_BY_TOPIC.values())))
        self.assertFalse(any("06/06" in s for s in CTA_BY_TOPIC.values()))

    def test_full_bleed_single_refuses_template_and_remains_unapproved(self):
        lock=load_style_lock()
        with tempfile.TemporaryDirectory(prefix="cp-style-unit-") as temp:
            img=scene(3)
            try:
                outputs,metrics=render_style_locked_preview(sample_brief(),[img],Path(temp),lock=lock)
                self.assertEqual(len(outputs),1)
                q=metrics[0]
                self.assertEqual(q["style_lock_version"],VERSION)
                self.assertTrue(q["full_bleed_photo"])
                self.assertTrue(q["serif_headline"])
                self.assertFalse(q["dominant_flat_panel"])
                self.assertIs(q["release_approved"],False)
                self.assertEqual(q["source_photo_index"],0)
                self.assertGreaterEqual(q["text_metrics"][0]["font_px"],134)
                self.assertEqual(q["text_metrics"][0]["font_family"],"serif")
                # Mobile contrast is a renderer obligation, not aesthetic approval.
                self.assertGreaterEqual(q["text_metrics"][1]["contrast_stroke_px"],4)
                # Mobile-first IMAGE footer is a two-line optical group,
                # fully legible at 360px with no dominant dark outline.
                footer = q["footer_metrics"]
                self.assertEqual(footer["layout"], "TWO_LINE_MOBILE_FIRST_IMAGE_ONLY")
                self.assertGreaterEqual(footer["font_px"] / 6, 12)
                self.assertGreaterEqual(footer["note_font_px"] / 6, 10)
                self.assertGreaterEqual(footer["official_avatar_icon_px"] / 6, 16)
                self.assertEqual(footer["contrast_stroke_px"], 1)
                self.assertLess(footer["brand_y"], footer["note_y"])
                self.assertEqual(footer["logo_source"], "OFFICIAL_AVATAR")
                self.assertIs(q["release_approved"],False)
                self.assertTrue(Path(outputs[0]["path"]).exists())
                with Image.open(outputs[0]["path"]) as render:
                    self.assertEqual(render.size,(2160,2700))
                    # A real photographic pattern is retained across the lower half.
                    self.assertGreater(len(render.resize((50,50)).getcolors(10000) or []),120)
            finally:
                img.close()

    def test_refined_art_direction_gradient_is_local_and_preserves_photo(self):
        # Independently inspect rendered pixels. A localized petrol gradient
        # must protect the headline without replacing the photo by a flat panel.
        photo = Image.new("RGB", (2160, 2700), (181, 172, 161))
        try:
            output = _photographic_base(photo, 1)
            try:
                left_top = sum(output.getpixel((150, 150)))
                right_top = sum(output.getpixel((2000, 150)))
                right_middle = sum(output.getpixel((2000, 1550)))
                right_footer = sum(output.getpixel((2000, 2630)))
                self.assertLess(left_top + 100, right_top)
                self.assertGreater(right_middle, right_top)
                self.assertGreater(right_middle, right_footer + 40)
                self.assertEqual(photo.getpixel((150, 150)), (181, 172, 161))
            finally:
                output.close()
        finally:
            photo.close()

    def test_refined_hierarchy_official_logo_and_preview_only(self):
        lock = load_style_lock()
        with tempfile.TemporaryDirectory(prefix="cp-refined-review-") as tmp:
            image = scene(18)
            try:
                _, diagnostics = render_style_locked_preview(
                    sample_brief(topic="observacao-e-fato"),
                    [image], Path(tmp), lock=lock,
                )
                d = diagnostics[0]
                headline_end = d["text_metrics"][0]["rect"][3]
                rule_y = d["art_direction"]["text_rule_y"]
                support_start = d["text_metrics"][1]["rect"][1]
                self.assertGreaterEqual(rule_y, headline_end + 65)
                self.assertLess(rule_y - headline_end, 200)
                self.assertGreaterEqual(support_start - rule_y, 70)
                self.assertGreaterEqual(d["text_metrics"][1]["font_px"], 110)
                self.assertEqual(d["art_direction"]["overlay"],
                                 "SMOOTH_LOCAL_PETROL_VIGNETTE")
                self.assertEqual(d["footer_metrics"]["official_avatar_icon_px"], 100)
                self.assertEqual(d["footer_metrics"]["font_px"], 76)
                self.assertEqual(d["footer_metrics"]["note_font_px"], 64)
                self.assertEqual(d["footer_metrics"]["contrast_stroke_px"], 1)
                self.assertEqual(d["footer_metrics"]["layout"], "TWO_LINE_MOBILE_FIRST_IMAGE_ONLY")
                self.assertFalse(d["art_direction"]["publication_approved"])
                self.assertFalse(d["release_approved"])
                self.assertFalse(d["pixel_audit"]["aesthetic_approved"])
            finally:
                image.close()

    def test_actual_approved_images_pass_nonflat_but_split_panel_fails(self):
        for index in range(1,7):
            path = ROOT / "content/approved_media/2026-11-18" / f"slide_{index:02d}.jpg"
            with self.subTest(index=index), Image.open(path) as im:
                report = audit_nonflat_photo_field(im)
                self.assertTrue(report["flat_panel_veto_passed"])
                self.assertGreater(report["right_middle_luma_stddev"], 10)
                self.assertFalse(report["aesthetic_approved"])
        bad = Image.new("RGB", (2160,2700),(18,58,64))
        try:
            with self.assertRaisesRegex(StyleLockError,"flat image panel"):
                audit_nonflat_photo_field(bad)
        finally:
            bad.close()

    def test_carousel_requires_six_distinct_photographs(self):
        lock=load_style_lock()
        pics=[scene(i) for i in range(1,7)]
        try:
            with tempfile.TemporaryDirectory(prefix="cp-style-six-") as temp:
                frames,checks=render_style_locked_preview(sample_brief(typ="CAROUSEL"),pics,Path(temp),lock=lock)
                self.assertEqual(len(frames),6)
                self.assertEqual([x["source_photo_index"] for x in checks],list(range(6)))
                self.assertTrue(all(x["full_bleed_photo"] for x in checks))
                # Approved 18-Nov carousel reference layout must not drift.
                self.assertTrue(all(q["footer_metrics"]["layout"] == "LEGACY_SINGLE_ROW_CAROUSEL"
                                    and q["footer_metrics"]["font_px"] == 58
                                    and q["footer_metrics"]["note_font_px"] == 52
                                    and q["footer_metrics"]["contrast_stroke_px"] == 3
                                    and q["footer_metrics"]["official_avatar_icon_px"] == 76
                                    for q in checks))
                self.assertEqual(len({x["git_blob_sha"] for x in frames}),6)
            with self.assertRaisesRegex(StyleLockError,"distinct"):
                render_style_locked_preview(sample_brief(typ="CAROUSEL"),pics[:3],Path(temp),lock=lock)
        finally:
            for im in pics: im.close()


if __name__=="__main__":
    unittest.main()
