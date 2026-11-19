"""No-release cross-day draft memory: real ZIP parser and synthetic duplicate cases."""
import io
import json
import tempfile
import unittest
import zipfile
from datetime import date, datetime
from pathlib import Path
from PIL import Image

from scripts.candidate_memory import (
    CandidateMemoryError, enrich_state, enforce_source_photo_reuse,
    is_eligible_artifact, parse_candidate_zip, repeat_findings, retrieve_history,
)
from scripts.creative_style_lock import _dhash

DATE = date(2026, 11, 20)


def fake_candidate():
    return {
        "account": "@metodocaptapronto",
        "status": "REVIEW_PENDING_NOT_APPROVED",
        "can_publish": False, "can_stage": False, "can_sign_visual_release": False,
        "post_id": "captapronto-2026-11-19-001", "date": "2026-11-19",
        "source_photo_ids": ["ov-unique-001"],
        "sources_unverified_for_release": [
            {"source_page": "https://wordpress.org/photos/photo/010101aaa/"}
        ],
        "source_photo_dhash64": ["000000000000000f"],
        "caption_draft": "Important caption. Verifiable.",
        "brief": {"hook_draft": "A diferença entre hipótese e preço"},
    }


def zipped(data):
    mem = io.BytesIO()
    with zipfile.ZipFile(mem, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("2026-11-19/candidate.json", json.dumps(data))
    return mem.getvalue()


def listing(key, day="2026-11-19T16:00:00Z"):
    return {"name": "captapronto-preview-privada-1001", "expired": False,
            "created_at": day,
            "archive_download_url": key}


class CandidateMemoryTests(unittest.TestCase):
    def test_parse_valid_candidate_and_do_not_promote(self):
        item = parse_candidate_zip(zipped(fake_candidate()))
        self.assertEqual(item["source_photo_ids"], ["ov-unique-001"])
        self.assertEqual(item["headline"], "A diferença entre hipótese e preço")
        self.assertEqual(item["photo_dhash64"], ["000000000000000f"])

    def test_rejects_cross_account_and_fake_approval(self):
        for mutation in (
            {"account": "@victorborelli.imoveis"},
            {"status": "HUMAN_APPROVED"},
            {"can_publish": True},
            {"can_stage": True},
            {"can_sign_visual_release": True},
        ):
            with self.subTest(mutation=mutation):
                x = {**fake_candidate(), **mutation}
                with self.assertRaisesRegex(CandidateMemoryError, "INVALID_IDENTITY"):
                    parse_candidate_zip(zipped(x))

    def test_garbage_empty_and_abusive_archive(self):
        with self.assertRaises(CandidateMemoryError):
            parse_candidate_zip(b"not a zip")
        with self.assertRaises(CandidateMemoryError):
            parse_candidate_zip(b"")
        self.assertIsNone(parse_candidate_zip(self.empty_artifact()))
        with self.assertRaises(CandidateMemoryError):
            parse_candidate_zip(zipped({**fake_candidate(), "source_photo_ids": []}))

    @staticmethod
    def empty_artifact():
        mem = io.BytesIO()
        with zipfile.ZipFile(mem, "w") as z:
            z.writestr("latest_status.json", '{"status":"SOURCE_UNAVAILABLE_NO_PREVIEW"}')
        return mem.getvalue()

    def test_history_readonly_from_api_and_out_of_scope_error(self):
        repo = "BORELLITO/captapronto-publisher"
        base = f"https://api.github.com/repos/{repo}/actions"
        zipurl = base + "/artifacts/123/zip"
        requested = []
        def requester(uri, token):
            requested.append(uri)
            self.assertEqual(token, "fake-token")
            if uri.endswith("page=1"):
                return json.dumps({"artifacts":[listing(zipurl)]}).encode()
            self.assertEqual(uri, zipurl)
            return zipped(fake_candidate())
        result = retrieve_history(token="fake-token", repo=repo, now=DATE, requester=requester)
        self.assertEqual(len(result), 1)
        self.assertEqual(len(requested), 2)
        self.assertIn("page=1", requested[0])
        with self.assertRaises(CandidateMemoryError):
            retrieve_history(token="", repo=repo, now=DATE, requester=requester)
        with self.assertRaises(CandidateMemoryError):
            retrieve_history(token="fake-token", repo="other/repo", now=DATE,
                             requester=requester)

    def test_duplicate_headline_and_same_source_history(self):
        earlier = parse_candidate_zip(zipped(fake_candidate()))
        self.assertEqual(
            repeat_findings({"hook_draft": "A diferença entre hipótese e preço"}, [earlier]),
            ["REPEATED_HEADLINE:captapronto-2026-11-19-001"]
        )
        original = {"sequence": 48, "history": [{"id": "published"}]}
        merged = enrich_state(original, [earlier])
        self.assertEqual(len(original["history"]), 1)
        self.assertEqual(merged["history"][-1]["source_photo_ids"], ["ov-unique-001"])
        self.assertEqual(merged["history"][-1]["source_pages"],
                         ["https://wordpress.org/photos/photo/010101aaa/"])
        self.assertEqual(repeat_findings({"hook_draft": "Outro tema"}, [earlier]), [])

    def test_perceptual_photo_hash_rejects_near_duplicate(self):
        img = Image.new("RGB", (90, 80), "#445566")
        p_hash = f"{_dhash(img):016x}"
        record = [{**fake_candidate(), "photo_dhash64": [p_hash]}]
        with self.assertRaisesRegex(CandidateMemoryError, "NEAR_DUPLICATE"):
            enforce_source_photo_reuse([img], record, _dhash)
        with self.assertRaisesRegex(CandidateMemoryError, "INVALID_PAST_PHOTO_HASH"):
            enforce_source_photo_reuse([img], [{**fake_candidate(), "photo_dhash64": ["invalid"]}], _dhash)
        img.close()

    def test_http_failure_reports_safe_endpoint_and_code(self):
        from unittest.mock import patch
        from urllib.error import HTTPError, URLError
        from scripts.candidate_memory import _request
        for path, prefix in (
            ("/repos/BORELLITO/captapronto-publisher/actions/artifacts?per_page=100", "INDEX"),
            ("/repos/BORELLITO/captapronto-publisher/actions/artifacts/123/zip", "ZIP"),
        ):
            with self.subTest(path=path):
                with patch("scripts.candidate_memory.build_opener") as build:
                    build.return_value.open.side_effect = HTTPError(
                        "https://api.github.com"+path,403,"forbidden",{},None
                    )
                    with self.assertRaisesRegex(CandidateMemoryError, f"GITHUB_MEMORY_{prefix}_HTTP_403"):
                        _request("https://api.github.com"+path, "testtoken")
                with patch("scripts.candidate_memory.build_opener") as build:
                    build.return_value.open.side_effect = URLError("network")
                    with self.assertRaisesRegex(CandidateMemoryError, f"GITHUB_MEMORY_{prefix}_TRANSPORT_URLError"):
                        _request("https://api.github.com"+path,"testtoken")

    def test_signed_blob_redirect_strips_git_auth_and_forbids_other_domains(self):
        from urllib.request import Request
        from scripts.candidate_memory import _SignedArtifactRedirect
        handler=_SignedArtifactRedirect()
        initial=Request(
            "https://api.github.com/repos/BORELLITO/captapronto-publisher/actions/artifacts/1/zip",
            headers={"Authorization":"Bearer test-github-token",
                     "X-GitHub-Api-Version":"2022-11-28",
                     "User-Agent":"test"},
        )
        remote="https://productionresultssa0.blob.core.windows.net/actions-results/mock.zip?sv=dummy"
        redirected=handler.redirect_request(initial,None,302,"Found",{},remote)
        self.assertEqual(redirected.full_url,remote)
        self.assertFalse(any(k.lower()=="authorization" for k in redirected.headers))
        self.assertFalse(any(k.lower()=="x-github-api-version" for k in redirected.headers))
        self.assertTrue(any(k.lower()=="user-agent" for k in redirected.headers))
        with self.assertRaisesRegex(CandidateMemoryError, "NOT_TRUSTED"):
            handler.redirect_request(initial,None,302,"Found",{},
                                     "https://attacker.example/memory.zip?token=never")
        with self.assertRaisesRegex(CandidateMemoryError, "NOT_TRUSTED"):
            handler.redirect_request(initial,None,302,"Found",{},
                                     "http://productionresultssa0.blob.core.windows.net/unsecured")

    def test_candidate_artifact_date_window_and_name(self):
        self.assertTrue(is_eligible_artifact(listing("https://api.github.com/"),
                                             DATE))
        self.assertFalse(is_eligible_artifact(
            {**listing("x"), "expired": True}, DATE))
        self.assertFalse(is_eligible_artifact(
            {**listing("x"), "name": "captapronto-pr-design-review"}, DATE))
        self.assertFalse(is_eligible_artifact(
            listing("x", "2026-08-19T10:00:00Z"), DATE))


if __name__ == "__main__":
    unittest.main()
