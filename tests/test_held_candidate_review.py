"""No release from candidate ZIP, exact SHA, captions, rights and byte-drift."""
from __future__ import annotations
import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from PIL import Image
from scripts.held_candidate_review import build_packet, ReviewPacketError

def sha(b):
    return hashlib.sha256(b).hexdigest()

def image(size):
    b=io.BytesIO()
    Image.new("RGB",size,(18,47,51)).save(b,"JPEG")
    return b.getvalue()

class HeldCandidateReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.zip=self.root/"candidate.zip"
        self.day="2026-11-21"
        self.jpg=image((2160,2700))
        self.mobile=image((360,450))
        self.caption="Memória não é método. Registre com clareza."
        self.doc={
            "account":"@metodocaptapronto",
            "status":"REVIEW_PENDING_NOT_APPROVED",
            "post_id":f"captapronto-{self.day}-001",
            "format":"IMAGE","can_publish":False,"can_stage":False,
            "can_sign_visual_release":False,
            "caption_draft":self.caption,
            "media":[{"index":1,"original":"slide_01.jpg","mobile":"mobile_01.jpg",
                      "original_sha256":sha(self.jpg),"mobile_sha256":sha(self.mobile)}],
            "sources_unverified_for_release":[{
                "license_name":"CC0","provider":"WordPress Photo Directory",
                "artist":"Photographer","source_page":"https://wordpress.org/photos/photo/2664712340/"}],
            "review_requirements":{key:"PENDING" for key in (
                "independent_final_art_qa","mobile_and_canonical_logo",
                "source_scene_fit","rights_and_personality",
                "factual_claim_review","no_repetition")},
        }
        self.doc["review_requirements"]["caption_exact_sha256"]=sha(self.caption.encode())
    def write(self,media=None,caption=None,extra=None):
        with zipfile.ZipFile(self.zip,"w") as z:
            z.writestr(f"{self.day}/candidate.json",json.dumps(self.doc))
            z.writestr(f"{self.day}/slide_01.jpg",self.jpg if media is None else media)
            z.writestr(f"{self.day}/mobile_01.jpg",self.mobile)
            if extra:
                z.writestr(extra,"bad")
    def test_unapproved_packet_is_self_contained_and_readonly(self):
        self.write()
        original=self.zip.read_bytes()
        output=self.root/"review"
        result=build_packet(self.zip,output)
        self.assertEqual(result["status"],"PENDING_INDEPENDENT_REVIEW")
        request=json.loads((output/"review_request_unsigned.json").read_text())
        self.assertTrue(all(x is None for x in request["checks"].values()))
        self.assertFalse(request["can_publish"])
        self.assertFalse(request["can_stage"])
        self.assertFalse(request["can_sign_visual_release"])
        self.assertTrue(request["not_approval"])
        self.assertEqual((output/"original_2160x2700.jpg").read_bytes(),self.jpg)
        self.assertEqual((output/"mobile_360x450.jpg").read_bytes(),self.mobile)
        self.assertIn("data:image/jpeg;base64,",(output/"review_offline.html").read_text())
        self.assertEqual(self.zip.read_bytes(),original)
    def test_tampered_images_fail_before_creating_packet(self):
        self.write(media=image((2160,2700))+b"changed")
        with self.assertRaisesRegex(ReviewPacketError,"DIGEST_MISMATCH"):
            build_packet(self.zip,self.root/"review")
        self.assertFalse((self.root/"review").exists())
    def test_machine_qa_cannot_promote_art(self):
        for field,value in (("status","AUTO_QA_APPROVED"),
                            ("can_publish",True),("can_stage",True),
                            ("can_sign_visual_release",True),
                            ("account","@otheraccount")):
            with self.subTest(field=field):
                before=self.doc[field]
                self.doc[field]=value
                self.write()
                with self.assertRaisesRegex(ReviewPacketError,"RELEASE_OR_IDENTITY"):
                    build_packet(self.zip,self.root/"review")
                self.doc[field]=before
    def test_source_rights_and_caption_must_be_pending(self):
        edits=[
            lambda: self.doc["sources_unverified_for_release"][0].update(license_name="CC BY"),
            lambda: self.doc["review_requirements"].update(rights_and_personality="APPROVED"),
            lambda: self.doc.update(caption_draft="Forged copy"),
        ]
        for f in edits:
            with self.subTest(f=f):
                original=json.loads(json.dumps(self.doc))
                f();self.write()
                with self.assertRaises(ReviewPacketError):
                    build_packet(self.zip,self.root/"review")
                self.doc=original
    def test_reject_zip_path_traversal(self):
        self.write(extra="../bad.jpg")
        with self.assertRaisesRegex(ReviewPacketError,"UNSAFE_ZIP_PATH"):
            build_packet(self.zip,self.root/"review")
        self.assertFalse((self.root/"review").exists())

if __name__=="__main__":
    unittest.main()
