"""Offline privacy, topic, source and byte-safety tests for CAPTAPRONTO scout."""
from __future__ import annotations

import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from scripts.photo_prospect_scout import (
    ProspectError, canonical_photo_id, download_jpeg_evidence, scout,
)


def source(slug="a1b2c3d4e5"):
    return {
        "id": "ov-12345678-abcd-9876-1234-1234567890ab",
        "title": "Modern residential street near house exterior",
        "source_page": f"https://wordpress.org/photos/photo/{slug}/",
        "download_url": f"https://pd.w.org/2026/10/{slug}abcd-1536x2048.jpeg",
        "provider": "WordPress Photo Directory",
        "license_name": "CC0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "artist": "Fixture author",
        "width": 1536, "height": 2048,
    }


def jpeg():
    image = Image.new("RGB", (1100, 1500), "#233c40")
    draw = ImageDraw.Draw(image)
    for i in range(18):
        draw.rectangle((100*i % 850, i*69, 100*i % 850 + 90, i*69 + 155),
                       fill=((31+i*11)%255, (80+i*13)%255, (121+i*7)%255))
    b = io.BytesIO()
    image.save(b, format="JPEG", quality=88)
    image.close()
    return b.getvalue()


class FakeResponse:
    def __init__(self, raw, url):
        self.raw = raw
        self.url = url

    def geturl(self):
        return self.url

    def read(self, count):
        return self.raw[:count]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class PrivateProspectTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="cp-scout-unit-")
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name) / "scout"

    def test_canonical_wp_source_binds_exact_image_slug_and_provider(self):
        self.assertEqual(canonical_photo_id(source()), "wp-a1b2c3d4e5")
        mutations = [
            {"source_page": "https://wordpress.org/photos/photo/a1b2c3d4e4/"},
            {"source_page": "https://evil.invalid/photos/photo/a1b2c3d4e5/"},
            {"download_url": source()["download_url"].replace("a1b2c3d4e5", "aaaaaaaaaa")},
            {"download_url": source()["download_url"] + "?tracking=1"},
            {"download_url": source()["download_url"] + "#raw"},
            {"download_url": source()["download_url"].replace(
                "https://pd.w.org/", "https://bad@pd.w.org/")},
            {"license_name": "CC BY-NC"},
            {"provider": "unverified"},
        ]
        for mutation in mutations:
            with self.subTest(mutation=mutation), self.assertRaises(ProspectError):
                canonical_photo_id({**source(), **mutation})

    def test_exact_jpeg_source_and_redirect_guard(self):
        raw = jpeg()
        src = source()
        returned, photo = download_jpeg_evidence(
            src, opener=lambda req, timeout: FakeResponse(raw, src["download_url"])
        )
        self.assertEqual(returned, raw)
        self.assertEqual(photo.size, (1100, 1500))
        photo.close()
        with self.assertRaisesRegex(ProspectError, "REDIRECT"):
            download_jpeg_evidence(
                src, opener=lambda req, timeout: FakeResponse(raw, "https://pd.w.org/other.jpg")
            )
        with self.assertRaisesRegex(ProspectError, "JPEG_BYTES_INVALID"):
            download_jpeg_evidence(
                src, opener=lambda req, timeout: FakeResponse(b"<script>bad</script>", src["download_url"])
            )

    def test_private_scout_outputs_evidence_without_approvals_or_catalog_writes(self):
        calls = []
        def discover(terms, blocked, needed, day):
            calls.append((terms, blocked, needed))
            return [source()]
        def download(candidate):
            raw = jpeg()
            with Image.open(io.BytesIO(raw)) as photo:
                return raw, photo.convert("RGB")
        from scripts.curated_photo_library import PATH, ROOT
        catalog = (ROOT / PATH).read_bytes()
        result = scout(
            self.out, topics=("primeira-observacao",),
            discover=discover, download=download,
        )
        self.assertEqual(len(calls), 1)
        self.assertLessEqual(len(calls[0][0]), 3)
        self.assertEqual(result["new_source_count"], 1)
        self.assertEqual(result["status"], "CANDIDATES_FOUND_NOT_APPROVED")
        self.assertFalse(result["can_publish"])
        self.assertFalse(result["can_sign"])
        self.assertFalse(result["coverage_guaranteed"])
        chosen = result["accepted_prospects"][0]
        self.assertEqual(chosen["source_id"], "wp-a1b2c3d4e5")
        self.assertEqual(chosen["raw_sha256"], hashlib.sha256(jpeg()).hexdigest())
        self.assertFalse(chosen["visual_approved"])
        self.assertFalse(chosen["rights_independently_cleared"])
        self.assertTrue((self.out / chosen["preview_file"]).is_file())
        self.assertTrue((self.out / "contact_sheet.jpg").is_file())
        self.assertTrue((self.out / "report.json").is_file())
        self.assertEqual((ROOT / PATH).read_bytes(), catalog)

    def test_metadata_mismatch_fails_before_image_download(self):
        def discover(*_):
            return [source() | {"title": "Ancient temple gate"}]
        def forbidden(_):
            self.fail("unrelated photo must not be downloaded")
        result = scout(self.out, topics=("portao-fechado",),
                       discover=discover, download=forbidden)
        self.assertEqual(result["new_source_count"], 0)
        self.assertEqual(result["topics"][0]["results"][0]["veto"], "SCENE_METADATA_VETO")
        self.assertFalse(result["can_publish"])

    def test_catalog_reuse_cannot_be_renamed_into_fresh_prospect(self):
        from scripts.curated_photo_library import load_inventory
        old = next(x for x in load_inventory()["entries"] if x["status"]
                   == "PINNED_SOURCE_FOR_REVIEW_ONLY")
        existing = {
            **source(), "source_page": old["source_page"],
            "download_url": old["download_url"],
            "title": old["title"],
        }
        result = scout(
            self.out, topics=("primeira-observacao",),
            discover=lambda *_: [existing],
            download=lambda _: self.fail("Existing catalog image cannot be downloaded twice"),
        )
        self.assertEqual(result["new_source_count"], 0)
        self.assertEqual(result["topics"][0]["results"][0]["veto"],
                         "SOURCE_ALREADY_IN_CATALOG_OR_SCOUT")

    def test_known_bad_sunrise_street_is_quarantined_before_byte_download(self):
        blocked = source("1466205ba9")
        blocked["title"] = "The sun rising at the bottom of a residential street"
        blocked["download_url"] = (
            "https://pd.w.org/2022/02/1466205ba95b9afd8.18708029-1536x2048.jpg"
        )
        result = scout(
            self.out, topics=("primeira-observacao",),
            discover=lambda *_: [blocked],
            download=lambda _: self.fail("Quarantined sunrise JPEG must never be downloaded"),
        )
        self.assertEqual(result["new_source_count"], 0)
        self.assertEqual(result["topics"][0]["results"][0]["veto"],
                         "SOURCE_DIAGNOSTIC_QUARANTINED")
        self.assertFalse(result["can_publish"])

    def test_reject_unbounded_topics_and_unknown_pillar(self):
        for topics in (
            (),
            ("primeira-observacao",) * 2,
            ("first-observation",),
            ("primeira-observacao", "portao-fechado", "rota-ineficiente",
             "parceria-corretor", "dados-sem-verificar"),
        ):
            with self.subTest(topics=topics), self.assertRaises(ProspectError):
                scout(self.out, topics=topics,
                      discover=lambda *_: self.fail("No network on invalid input"))
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
