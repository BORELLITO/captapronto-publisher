"""Real-source provenance gates and offline byte-hash audit of photo shortlist."""
from __future__ import annotations

import copy
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from scripts.curated_photo_library import (
    PREVIEW_ONLY, CuratedPhotoError, PATH, audit_inventory,
    download_pinned, load_inventory, select_pinned, inventory_topic_coverage,
)
from scripts.creative_style_lock import load_style_lock


class Response:
    def __init__(self, payload: bytes, url: str):
        self.payload = payload
        self.url = url

    def geturl(self):
        return self.url

    def read(self, limit: int):
        return self.payload[:limit]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def photo_bytes(width: int = 1536, height: int = 2048) -> bytes:
    photo = Image.new("RGB", (width, height), "#8a9b93")
    draw = ImageDraw.Draw(photo)
    for i in range(20):
        x = (71*i*i+119*i) % (width-120)
        y = (171*i+43*i*i) % (height-240)
        draw.rectangle((x,y,x+115,y+225), fill=(
            (32+i*11)%255,(91+i*7)%255,(109+i*19)%255))
    output = io.BytesIO()
    photo.save(output, "JPEG", quality=85)
    photo.close()
    return output.getvalue()


class CuratedPhotoTests(unittest.TestCase):
    def setUp(self):
        self.data = load_inventory()
        self.tmp = tempfile.TemporaryDirectory(prefix="cp-curation-test-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.one = copy.deepcopy(next(e for e in self.data["entries"] if e["status"] == "SOURCE_SHORTLIST_NOT_APPROVED"))

    def persist(self, data):
        file = self.root/PATH
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(data), encoding="utf-8")
        return file

    def test_actions_direct_cli_check_works_outside_unittest_runner(self):
        project_root = Path(__file__).resolve().parents[1]
        proc = subprocess.run(
            [sys.executable, "scripts/curated_photo_library.py", "--check"],
            cwd=project_root, capture_output=True, text=True, timeout=30
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("CURATED_LIBRARY_CHECK:", proc.stdout)
        self.assertIn('"can_publish": false', proc.stdout)

    def test_six_official_source_pages_have_four_review_pins_only(self):
        self.assertEqual(len(self.data["entries"]), 6)
        self.assertEqual({e["provider"] for e in self.data["entries"]},
                         {"WordPress Photo Directory"})
        pinned=[e for e in self.data["entries"] if e["status"]==PREVIEW_ONLY]
        pending=[e for e in self.data["entries"] if e["status"]=="SOURCE_SHORTLIST_NOT_APPROVED"]
        self.assertEqual({e["id"] for e in pinned},
                         {"wp-2226a1fcdb","wp-54687c82e4","wp-75966e418e","wp-2664712340"})
        self.assertEqual(len(pending),2)
        self.assertTrue(all(e["expected_download_sha256"] is None
                            for e in pending))
        self.assertTrue(all(len(e["expected_download_sha256"]) == 64
                            for e in pinned))
        self.assertEqual(len({e["scene_variation"] for e in self.data["entries"]}),6)
        self.assertTrue(all(e["license_name"]=="CC0" for e in self.data["entries"]))
        self.assertFalse(self.data["policy"]["source_page_checked"] == "SIGNED_RIGHTS_GRANT")

    def test_notebook_source_real_sha_pin_remains_preview_only(self):
        source = next(e for e in self.data["entries"] if e["id"] == "wp-2664712340")
        self.assertEqual(source["dimension"], [2160, 2700])
        self.assertEqual(source["artist"], "soycelycruz")
        self.assertEqual(source["source_page"],
                         "https://wordpress.org/photos/photo/2664712340/")
        self.assertEqual(source["status"], PREVIEW_ONLY)
        self.assertEqual(source["expected_download_sha256"],
                         "a4be8281687aaac1b0e3d65d1ddb75e5875c43059cf1ac88121706bb80ed056a")
        self.assertEqual(source["byte_audit"]["run_id"], 44711707816)
        self.assertEqual(source["byte_audit"]["dhash64"], "b2b6d47c313f0707")
        self.assertFalse(source["byte_audit"]["independently_approved_visual"])
        self.assertFalse(source["byte_audit"]["independent_rights_clearance"])
        selected = select_pinned(
            self.data, {"account": "@metodocaptapronto", "topic_id": "processo-sem-notas"},
            {"history": []}, load_style_lock(), "2026-11-21",
        )
        self.assertEqual([e["curation_id"] for e in selected], ["wp-2664712340"])

    def test_real_byte_audit_provenance_for_third_photo(self):
        third = self.data["entries"][0]
        self.assertEqual(third["id"], "wp-2226a1fcdb")
        self.assertEqual(third["status"], PREVIEW_ONLY)
        self.assertEqual(third["expected_download_sha256"],
                         "add89b25ae47f56df16972d9483fbca6dd3a5c3805772a6fbab0ed97b96f0e5d")
        self.assertEqual(third["byte_audit"]["run_id"], 44613051753)
        self.assertEqual(third["byte_audit"]["artifact_id"], 14571564419)
        self.assertEqual(third["byte_audit"]["dhash64"], "1f8f8caec2d8feff")
        self.assertFalse(third["byte_audit"]["independently_approved_visual"])
        for row in self.data["entries"]:
            if row["id"] in ("wp-11168f480a", "wp-1986a8c7c3"):
                self.assertEqual(row["status"], "SOURCE_SHORTLIST_NOT_APPROVED")
                self.assertEqual(row["visual_assessment"]["status"],
                                 "ASSISTANT_DIAGNOSTIC_SHORTLIST_NOT_PINNED")
                self.assertIsNone(row["expected_download_sha256"])

    def test_scene_coverage_is_diagnostic_not_release(self):
        coverage = inventory_topic_coverage(self.data, load_style_lock())
        self.assertEqual(coverage["pinned_review_sources"], 4)
        self.assertEqual(coverage["editorial_topics"], 24)
        self.assertGreaterEqual(coverage["topics_with_at_least_one_preview_scene"], 2)
        self.assertEqual(coverage["topics_with_six_distinct_preview_scenes"], 0)
        self.assertEqual(coverage["publication_ready_topics"], 0)
        self.assertFalse(coverage["can_publish"])
        self.assertFalse(coverage["rights_independently_cleared"])
        self.assertIn("foto-sem-consentimento", coverage["topics_missing_scene"])

    def test_source_page_and_image_hosts_fail_closed(self):
        for update in (
            {"source_page":"https://evil.invalid/photo/2226a1fcdb/"},
            {"download_url":"https://evil.invalid/image.jpg"},
            {"download_url":"http://pd.w.org/malicious.jpg"},
            {"license_name":"CC BY 4.0"},
            {"provider":"untrusted"},
            {"account":"@victorborelli.imoveis"},
        ):
            with self.subTest(update=update):
                modified = copy.deepcopy(self.data)
                for k,v in update.items():
                    if k=="account":
                        modified["account"]=v
                    else:
                        modified["entries"][0][k]=v
                self.persist(modified)
                with self.assertRaises(CuratedPhotoError):
                    load_inventory(self.root)

    def test_unsigned_or_fake_pinned_source_never_becomes_approved(self):
        for status,pin,verification in (
            ("HUMAN_APPROVED",None,"BYTES_PENDING_ACTIONS_SCOUT"),
            (PREVIEW_ONLY,None,"BYTES_VERIFIED_AND_VISUALLY_SHORTLISTED"),
            (PREVIEW_ONLY,"a"*64,"BYTES_PENDING_ACTIONS_SCOUT"),
            ("SOURCE_SHORTLIST_NOT_APPROVED","a"*64,"BYTES_PENDING_ACTIONS_SCOUT"),
        ):
            with self.subTest(status=status,pin=pin,verification=verification):
                d=copy.deepcopy(self.data)
                d["entries"][0].update(
                    status=status,expected_download_sha256=pin,
                    verification=verification
                )
                self.persist(d)
                with self.assertRaises(CuratedPhotoError):
                    load_inventory(self.root)

    def test_catalog_cannot_inject_duplicate_scene_topic_or_brand(self):
        for mutation in ("duplicate","topic","scene"):
            with self.subTest(mutation=mutation):
                d=copy.deepcopy(self.data)
                if mutation=="duplicate":
                    d["entries"][1]["source_page"]=d["entries"][0]["source_page"]
                elif mutation=="topic":
                    d["entries"][1]["topics"]=["wrong-project"]
                else:
                    d["entries"][1]["scene_variation"]=d["entries"][0]["scene_variation"]
                self.persist(d)
                with self.assertRaises(CuratedPhotoError):
                    load_inventory(self.root)

    def test_photo_id_and_download_url_are_canonical_fail_closed(self):
        base = self.data["entries"][0]
        invalid = [
            {"source_id": "curated-wp-0000000000"},
            {"source_id": base["source_id"].replace("curated-", "")},
            {"download_url": base["download_url"] + "?download=original"},
            {"download_url": base["download_url"] + "#new-photo"},
            {"download_url": base["download_url"].replace(
                "https://pd.w.org/", "https://attacker@pd.w.org/")},
            {"download_url": base["download_url"].replace(
                "https://pd.w.org/", "https://pd.w.org:8443/")},
            {"download_url": base["download_url"].replace(
                "/2026/06/", "/2026/13/")},
            {"download_url": base["download_url"].replace(
                base["id"][3:], "aaaaaaaaaa")},
        ]
        for mutation in invalid:
            with self.subTest(mutation=mutation):
                doc = copy.deepcopy(self.data)
                doc["entries"][0].update(mutation)
                self.persist(doc)
                with self.assertRaises(CuratedPhotoError):
                    load_inventory(self.root)

    def test_duplicate_or_malformed_topic_never_enters_catalog(self):
        for bad_topics in (
            ["caderno-desorganizado", "caderno-desorganizado"],
            [["caderno-desorganizado"]],
            ["wrong-project"],
        ):
            with self.subTest(bad_topics=bad_topics):
                doc = copy.deepcopy(self.data)
                doc["entries"][0]["topics"] = bad_topics
                self.persist(doc)
                with self.assertRaises(CuratedPhotoError):
                    load_inventory(self.root)

    def test_shortlisted_unpinned_source_cannot_get_selected(self):
        lock=load_style_lock()
        returned=select_pinned(self.data, {
            "account":"@metodocaptapronto","topic_id":"caderno-desorganizado"
        },{"history":[]},lock,"2026-11-20")
        self.assertEqual(set(e["curation_id"] for e in returned),
                         {"wp-2664712340"})
        self.assertNotIn("wp-11168f480a",
                         [e["curation_id"] for e in returned])
        disabled=copy.deepcopy(self.data)
        for e in disabled["entries"]:
            e["status"]="SOURCE_SHORTLIST_NOT_APPROVED"
            e["verification"]="BYTES_PENDING_ACTIONS_SCOUT"
            e["expected_download_sha256"]=None
        self.assertEqual(select_pinned(disabled,{
            "account":"@metodocaptapronto","topic_id":"caderno-desorganizado"
        },{"history":[]},lock,"2026-11-20"),[])
        with self.assertRaises(CuratedPhotoError):
            select_pinned(self.data,{
                "account":"@victorborelli.imoveis","topic_id":"caderno-desorganizado"
            },{"history":[]},lock,"2026-11-20")

    def test_exact_jpeg_sha_is_required_and_mutation_denied(self):
        raw = photo_bytes()
        data=copy.deepcopy(self.data)
        for e in data["entries"]:
            e["status"]="SOURCE_SHORTLIST_NOT_APPROVED"
            e["verification"]="BYTES_PENDING_ACTIONS_SCOUT"
            e["expected_download_sha256"]=None
        data["entries"][0].update(
            status=PREVIEW_ONLY,
            title="Modern office interior with desk and documents",
            topics=["preparo-documental"],
            verification="BYTES_VERIFIED_AND_VISUALLY_SHORTLISTED",
            expected_download_sha256=hashlib.sha256(raw).hexdigest()
        )
        self.persist(data)
        d=load_inventory(self.root)
        lock=load_style_lock()
        sources=select_pinned(d,{"account":"@metodocaptapronto",
                                 "topic_id":"preparo-documental"},
                              {"history":[]},lock,"2026-11-20")
        self.assertEqual(len(sources),1)
        photo=download_pinned(sources[0],opener=lambda req,timeout:Response(
            raw,sources[0]["download_url"]))
        self.assertEqual(photo.size,(1536,2048))
        photo.close()
        altered=bytearray(raw)
        altered[-5] ^= 1
        with self.assertRaisesRegex(CuratedPhotoError,"SHA_CHANGED"):
            download_pinned(sources[0],opener=lambda req,timeout:Response(
                bytes(altered),sources[0]["download_url"]))

    def test_network_audit_checks_raw_jpeg_and_emits_only_review_files(self):
        raw=photo_bytes()
        data=copy.deepcopy(self.data)
        data["entries"]=[copy.deepcopy(self.one)]
        with tempfile.TemporaryDirectory(prefix="cp-scout-") as tmp:
            out=Path(tmp)/"preview"
            report=audit_inventory(data,out,opener=lambda req,timeout:Response(
                raw,self.one["download_url"]))
            self.assertEqual(report["source_count"],1)
            self.assertEqual(report["usable_count"],1)
            self.assertFalse(report["can_publish"])
            self.assertFalse(report["can_sign"])
            self.assertEqual(report["entries"][0]["sha256_download"],
                             hashlib.sha256(raw).hexdigest())
            self.assertTrue((out/"audit.json").is_file())
            self.assertTrue((out/"contact_sheet.jpg").is_file())
            self.assertTrue((out/(self.one["id"]+"_preview.jpg")).is_file())
            self.assertFalse((out/"approved_batch.json").exists())

    def test_redirect_to_external_host_blocks_before_image_read(self):
        raw=photo_bytes()
        d=copy.deepcopy(self.data)
        d["entries"]=[copy.deepcopy(self.one)]
        with tempfile.TemporaryDirectory(prefix="cp-bad-redirect-") as tmp:
            report=audit_inventory(d,Path(tmp),opener=lambda req,timeout:Response(
                raw,"https://bad.invalid/image.jpg"))
            self.assertEqual(report["usable_count"],0)
            self.assertEqual(report["entries"][0]["error"],
                             "CURATED_REDIRECT_NOT_ALLOWED")


if __name__=="__main__":
    unittest.main()
