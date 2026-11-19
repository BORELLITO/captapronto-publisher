"""Tests for CLIP scene diagnostics; synthetic vectors do NOT approve actual photos."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from scripts.visual_pixel_probe import (
    ENGINE, POSITIVE_SCENES, RISK_SCENES, all_prompts,
    audit_smoke_report, compare_embedding, cosine,
)


def fake_model_output(paths: list[Path], *, model_cache: Path):
    # This simulates embedding transport only; it is not a visual correctness test.
    texts = {}
    for family_prompts in POSITIVE_SCENES.values():
        for prompt in family_prompts:
            texts[prompt] = [1.0, 0.0]
    for family_prompts in RISK_SCENES.values():
        for prompt in family_prompts:
            texts[prompt] = [0.0, 1.0]
    return [[1.0, 0.0] for _ in paths], texts


class VisualPixelProbeTests(unittest.TestCase):
    def test_cosine_dimensions_finiteness_and_distances(self):
        self.assertAlmostEqual(cosine([3, 4], [3, 4]), 1.0)
        self.assertAlmostEqual(cosine([1, 0], [0, 1]), 0.0)
        with self.assertRaises(ValueError):
            cosine([1], [1, 2])
        with self.assertRaises(ValueError):
            cosine([0, 0], [1, 0])
        with self.assertRaises(ValueError):
            cosine([float("nan"), 1], [1, 1])

    def test_flagged_risky_pixels(self):
        prompts = dict(fake_model_output([], model_cache=Path("/tmp"))[1])
        decision = compare_embedding([0.0, 1.0], prompts, "house")
        self.assertEqual(decision["finding"], "FLAGGED_FOR_REVIEW")
        self.assertIn(decision["top_risk"], RISK_SCENES)
        self.assertGreater(decision["top_risk_similarity"], decision["preferred_similarity"])

    def test_positive_pixels_never_mean_visual_approval(self):
        prompts = fake_model_output([], model_cache=Path("/tmp"))[1]
        finding = compare_embedding([1.0, 0.0], prompts, "office desk")
        self.assertEqual(finding["finding"], "REVIEW_REQUIRED")
        self.assertEqual(finding["reason"], "PIXEL_SCORE_IS_NOT_APPROVAL")
        unknown = compare_embedding([1.0, 0.0], prompts, "unapproved")
        self.assertEqual(unknown["finding"], "REVIEW_REQUIRED")
        self.assertEqual(unknown["reason"], "UNRECOGNIZED_SCENE_FAMILY")

    def test_prompts_and_real_files_bound_by_sha_and_never_release(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            directory = root / "reports" / "auto_live_smoke" / "image"
            directory.mkdir(parents=True)
            picture = directory / "source_photo_01.jpg"
            Image.new("RGB", (800, 600), (70, 80, 90)).save(picture, format="JPEG")
            sample = [{
                "status": "SMOKE_ONLY_NO_APPROVAL_NO_PUBLICATION",
                "post_id": "captapronto-2026-11-19-001",
                "source_local_paths": [str(picture.relative_to(root))],
                "scene_families": ["house"],
                "source_pages": ["https://wordpress.org/photos/photo/test123/"],
            }]
            report = audit_smoke_report(
                sample, root, inference=fake_model_output, cache=root / "empty-cache"
            )
            self.assertEqual(report["engine"], ENGINE)
            self.assertFalse(report["can_publish"])
            self.assertFalse(report["can_sign_visual_release"])
            self.assertEqual(report["rights_and_personality_review"], "UNKNOWN_NOT_REVIEWED")
            self.assertEqual(report["review_required_count"], 1)
            self.assertEqual(len(report["findings"][0]["source_sha256"]), 64)
            self.assertEqual(report["findings"][0]["finding"], "REVIEW_REQUIRED")
            self.assertNotIn("release_signature_sha256", json.dumps(report))
            sample[0]["source_local_paths"] = ["../private.jpg"]
            with self.assertRaises(ValueError):
                audit_smoke_report(
                    sample, root, inference=fake_model_output, cache=root / "empty-cache"
                )
            sample[0]["source_local_paths"] = [str(picture.relative_to(root))]
            sample[0]["status"] = "HUMAN_APPROVED"
            with self.assertRaisesRegex(ValueError, "non-publishing smoke"):
                audit_smoke_report(
                    sample, root, inference=fake_model_output, cache=root / "empty-cache"
                )

    def test_known_real_metadata_mismatches_trigger_flag_even_if_clip_is_unconvinced(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            items = []
            for idx, title in enumerate((
                "Black and White Screen Door Welcome Sign",
                "Lisbon, Portugal Door",
                "Security Lock On An Old Wood Barn Door",
                "Mid-century modern elevator doors",
                "door, push, handle",
            ), 1):
                p = root / f"source_photo_{idx:02d}.jpg"
                Image.new("RGB", (800, 600), (100, 90, 80)).save(p, "JPEG")
                items.append((p, title))
            smoke = [{
                "status": "SMOKE_ONLY_NO_APPROVAL_NO_PUBLICATION",
                "post_id": "captapronto-2026-11-20-001",
                "source_local_paths": [p.name for p, _ in items],
                "scene_families": ["door"] * len(items),
                "source_pages": [
                    "https://wordpress.org/photos/photo/1234567890/"
                ] * len(items),
                "source_titles": [title for _, title in items],
            }]
            report = audit_smoke_report(
                smoke, root, inference=fake_model_output, cache=root / "cache"
            )
            self.assertEqual(report["flagged_count"], 5)
            self.assertTrue(all(row["reason"] == "METADATA_SCENE_CONFLICT"
                                for row in report["findings"]))
            self.assertFalse(report["can_publish"])

    def test_uses_real_pixel_vectors_not_filenames_or_self_attestation(self):
        self.assertGreater(len(all_prompts()), 20)
        self.assertEqual(len(all_prompts()), len(set(all_prompts())))
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            p = root / "source_photo_01.jpg"
            Image.new("RGB", (900, 900), (60, 50, 40)).save(p, format="JPEG")
            smoke = [{
                "status": "SMOKE_ONLY_NO_APPROVAL_NO_PUBLICATION",
                "post_id": "captapronto-2026-11-19-001",
                "source_local_paths": [p.name],
                "scene_families": ["house"],
                "source_pages": ["https://wordpress.org/photos/photo/1234567890/"],
            }]
            def risky_model(paths, *, model_cache):
                _, texts = fake_model_output(paths, model_cache=model_cache)
                return [[0.0, 1.0]], texts
            report = audit_smoke_report(smoke, root, inference=risky_model, cache=root)
            self.assertEqual(report["flagged_count"], 1)
            self.assertEqual(report["findings"][0]["finding"], "FLAGGED_FOR_REVIEW")


if __name__ == "__main__":
    unittest.main()
