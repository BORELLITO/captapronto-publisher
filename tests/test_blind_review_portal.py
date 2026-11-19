"""Offline mobile reviewer portal regressions: exact SHA-bound imagery and no release."""
from __future__ import annotations

import base64
import copy
import hashlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from scripts.blind_visual_review import ROOT, build_packet
from scripts.blind_review_intake import build_unsigned_template
from scripts.blind_review_portal import build_portal, PortalError


class OfflinePortalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / "reports").mkdir(exist_ok=True)

    def make_partial(self, tmp: Path):
        p = tmp / "packet"
        pack = build_packet(ROOT, output=p)
        return p, pack

    def test_private_portal_only_uses_verified_existing_jpeg_previews(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "reports", prefix="cp-portal-") as tmp:
            parent = Path(tmp)
            directory, _ = self.make_partial(parent)
            result = build_portal(directory / "blind_review_packet.json",
                                  directory / "unsigned_review_template.json",
                                  directory / "reviewer_offline.html")
            self.assertFalse(result["ready_for_diagnostic_entry"])
            self.assertEqual(result["mobile_previews_verified_on_disk"], 6)
            html = (directory / "reviewer_offline.html").read_text(encoding="utf-8")
            self.assertIn("Exportar parecer JSON", html)
            self.assertIn("Não tenho elementos para avaliar", html)
            self.assertIn("document.getElementById('export').disabled=!ready", html)
            self.assertNotIn("HUMAN_APPROVED_HISTORICAL", html)
            self.assertNotIn("INTERNAL_SMOKE_POST_REJECTED_NOT_USER_APPROVAL", html)
            self.assertNotIn("https://api.", html)
            self.assertNotIn("fetch(", html)
            self.assertNotIn("META_ACCESS_TOKEN", html)
            self.assertNotIn("CAPTAPRONTO_VISUAL_RELEASE_HMAC_KEY", html)
            # Regression for browser JS data contract: embedding a full
            # blind_review_packet.json instead of this reduced payload broke
            # render (.forEach on undefined), despite all Python unit tests.
            encoded = re.search(
                r'<script type="application/json" id="source">([^<]+)</script>', html
            ).group(1)
            data = json.loads(base64.b64decode(encoded))
            self.assertEqual(len(data["cases"]), 5)
            self.assertEqual(data["previews"], 6)
            self.assertEqual(len(data["checks"]), 8)
            self.assertNotIn("review_checks", data)
            blank64 = re.search(
                r'<script type="application/json" id="blank">([^<]+)</script>', html
            ).group(1)
            form = json.loads(base64.b64decode(blank64))
            self.assertEqual(len(form["packet_fingerprint_sha256"]), 64)
            self.assertTrue(form["review_input_is_not_a_release"])
            self.assertIsNone(form["release_signature_sha256"])

    def test_replaced_preview_jpeg_is_blocked_even_if_name_is_unchanged(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "reports", prefix="cp-portal-") as tmp:
            directory, pack = self.make_partial(Path(tmp))
            row = next(m for c in pack["cases"] for m in c["media"]
                       if m["mobile_preview"] is not None)
            img = directory / row["mobile_preview"]
            img.write_bytes(b"changed image bytes")
            with self.assertRaisesRegex(PortalError, "hash"):
                build_portal(directory / "blind_review_packet.json",
                             directory / "unsigned_review_template.json",
                             directory / "reviewer_offline.html")
            self.assertFalse((directory / "reviewer_offline.html").exists())

    def test_all_twenty_previews_can_create_ready_mobile_form_without_release(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "reports", prefix="cp-portal-") as tmp:
            directory, packet = self.make_partial(Path(tmp))
            # Only synthetic derived 360px previews in this fixture; does NOT
            # represent a new human review or the external real 14 JPEGs.
            count = 0
            for case in packet["cases"]:
                for item in case["media"]:
                    if item["mobile_preview"]:
                        continue
                    count += 1
                    name = f'{case["case_id"]}/slide_{item["index"]:02d}_360.jpg'
                    path = directory / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    color = (count * 17 % 255, count * 29 % 255, count * 37 % 255)
                    Image.new("RGB", (360, 450), color).save(path, format="JPEG")
                    item["mobile_preview"] = name
                    item["mobile_preview_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(count, 14)
            packet["mobile_previews_verified"] = 20
            packet["status"] = "READY_FOR_INDEPENDENT_DIAGNOSTIC_REVIEW"
            (directory / "blind_review_packet.json").write_text(json.dumps(packet))
            (directory / "unsigned_review_template.json").write_text(
                json.dumps(build_unsigned_template(packet))
            )
            result = build_portal(directory / "blind_review_packet.json",
                                  directory / "unsigned_review_template.json",
                                  directory / "reviewer_offline.html")
            self.assertTrue(result["ready_for_diagnostic_entry"])
            self.assertEqual(result["mobile_previews_verified_on_disk"], 20)
            self.assertFalse(result["can_publish"])

    def test_invalid_template_and_escape_paths_never_create_output(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "reports", prefix="cp-portal-") as tmp:
            directory, _ = self.make_partial(Path(tmp))
            request_file = directory / "unsigned_review_template.json"
            req = json.loads(request_file.read_text())
            req["account"] = "@victorborelli.imoveis"
            request_file.write_text(json.dumps(req))
            with self.assertRaises(ValueError):
                build_portal(directory / "blind_review_packet.json", request_file,
                             directory / "reviewer_offline.html")
            outside = Path(tmp).parent.parent / "not_allowed.html"
            with self.assertRaisesRegex(PortalError, "under reports"):
                build_portal(directory / "blind_review_packet.json", request_file, outside)
            self.assertFalse(outside.exists())


if __name__ == "__main__":
    unittest.main()
