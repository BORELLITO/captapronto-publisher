"""Tests for final photo-region semantic review without remote inference or Meta writes."""
from __future__ import annotations

import hashlib
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from PIL import Image, ImageDraw

from scripts.final_render_semantics import (
    SemanticProbeError, audit_final_semantics, photo_bounds, verify_report,
)
from scripts.visual_pixel_probe import POSITIVE_SCENES, RISK_SCENES


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def mock_clip(paths: list[Path], *, model_cache: Path):
    texts = {
        phrase: [1.0, 0.0]
        for group in POSITIVE_SCENES.values() for phrase in group
    }
    texts.update({
        phrase: [0.0, 1.0]
        for group in RISK_SCENES.values() for phrase in group
    })
    return [[1.0, 0.0] for _ in paths], texts


def mock_clip_with_risk(paths: list[Path], *, model_cache: Path):
    vectors, labels = mock_clip(paths, model_cache=model_cache)
    # one of four actual final crops is semantically dangerous
    vectors[5] = [0.0, 1.0]
    return vectors, labels


class FinalRenderedSemanticTests(unittest.TestCase):
    def test_exhaustive_photo_role_bounds(self):
        self.assertEqual(photo_bounds("context", "a", "b"), (1150, 290, 2010, 1480))
        self.assertEqual(photo_bounds("tension", "a", "b"), (0, 0, 2160, 1390))
        self.assertIsNone(photo_bounds("cta", "a", "b"))
        self.assertEqual(
            photo_bounds("single", "captapronto-1", "layout-1"),
            photo_bounds("single", "captapronto-1", "layout-1"),
        )
        with self.assertRaises(SemanticProbeError):
            photo_bounds("invalid-slide", "a", "b")
        with self.assertRaises(SemanticProbeError):
            photo_bounds("cover", "", "layout")

    def fake_smoke(self, root: Path) -> list[dict]:
        results = []
        for media_type, count, families in (
            ("IMAGE", 1, ["office desk"]),
            ("CAROUSEL", 6, ["door", "house", "street"]),
        ):
            work = root / "reports" / "auto_live_smoke" / media_type.lower()
            work.mkdir(parents=True, exist_ok=True)
            sources = []
            for i, family in enumerate(families):
                p = work / f"source_photo_{i+1:02d}.jpg"
                image = Image.new("RGB", (950, 1100), (
                    30 + i*40 + (17 if media_type == "CAROUSEL" else 0),
                    90 + i*20, 150
                ))
                ImageDraw.Draw(image).rectangle((10, 50, 900, 900), fill=(100, 130, 80 + i*10))
                image.save(p, "JPEG")
                image.close()
                sources.append(p)
            slides, frames, checks = [], [], []
            roles = ["single"] if media_type == "IMAGE" else [
                "cover", "context", "tension", "interpretation", "turn", "cta",
            ]
            post_id = f"captapronto-{media_type.lower()}-001"
            layout_id = f"layout-{media_type.lower()}"
            for number, role in enumerate(roles, 1):
                p = work / f"slide_{number:02d}.jpg"
                image = Image.new("RGB", (2160, 2700), (12 + number*7, 36, 46))
                box = photo_bounds(role, post_id, layout_id)
                if box is not None:
                    draw = ImageDraw.Draw(image)
                    draw.rectangle(box, fill=(45 + number*15, 105, 152))
                    draw.rectangle((
                        box[0]+25, box[1]+50, box[2]-25, box[3]-80
                    ), fill=(190, 95+number*8, 50))
                image.save(p, "JPEG", quality=90)
                image.close()
                slides.append(p)
                frames.append({"role": role, "headline": "TEXTO ORIGINAL",
                               "body": "DADOS VERIFICADOS", "eyebrow": "CAPTAPRONTO"})
                checks.append({
                    "role": role,
                    "source_photo_index": {
                        "single": 0, "cover": 0, "context": 1, "tension": 2,
                    }.get(role),
                    "geometry_passed": True,
                })
            results.append({
                "status": "SMOKE_ONLY_NO_APPROVAL_NO_PUBLICATION",
                "post_id": post_id,
                "format": media_type,
                "layout_id": layout_id,
                "preview_paths": [str(p.relative_to(root)) for p in slides],
                "preview_sha256": [sha(p) for p in slides],
                "expected_frames": frames,
                "checks": checks,
                "source_local_paths": [str(p.relative_to(root)) for p in sources],
                "source_sha256": [sha(p) for p in sources],
                "scene_families": families,
            })
        return results

    def test_full_real_rendered_pixels_sha_mobile_and_no_release(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            reports = self.fake_smoke(root)
            evidence = verify_report(reports, root)
            self.assertEqual(len(evidence), 4)
            result = audit_final_semantics(
                reports, root, infer=mock_clip, cache=root / "cache"
            )
            self.assertEqual(result["rendered_slides"], 7)
            self.assertEqual(result["photographs_tested"], 4)
            self.assertEqual(result["flagged_count"], 0)
            self.assertFalse(result["can_publish"])
            self.assertFalse(result["can_sign_visual_release"])
            self.assertEqual(result["rights_and_personality_review"], "UNKNOWN_NOT_REVIEWED")
            self.assertEqual(len(result["findings"]), 4)
            self.assertTrue(all(len(row["rendered_crop_sha256"]) == 64 for row in result["findings"]))
            self.assertTrue(all(len(row["mobile_crop_sha256"]) == 64 for row in result["findings"]))
            self.assertTrue(all(row["verdict"] == "REVIEW_REQUIRED" for row in result["findings"]))
            self.assertEqual(len({row["source_sha256"] for row in result["findings"]}), 4)
            self.assertTrue(all((root / row["mobile_crop"]).is_file() for row in result["findings"]))

    def test_visual_risk_flag_and_flat_render_region_are_not_approval(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            reports = self.fake_smoke(root)
            result = audit_final_semantics(
                reports, root, infer=mock_clip_with_risk, cache=root
            )
            self.assertEqual(result["flagged_count"], 1)
            self.assertEqual(result["findings"][1]["verdict"], "FLAGGED_FOR_REVIEW")
            self.assertIn("POTENTIAL_SCENE_RISK", result["findings"][1]["flags"])
            self.assertFalse(result["can_publish"])
            # Recreate one master as a flat field of color and rebind the
            # diagnostic manifest to its actual bytes, as a new render.
            first = root / reports[0]["preview_paths"][0]
            Image.new("RGB", (2160, 2700), (20, 30, 40)).save(first, "JPEG")
            reports[0]["preview_sha256"][0] = sha(first)
            result = audit_final_semantics(
                reports, root, infer=mock_clip, cache=root
            )
            self.assertIn("LOW_DETAIL_RENDERED_PHOTO_REGION", result["findings"][0]["flags"])

    def test_tampered_media_duplicate_and_association_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            original = self.fake_smoke(root)
            tamper = deepcopy(original)
            tamper[0]["preview_sha256"][0] = "f"*64
            with self.assertRaisesRegex(SemanticProbeError, "altered"):
                verify_report(tamper, root)
            tamper = deepcopy(original)
            tamper[1]["checks"][1]["source_photo_index"] = 0
            with self.assertRaisesRegex(SemanticProbeError, "association"):
                verify_report(tamper, root)
            tamper = deepcopy(original)
            tamper[1]["source_sha256"][1] = "f"*64
            with self.assertRaisesRegex(SemanticProbeError, "Source JPEG altered"):
                verify_report(tamper, root)
            tamper = deepcopy(original)
            tamper[0]["preview_paths"][0] = "../../outside.jpg"
            with self.assertRaises(ValueError):
                verify_report(tamper, root)
            tamper = deepcopy(original)
            tamper[0]["status"] = "AUTO_QA_APPROVED"
            with self.assertRaisesRegex(SemanticProbeError, "cannot ingest publishing"):
                verify_report(tamper, root)
            tamper = deepcopy(original)
            tamper[1]["layout_id"] = ""
            with self.assertRaisesRegex(SemanticProbeError, "layout seed"):
                verify_report(tamper, root)


if __name__ == "__main__":
    unittest.main()
