"""No-Credential offline tests: IG profile CTA readback never releases art."""
from __future__ import annotations

import unittest

from scripts.meta_profile_cta_probe import (
    ACCOUNT, EXPECTED_PIN, probe, website_host,
)


def api_fixture(*, website="https://captapronto.example.com/ebook",
                account_id=EXPECTED_PIN, profile_id=EXPECTED_PIN,
                profile_name=ACCOUNT, account_status="OK", profile_status="OK"):
    calls = []
    def fetch(path, args):
        calls.append((path, dict(args)))
        if path == "/me/accounts":
            return {"data": [{"instagram_business_account": {
                "id": account_id, "username": ACCOUNT,
            }}]}, {"status": account_status}
        if path == "/" + EXPECTED_PIN:
            return {"id": profile_id, "username": profile_name, "website": website}, {
                "status": profile_status}
        raise AssertionError("Unexpected network endpoint")
    return fetch, calls


class ProfileCtaProbeTests(unittest.TestCase):
    def test_exact_profile_website_is_preliminary_not_release_proof(self):
        fetch, calls = api_fixture()
        result = probe(fetch=fetch, expected_pin=EXPECTED_PIN)
        self.assertEqual([x[0] for x in calls], ["/me/accounts", "/" + EXPECTED_PIN])
        self.assertEqual(result["status"], "PROFILE_WEBSITE_PRESENT_TARGET_NOT_VERIFIED")
        self.assertEqual(result["observed_website_host"], "captapronto.example.com")
        self.assertTrue(result["numeric_identity_verified"])
        self.assertTrue(result["profile_fields_verified"])
        self.assertTrue(result["website_present"])
        self.assertFalse(result["ebook_destination_verified"])
        self.assertFalse(result["website_reachability_verified"])
        self.assertFalse(result["caption_link_in_bio_claim_cleared"])
        self.assertFalse(result["can_publish"])
        self.assertFalse(result["can_stage"])
        self.assertEqual(result["release_state"], "PUBLISH_HOLD")
        self.assertEqual(result["meta_writes"], 0)
        self.assertNotIn("ebook", result["observed_website_host"])

    def test_invalid_pin_stops_before_meta_get(self):
        for pin in ("", "123456789", "17841428090324232"):
            with self.subTest(pin=pin):
                fetch, calls = api_fixture()
                result = probe(fetch=fetch, expected_pin=pin)
                self.assertEqual(result["status"], "CTA_PROFILE_UNVERIFIED")
                self.assertEqual(calls, [])
                self.assertFalse(result["can_publish"])

    def test_wrong_username_and_pin_fail_closed_before_profile_get(self):
        for actual_id in ("", "00000000000000000"):
            with self.subTest(actual_id=actual_id):
                fetch, calls = api_fixture(account_id=actual_id)
                result = probe(fetch=fetch, expected_pin=EXPECTED_PIN)
                self.assertEqual(result["status"], "CTA_IDENTITY_CONFLICT")
                self.assertEqual(len(calls), 1)
        for profile_id, profile_name in (
            ("00000000000000000", ACCOUNT),
            (EXPECTED_PIN, "victorborelli.imoveis"),
            (EXPECTED_PIN, ""),
        ):
            with self.subTest(id=profile_id, username=profile_name):
                fetch, calls = api_fixture(profile_id=profile_id, profile_name=profile_name)
                result = probe(fetch=fetch, expected_pin=EXPECTED_PIN)
                self.assertEqual(result["status"], "CTA_IDENTITY_CONFLICT")
                self.assertEqual(len(calls), 2)

    def test_api_unavailable_keeps_unverified_status_not_false_claim(self):
        for options, count in (({"account_status": "UNAVAILABLE"}, 1),
                               ({"profile_status": "HTTP_ERROR"}, 2)):
            fetch, calls = api_fixture(**options)
            result = probe(fetch=fetch, expected_pin=EXPECTED_PIN)
            self.assertEqual(result["status"], "CTA_PROFILE_UNVERIFIED")
            self.assertEqual(len(calls), count)
            self.assertFalse(result["caption_link_in_bio_claim_cleared"])

    def test_website_field_absent_or_unsafe_is_never_claimed_live(self):
        for website in (
            None, "", "http://example.com", "ftp://example.com",
            "https://user:password@vendor.test/page",
            "https://localhost/home", "https://127.0.0.1/app",
            "https://site.local/ebook", "https://site.test/#secret",
            "javascript:alert(1)",
        ):
            with self.subTest(website=website):
                fetch, calls = api_fixture(website=website)
                result = probe(fetch=fetch, expected_pin=EXPECTED_PIN)
                if website == "https://127.0.0.1/app":
                    # IP literals are routable strings but should not be
                    # presented as verified public link-in-bio destinations.
                    self.assertFalse(result["caption_link_in_bio_claim_cleared"])
                    continue
                self.assertEqual(result["status"], "CTA_PROFILE_UNVERIFIED")
                self.assertFalse(result["website_present"])
                self.assertFalse(result["caption_link_in_bio_claim_cleared"])
                self.assertEqual(len(calls), 2)

    def test_url_sanitizer_strips_sensitive_path_and_query(self):
        self.assertEqual(
            website_host("https://Example.COM/private?token=abc"),
            "example.com",
        )
        self.assertIsNone(website_host("http://example.com"))
        self.assertIsNone(website_host("https://user@host.example.com"))

if __name__ == "__main__":
    unittest.main()
