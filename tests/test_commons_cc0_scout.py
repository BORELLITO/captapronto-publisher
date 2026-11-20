"""Offline compliance tests for Wikimedia Commons CC0-only shadow research."""
from __future__ import annotations

import hashlib
import io
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from scripts.commons_cc0_scout import (
    ACCOUNT, CommonsScoutError, canonical_commons_candidate,
    download_evidence, scout_commons,
)
from scripts.creative_style_lock import load_style_lock
from scripts.curated_photo_library import ROOT, PATH


def page(license_short="CC0", title="Modern office meeting table papers notebook"):
    t = "File:" + title + ".jpg"
    return {"title": t, "imageinfo": [{
        "width": 2200, "height": 1700, "mime": "image/jpeg",
        "sha1": "a"*40,
        "url": "https://upload.wikimedia.org/wikipedia/commons/a/aa/"
               + title.replace(" ", "_") + ".jpg",
        "extmetadata": {
            "LicenseShortName": {"value": license_short},
            "LicenseUrl": {"value": (
                "https://creativecommons.org/publicdomain/zero/1.0/"
                if license_short == "CC0" else "https://creativecommons.org/licenses/by/4.0/"
            )},
            "Artist": {"value": "Test photographer"},
            "Copyrighted": {"value": "false"},
        },
    }]}


def candidate():
    from scripts.auto_premium_sources import candidate_from_api
    return candidate_from_api(page(), set())


def jpeg_bytes():
    image = Image.new("RGB", (1200, 1600), "#345063")
    d = ImageDraw.Draw(image)
    for n in range(20):
        d.rectangle((n*59, n*59, n*59+105, n*59+121),
                    fill=((n*47)%255, (n*23)%255, (n*31)%255))
    buff = io.BytesIO()
    image.save(buff, "JPEG", quality=86)
    image.close()
    return buff.getvalue()


class FakeResponse:
    def __init__(self, data, url):
        self.data = data
        self.url = url

    def geturl(self):
        return self.url

    def read(self, limit):
        return self.data[:limit]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class CommonsScoutTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cp-commons-scout-")
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / "out"
        self.fake_inventory = {"account": ACCOUNT, "entries": []}
        self.empty_memory = {"blocked_pages": set()}
        self.style = load_style_lock()

    def test_canonical_cc0_only_and_closed_url_allowlist(self):
        c = candidate()
        self.assertEqual(canonical_commons_candidate(c), "commons-" + "a"*40)
        edits = (
            {"id": "invalid"},
            {"license_name": "CC BY 4.0"},
            {"license_url": "https://creativecommons.org/licenses/by/4.0/"},
            {"provider": "fake"},
            {"source_page": "https://commons.wikimedia.org.evil.test/wiki/File:Modern_office_meeting_table_papers_notebook.jpg"},
            {"source_page": c["source_page"] + "?download=1"},
            {"download_url": "https://upload.wikimedia.org.evil.test/wikipedia/commons/a/aa/file.jpg"},
            {"download_url": c["download_url"] + "#edited"},
            {"download_url": c["download_url"].replace("https://upload", "https://user@upload")},
        )
        for update in edits:
            with self.subTest(update=update), self.assertRaises(CommonsScoutError):
                canonical_commons_candidate({**c, **update})

    def test_exact_raw_jpeg_evidence_and_redirect_fail_closed(self):
        c = candidate()
        raw = jpeg_bytes()
        b, photo = download_evidence(c, opener=lambda req, timeout:
                                     FakeResponse(raw, c["download_url"]))
        self.assertEqual(b, raw)
        self.assertEqual(photo.size, (1200, 1600))
        photo.close()
        with self.assertRaisesRegex(CommonsScoutError, "REDIRECT"):
            download_evidence(c, opener=lambda req, timeout:
                              FakeResponse(raw, "https://upload.wikimedia.org/wikipedia/commons/other.jpg"))
        with self.assertRaisesRegex(CommonsScoutError, "NON_JPEG"):
            download_evidence(c, opener=lambda req, timeout:
                              FakeResponse(b"not a jpeg", c["download_url"]))

    def test_realistic_offline_source_creates_unapproved_thumbnail_not_catalog_entry(self):
        catalog_bytes = (ROOT / PATH).read_bytes()
        calls = []
        def fetcher(endpoint, params):
            calls.append((endpoint, params))
            return {"query": {"pages": [page()]}}
        def downloader(c):
            raw = jpeg_bytes()
            with Image.open(io.BytesIO(raw)) as im:
                return raw, im.convert("RGB")
        result = scout_commons(
            self.out, topics=("dados-sem-verificar",),
            fetcher=fetcher, downloader=downloader,
            inventory=self.fake_inventory, lock=self.style, memory=self.empty_memory,
        )
        self.assertEqual(result["new_source_count"], 1)
        self.assertEqual(result["promoted_to_catalog"], 0)
        self.assertFalse(result["can_publish"])
        self.assertFalse(result["rights_independently_cleared"])
        self.assertFalse(result["can_sign_visual_release"])
        source = result["accepted_prospects"][0]
        self.assertEqual(source["canonical_id"], "commons-" + "a"*40)
        self.assertEqual(source["sha256_of_downloaded_jpeg"],
                         hashlib.sha256(jpeg_bytes()).hexdigest())
        self.assertEqual(source["license_claim"], "CC0")
        self.assertFalse(source["human_visual_approved"])
        self.assertTrue((self.out / "contact_sheet.jpg").is_file())
        self.assertTrue((self.out / "report.json").is_file())
        self.assertEqual((ROOT / PATH).read_bytes(), catalog_bytes)
        self.assertGreaterEqual(len(calls), 1)
        self.assertLessEqual(len(calls), 2)
        self.assertTrue(all(call[1]["gsrnamespace"] == 6 for call in calls))

    def test_cc_by_metadata_is_never_accepted_by_cc0_shadow_scout(self):
        def fetcher(_endpoint, _params):
            return {"query": {"pages": [page("CC BY 4.0")]}}
        result = scout_commons(self.out, topics=("dados-sem-verificar",),
                               fetcher=fetcher,
                               downloader=lambda _: self.fail("CC BY must not be downloaded"),
                               inventory=self.fake_inventory, lock=self.style,
                               memory=self.empty_memory)
        self.assertEqual(result["new_source_count"], 0)
        self.assertEqual(result["status"], "ZERO_PROSPECTS_FAIL_CLOSED")
        self.assertFalse(result["can_publish"])

    def test_topic_mismatch_is_rejected_before_download(self):
        result = scout_commons(
            self.out, topics=("rota-ineficiente",),
            fetcher=lambda *a: {"query": {"pages": [page()]}},
            downloader=lambda _: self.fail("Generic office cannot become a route photo"),
            inventory=self.fake_inventory, lock=self.style, memory=self.empty_memory,
        )
        self.assertEqual(result["new_source_count"], 0)
        self.assertTrue(any(x.get("veto") == "COMMONS_TOPIC_SCENE_VETO"
                            for x in result["topics"][0]["results"]))

    def test_old_quarantine_and_repeated_source_are_blocked(self):
        c = candidate()
        fake_mem = {"blocked_pages": {c["source_page"]}}
        result = scout_commons(
            self.out, topics=("dados-sem-verificar",),
            fetcher=lambda *a: {"query": {"pages": [page()]}},
            downloader=lambda _: self.fail("Quarantine must stop download"),
            inventory=self.fake_inventory, lock=self.style, memory=fake_mem,
        )
        self.assertEqual(result["new_source_count"], 0)
        self.assertTrue(any(x.get("veto") == "COMMONS_USED_OR_QUARANTINED"
                            for x in result["topics"][0]["results"]))

    def test_bound_query_scope_and_invalid_topics(self):
        for topics in ((), ("foo",), ("dados-sem-verificar",)*2,
                       ("dados-sem-verificar", "retorno-sem-contexto",
                        "rota-ineficiente", "preparo-documental")):
            with self.subTest(topics=topics), self.assertRaises(CommonsScoutError):
                scout_commons(self.out, topics=topics, inventory=self.fake_inventory,
                              lock=self.style, memory=self.empty_memory,
                              fetcher=lambda *a: self.fail("No network on bad input"))
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
