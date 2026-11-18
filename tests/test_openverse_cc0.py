"""Offline regression of strictly licensed, context-aligned Openverse CC0 sources."""
from __future__ import annotations
import copy
import unittest
from unittest.mock import patch
from scripts.openverse_cc0 import (
    openverse_candidate, search_wordpress_cc0, query_family
)
from scripts.auto_premium_sources import search_sources
from scripts.auto_premium import validate_generated_manifest, AutoPremiumError


def row(n=1,title="Office Desk with Paper Notebook and Pen"):
    return {
        "id": f"69d1b679-7bcd-4b14-876a-{n:012d}",
        "source":"wordpress", "provider":"wordpress", "category":"photograph",
        "mature":False, "title":title, "creator":"Photographer",
        "license":"cc0", "license_url":"https://creativecommons.org/publicdomain/zero/1.0/",
        "width":2048, "height":1536,
        "url":f"https://pd.w.org/2026/10/photo-{n}.jpg",
        "foreign_landing_url":f"https://wordpress.org/photos/photo/{n:010d}/",
    }


class OpenverseCC0SafetyTests(unittest.TestCase):
    def test_scene_query_family_is_explicit(self):
        self.assertEqual(query_family("office desk"),"office desk")
        self.assertEqual(query_family("notebook"),"notebook")
        self.assertEqual(query_family("house"),"house")
        self.assertIsNone(query_family("Milky Way"))

    def test_valid_wordpress_cc0_candidate(self):
        candidate = openverse_candidate(row(), "office desk", set())
        self.assertIsNotNone(candidate)
        self.assertEqual(candidate["provider"],"WordPress Photo Directory")
        self.assertEqual(candidate["license_name"],"CC0")
        self.assertEqual(candidate["scene_family"],"office desk")
        self.assertTrue(candidate["id"].startswith("ov-"))
        self.assertIsNone(openverse_candidate(row(), "house", set()))
        self.assertIsNone(openverse_candidate(row(), "office desk", {candidate["id"]}))

    def test_unlicensed_mature_remote_unknown_or_out_of_context_rejected(self):
        valid = row()
        for changed in (
            {"license":"by"},
            {"license_url":"https://example.org/zero/1.0/"},
            {"license_url":"https://creativecommons.org/publicdomain/zero/1.0-malicious"},
            {"source":"flickr"},
            {"category":"illustration"},
            {"mature":True},
            {"url":"https://evil.example.org/photo.jpg"},
            {"url":"http://pd.w.org/a.jpg"},
            {"foreign_landing_url":"https://evil.example.org/photo/123"},
            {"foreign_landing_url":"https://wordpress.org/photos/photo/../../unsafe/"},
            {"width":450},
            {"title":"Milky Way Office Desk Galaxy"},
            {"title":"WordPress Logo on Office Desk"},
            {"title":"Beautiful Orchids and Bouquets"},
            {"title":"Decorative houses for Christmas"},
            {"title":"Featuring windows on a old house in Neckargemünd, Germany"},
            {"title":"A house on a tiny river island"},
            {"title":"Apartment with river waterfront view"},
            {"title":"Office desk", "tags":[{"name":"Christmas decor"},{"name":"desk"}]},
            {"title":"Modern House", "tags":[{"name":"toy"},{"name":"house"}]},
            {"title":"Black and White Screen Door Welcome Sign"},
            {"title":"Lisbon, Portugal Door"},
            {"title":"Security Lock On An Old Wood Barn Door"},
            {"title":"Office with Two Monitors on a Desk"},
            {"title":"Software Developer Coding Workstation Office Desk"},
            {"title":"Mid-century modern elevator doors"},
            {"title":"door, push, handle"},
            {"title":"Commercial storefront door glass push handle"},
            {"title":"The upper half of a metal blue door with the number 5, and Hebrew text"},
            {"title":"An interesting door located in the Gothic district of Barcelona, Spain"},
            {"title":"Ibrahim Sharif’s Office Desk"},
        ):
            with self.subTest(changed=changed):
                self.assertIsNone(openverse_candidate({**valid,**changed},"office desk",set()))

    def test_never_accept_tourist_or_miniature_houses_for_street_editorial(self):
        for title in (
            "Decorative houses for Christmas",
            "Featuring windows on a old house in Neckargemünd, Germany",
            "White-washed House on Cobbled Streets",
            "White-washed lighthouse and a red brick house",
            "A street view of houses with snow covered roofs and backyards",
        ):
            self.assertIsNone(openverse_candidate(row(5,title), "house", set()), title)

    def test_contextual_query_order_outranks_random_date(self):
        def fetch(_url, params):
            if params["q"] == "door":
                return {"results":[row(1,"A wooden entrance door with iron handle")]}
            return {"results":[row(2,"Modern House")]}
        assets=search_wordpress_cc0(["door","house"],set(),2,"2026-11-19",fetcher=fetch)
        self.assertEqual(len(assets),2)
        self.assertEqual(assets[0]["scene_family"],"door")
        self.assertEqual(assets[1]["scene_family"],"house")

    def test_query_results_are_deduplicated_seeded_and_no_network(self):
        pages = {"results":[row(1),row(2),row(1),row(3)]}
        received = []
        def fetch(_url, params):
            received.append(params)
            return pages
        a=search_wordpress_cc0(["office desk"],set(),3,"2026-11-19",fetcher=fetch)
        b=search_wordpress_cc0(["office desk"],set(),3,"2026-11-19",fetcher=fetch)
        self.assertEqual(len(a),3)
        self.assertEqual([p["id"] for p in a],[p["id"] for p in b])
        self.assertEqual(received[0]["source"],"wordpress")
        self.assertEqual(received[0]["license"],"cc0")
        self.assertEqual(len({s["source_page"] for s in a}),3)

    def test_wordpress_selected_before_wikimedia_no_remote_api(self):
        def fake_oversearch(terms,blocked,required,date_key):
            return [{
                "id":f"ov-{n:036d}","provider":"WordPress Photo Directory",
                "source_page":f"https://wordpress.org/photos/photo/{n:010d}/"
            } for n in (1,2,3)]
        with (
            patch("scripts.auto_premium_sources.search_wordpress_cc0",
                  side_effect=fake_oversearch) as primary,
            patch("scripts.auto_premium_sources.search_wikimedia_sources") as fallback,
        ):
            selected=search_sources(["office desk"],set(),3,"2026-11-19")
            self.assertEqual(len(selected),3)
            primary.assert_called_once()
            fallback.assert_not_called()

    def test_generated_qa_must_reject_unsupported_provider(self):
        batch = {"status":"AUTO_QA_APPROVED","media_type":"IMAGE",
                 "automation":{"engine_version":"captapronto-auto-photo-editorial-v1",
                               "quality_gate":"GEOMETRY_AND_RIGHTS_PASSED"},
                 "source_licensing":[{
                    "id":"ov-fake","provider":"Unknown",
                    "source_page":"https://wordpress.org/photos/photo/1111111111/",
                    "license_name":"CC0",
                    "license_url":"https://creativecommons.org/publicdomain/zero/1.0/",
                 }],
                 "design_qa":{k:True for k in (
                    "mobile_360px","text_alignment","safe_margins",
                    "optical_balance","proportions_4x5","brand_logo",
                    "spelling","rights_review"
                 )}}
        with self.assertRaisesRegex(AutoPremiumError,"Fonte"):
            validate_generated_manifest(batch)
        batch["source_licensing"][0]["provider"]="WordPress Photo Directory"
        validate_generated_manifest(batch)
        batch["source_licensing"][0]["source_page"]="https://other.example.org/img"
        with self.assertRaisesRegex(AutoPremiumError,"Fonte"):
            validate_generated_manifest(batch)

if __name__=="__main__":
    unittest.main()
