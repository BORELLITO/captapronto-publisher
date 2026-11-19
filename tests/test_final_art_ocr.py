"""Offline regression tests: actual final slide JPEG -> mobile OCR diagnostics."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from scripts.auto_premium_design import _logo, _font, MAX_RIGHT, W, H, WHITE, PETROL

from scripts.final_art_ocr import (
    ENGINE, EXPECTED_SIZE, FinalArtInspectionError, checked_slide_path,
    inspect_smoke, normalize_words, word_recall,
)


class FinalArtOCRTests(unittest.TestCase):
    def fixture(self, root: Path) -> tuple[list[dict], Path]:
        base = root / "reports" / "auto_live_smoke" / "image"
        base.mkdir(parents=True)
        jpg = base / "slide_01.jpg"
        Image.new("RGB", EXPECTED_SIZE, "#123B43").save(jpg, "JPEG")
        smoke = [{
            "status": "SMOKE_ONLY_NO_APPROVAL_NO_PUBLICATION",
            "format": "IMAGE",
            "post_id": "captapronto-2026-11-19-001",
            "preview_paths": [str(jpg.relative_to(root))],
            "expected_frames": [{
                "role": "single", "eyebrow": "UM OLHAR DE CAMPO",
                "headline": "CAPTAÇÃO EXIGE CRITÉRIO",
                "body": "Registre apenas informações verificadas sobre o imóvel.",
            }],
        }]
        return smoke, jpg

    def test_normalization_and_word_recall(self):
        self.assertIn("captacao", normalize_words("CAPTAÇÃO"))
        result = word_recall("CAPTAÇÃO É UM TRABALHO", "um trabalho DE captacao")
        self.assertAlmostEqual(result["recall"], 1.0)
        self.assertEqual(word_recall("VERIFIQUE OS DADOS", "VERIFIQUE")["recall"], 0.5)

    def test_transparent_brand_adapts_to_light_photo_or_dark_panel(self):
        width = round(ImageDraw.Draw(Image.new("RGB", (100, 100))).textlength(
            "CAPTAPRONTO", font=_font(57, True)
        ))
        start = MAX_RIGHT - width - 112 + 100
        for background, passed_fill, expected_light in (
            (WHITE, WHITE, False),
            (PETROL, PETROL, True),
        ):
            canvas = Image.new("RGB", (W, H), background)
            _logo(canvas, passed_fill)
            bbox = (start, 2510, MAX_RIGHT, 2590)
            minimum, maximum = canvas.crop(bbox).convert("L").getextrema()
            if expected_light:
                self.assertGreater(maximum, 200)
            else:
                self.assertLess(minimum, 90)
            canvas.close()

    def test_real_jpeg_and_mobile_are_hashed_and_never_approved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            smoke, jpg = self.fixture(root)
            def reader(_path: Path, *, mobile: bool) -> str:
                return "captação exige critério registre apenas informações verificadas sobre imóvel captapronto"
            report = inspect_smoke(smoke, root, ocr=reader)
            self.assertEqual(report["engine"], ENGINE)
            self.assertEqual(report["slides_inspected"], 1)
            self.assertEqual(report["ocr_flagged_slides"], 0)
            self.assertFalse(report["can_publish"])
            self.assertFalse(report["can_sign_visual_release"])
            self.assertEqual(report["full_rendered_art_review"], "DIAGNOSTIC_OCR_ONLY")
            self.assertEqual(report["findings"][0]["visual_art_approval"], "UNKNOWN_NOT_APPROVED")
            self.assertTrue((root / report["findings"][0]["mobile_preview"]).is_file())
            self.assertEqual(len(report["findings"][0]["sha256"]), 64)
            self.assertEqual(len(report["findings"][0]["mobile_preview_sha256"]), 64)
            self.assertNotIn("release_signature_sha256", json.dumps(report))

    def test_low_mobile_recall_flags_even_with_perfect_master(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            smoke, _ = self.fixture(root)
            def reader(_path, *, mobile):
                return ("captação" if mobile else
                        "captação exige critério registre apenas informações verificadas sobre imóvel")
            report = inspect_smoke(smoke, root, ocr=reader)
            self.assertEqual(report["ocr_flagged_slides"], 1)
            self.assertTrue(any("TEXT_OCR_REVIEW_REQUIRED" in issue
                                for issue in report["findings"][0]["findings"]))
            self.assertTrue(any("BRAND_WORDMARK_UNRECOGNIZED" in issue
                                for issue in report["findings"][0]["findings"]))
            self.assertFalse(report["can_publish"])

    def test_unauthorized_or_corrupted_or_repeat_frames_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            smoke, jpg = self.fixture(root)
            with self.assertRaises(FinalArtInspectionError):
                checked_slide_path(root, "../private.jpg")
            with self.assertRaises(FinalArtInspectionError):
                checked_slide_path(root, str(jpg.resolve()))
            smoke[0]["status"] = "HUMAN_APPROVED"
            with self.assertRaisesRegex(FinalArtInspectionError, "non-publishing"):
                inspect_smoke(smoke, root, ocr=lambda *_a, **_k: "anything")
            smoke[0]["status"] = "SMOKE_ONLY_NO_APPROVAL_NO_PUBLICATION"
            smoke[0]["expected_frames"] = []
            with self.assertRaisesRegex(FinalArtInspectionError, "count"):
                inspect_smoke(smoke, root, ocr=lambda *_a, **_k: "anything")
            smoke[0]["expected_frames"] = [{
                "role": "single", "eyebrow": "EYEBROW",
                "headline": "HEADLINE", "body": "BODY TEXT",
            }]
            Image.new("RGB", (320, 450), "#123B43").save(jpg, "JPEG")
            with self.assertRaisesRegex(FinalArtInspectionError, "dimensions"):
                inspect_smoke(smoke, root, ocr=lambda *_a, **_k: "anything")

    def test_six_slide_carousel_and_unique_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            smoke, original = self.fixture(root)
            smoke[0]["format"] = "CAROUSEL"
            slides, frames = [], []
            for i in range(6):
                p = original.parent / f"slide_{i+1:02d}.jpg"
                Image.new("RGB", EXPECTED_SIZE, (20 + i * 16, 40, 60)).save(p, "JPEG")
                slides.append(str(p.relative_to(root)))
                frames.append({
                    "role": ["cover", "context", "tension", "interpretation", "turn", "cta"][i],
                    "eyebrow": "UM OLHAR",
                    "headline": "MAIS CRITÉRIO",
                    "body": "Registre as informações verificadas.",
                })
            smoke[0]["preview_paths"] = slides
            smoke[0]["expected_frames"] = frames
            report = inspect_smoke(
                smoke, root, ocr=lambda *_a, **_k: "mais critério registre informações verificadas"
            )
            self.assertEqual(report["slides_inspected"], 6)
            self.assertEqual(len({x["sha256"] for x in report["findings"]}), 6)
            self.assertFalse(report["can_publish"])
            # Repeated JPEG = invalid, regardless of editorial's own "geometry_passed".
            (original.parent / "slide_02.jpg").write_bytes(
                (original.parent / "slide_01.jpg").read_bytes()
            )
            with self.assertRaisesRegex(FinalArtInspectionError, "Repeated render"):
                inspect_smoke(
                    smoke, root, ocr=lambda *_a, **_k: "mais critério registre informações verificadas"
                )


if __name__ == "__main__":
    unittest.main()
