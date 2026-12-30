"""Unit tests for app.discovery (seasonal calendar, university scanner, professor scanner)."""

from __future__ import annotations

import json
import unittest
from datetime import date
from unittest.mock import patch

import httpx

from app.discovery import (
    EMAIL_VERIFICATION_NOTE,
    USER_AGENT,
    _normalize_level,
    compute_upcoming_seasons,
    scan_internships,
    scan_professors,
    scan_universities,
)


def _make_mock_client_factory(handler):
    """Build a context-manager factory yielding an httpx.Client backed by MockTransport."""

    def _factory():
        return httpx.Client(
            transport=httpx.MockTransport(handler),
            headers={"User-Agent": USER_AGENT},
            timeout=8.0,
        )

    return _factory


class TestComputeUpcomingSeasons(unittest.TestCase):
    def test_dec_29_2026_graduate_and_undergraduate(self) -> None:
        today = date(2026, 12, 29)
        for level in ("graduate", "undergraduate"):
            res = compute_upcoming_seasons(application_level=level, today=today)
            self.assertEqual(res["today"], "2026-12-29")
            self.assertEqual(res["application_level"], level)
            self.assertEqual(res["recommended_next_term"], "Fall 2027")

            by_term = {s["term"]: s for s in res["seasons"]}
            self.assertIn("Spring 2027", by_term)
            self.assertIn("Fall 2027", by_term)
            self.assertIn("Summer 2027", by_term)
            self.assertIn("Winter 2028", by_term)

            # All 4 seasons represented
            season_names = {s["season"] for s in res["seasons"]}
            self.assertEqual(season_names, {"fall", "spring", "summer", "winter"})

            # Chronological by regular deadline
            deadlines = [s["regular_deadline"] for s in res["seasons"]]
            self.assertEqual(deadlines, sorted(deadlines))

            # Spring 2027 already closed on Dec 29, 2026
            self.assertEqual(by_term["Spring 2027"]["status"], "closed")
            self.assertLess(by_term["Spring 2027"]["days_until_regular"], 0)

            # Fall 2027 regular deadline Jan 15, 2027 (17 days) -> closing_soon
            self.assertEqual(by_term["Fall 2027"]["status"], "closing_soon")
            self.assertEqual(by_term["Fall 2027"]["days_until_regular"], 17)
            expected_priority = "2026-11-01" if level == "undergraduate" else "2026-12-01"
            self.assertEqual(by_term["Fall 2027"]["priority_deadline"], expected_priority)

            # Summer 2027 regular deadline Mar 15, 2027 (76 days) -> open_now
            self.assertEqual(by_term["Summer 2027"]["status"], "open_now")
            self.assertEqual(by_term["Summer 2027"]["days_until_regular"], 76)

            # Winter 2028 regular deadline Aug 15, 2027 (229 days) -> upcoming + rolling note
            self.assertEqual(by_term["Winter 2028"]["status"], "upcoming")
            self.assertIn("rolling", by_term["Winter 2028"]["notes"].lower())

    def test_oct_1_2026_recommends_spring_2027(self) -> None:
        res = compute_upcoming_seasons("graduate", today=date(2026, 10, 1))
        self.assertEqual(res["recommended_next_term"], "Spring 2027")
        by_term = {s["term"]: s for s in res["seasons"]}
        self.assertEqual(by_term["Spring 2027"]["status"], "closing_soon")
        self.assertEqual(by_term["Spring 2027"]["days_until_regular"], 14)
        self.assertEqual(by_term["Fall 2027"]["status"], "open_now")

    def test_nov_20_2026_grad_priority_closing_soon(self) -> None:
        res = compute_upcoming_seasons("graduate", today=date(2026, 11, 20))
        by_term = {s["term"]: s for s in res["seasons"]}
        # Grad priority Dec 1 is 11 days away -> closing_soon (<= 14)
        self.assertEqual(by_term["Fall 2027"]["days_until_priority"], 11)
        self.assertEqual(by_term["Fall 2027"]["status"], "closing_soon")
        self.assertEqual(res["recommended_next_term"], "Fall 2027")

    def test_feb_5_2027_falls_back_to_summer_2027(self) -> None:
        res = compute_upcoming_seasons("graduate", today=date(2027, 2, 5))
        by_term = {s["term"]: s for s in res["seasons"]}
        self.assertEqual(by_term["Fall 2027"]["status"], "closed")
        self.assertEqual(by_term["Summer 2027"]["status"], "open_now")
        self.assertEqual(res["recommended_next_term"], "Summer 2027")

    def test_jul_1_2027_prefers_spring_2028(self) -> None:
        res = compute_upcoming_seasons("undergraduate", today=date(2027, 7, 1))
        self.assertEqual(res["recommended_next_term"], "Spring 2028")
        by_term = {s["term"]: s for s in res["seasons"]}
        self.assertEqual(by_term["Winter 2028"]["days_until_priority"], 0)
        self.assertEqual(by_term["Winter 2028"]["status"], "closing_soon")
        self.assertEqual(by_term["Spring 2028"]["status"], "open_now")

    def test_mar_20_2027_skips_winter_for_recommended_term(self) -> None:
        res = compute_upcoming_seasons("graduate", today=date(2027, 3, 20))
        by_term = {s["term"]: s for s in res["seasons"]}
        self.assertEqual(by_term["Summer 2027"]["status"], "closed")
        self.assertEqual(by_term["Winter 2028"]["status"], "open_now")
        self.assertEqual(res["recommended_next_term"], "Spring 2028")


class TestScanUniversities(unittest.TestCase):
    def test_openalex_parsing_state_filter_and_program_routes(self) -> None:
        seen_urls: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen_urls.append(str(request.url))
            self.assertEqual(request.headers.get("User-Agent"), USER_AGENT)
            if "api.openalex.org/institutions" in str(request.url):
                return httpx.Response(
                    200,
                    json={
                        "results": [
                            {
                                "id": "https://openalex.org/I219193219",
                                "ror": "https://ror.org/02dqehb95",
                                "display_name": "Purdue University",
                                "homepage_url": "https://www.purdue.edu/",
                                "geo": {"country_code": "US", "region": "Indiana"},
                            },
                            {
                                "id": "https://openalex.org/I999999999",
                                "ror": "https://ror.org/000000000",
                                "display_name": "Example California College",
                                "homepage_url": "https://example.edu/",
                                "geo": {"country_code": "US", "region": "California"},
                            },
                        ]
                    },
                )
            return httpx.Response(500)

        with patch(
            "app.discovery._make_http_client",
            side_effect=_make_mock_client_factory(handler),
        ):
            res = scan_universities(
                query="Purdue",
                major="Computer Science",
                application_level="undergraduate",
                season="fall",
                state="IN",
                limit=5,
                today=date(2026, 12, 29),
            )

        self.assertEqual(res["source"], "openalex")
        self.assertEqual(res["today"], "2026-12-29")
        self.assertEqual(res["application_level"], "undergraduate")
        self.assertEqual(res["recommended_next_term"], "Fall 2027")
        self.assertEqual(len(res["universities"]), 1)
        uni = res["universities"][0]
        self.assertEqual(uni["name"], "Purdue University")
        self.assertEqual(uni["country"], "US")
        self.assertEqual(uni["state"], "Indiana")
        self.assertEqual(uni["ror_or_id"], "https://ror.org/02dqehb95")
        self.assertEqual(uni["suggested_program"], "B.S. Computer Science")
        self.assertEqual(uni["suggested_term"], "Fall 2027")
        self.assertEqual(uni["priority_deadline"], "2026-11-01")
        self.assertEqual(uni["final_deadline"], "2027-01-15")
        self.assertEqual(uni["intake_status"], "closing_soon")
        self.assertEqual(uni["suggested_route"], "common_app_direct")
        self.assertTrue(any("api.openalex.org/institutions" in u for u in seen_urls))

    def test_graduate_route_heuristics(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": "https://openalex.org/I219193219",
                            "display_name": "Purdue University",
                            "homepage_url": "https://www.purdue.edu/",
                            "geo": {"country_code": "US", "region": "Indiana"},
                        }
                    ]
                },
            )

        with patch(
            "app.discovery._make_http_client",
            side_effect=_make_mock_client_factory(handler),
        ):
            hybrid = scan_universities(
                query="Purdue",
                major="Computer Science",
                application_level="graduate",
                today=date(2026, 12, 29),
            )
            prof = scan_universities(
                query="Purdue",
                major="Business Analytics",
                application_level="graduate",
                today=date(2026, 12, 29),
            )
            research = scan_universities(
                query="Purdue",
                major="Robotics PhD",
                application_level="graduate",
                today=date(2026, 12, 29),
            )

        self.assertEqual(hybrid["universities"][0]["suggested_program"], "MS Computer Science")
        self.assertEqual(hybrid["universities"][0]["suggested_route"], "hybrid_both")
        self.assertEqual(prof["universities"][0]["suggested_route"], "direct_university_rep")
        self.assertEqual(research["universities"][0]["suggested_program"], "Robotics PhD")
        self.assertEqual(research["universities"][0]["suggested_route"], "professor_ra_ta_ga")

    def test_hipolabs_fallback_when_openalex_fails(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if "api.openalex.org" in str(request.url):
                return httpx.Response(503, text="service unavailable")
            if "universities.hipolabs.com" in str(request.url):
                return httpx.Response(
                    200,
                    json=[
                        {
                            "name": "Arizona State University",
                            "state-province": "AZ",
                            "web_pages": ["https://www.asu.edu/"],
                            "domains": ["asu.edu"],
                        }
                    ],
                )
            return httpx.Response(404)

        with patch(
            "app.discovery._make_http_client",
            side_effect=_make_mock_client_factory(handler),
        ):
            res = scan_universities(
                query="Arizona",
                major="Data Science",
                application_level="graduate",
                season="summer",
                state="Arizona",
                today=date(2026, 12, 29),
            )

        self.assertEqual(res["source"], "hipolabs")
        self.assertEqual(len(res["universities"]), 1)
        uni = res["universities"][0]
        self.assertEqual(uni["name"], "Arizona State University")
        self.assertEqual(uni["homepage_url"], "https://www.asu.edu/")
        self.assertEqual(uni["suggested_term"], "Summer 2027")
        self.assertEqual(uni["intake_status"], "open_now")

    def test_offline_curated_fallback_and_limit_clamp(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("offline")

        with patch(
            "app.discovery._make_http_client",
            side_effect=_make_mock_client_factory(handler),
        ):
            res_high = scan_universities(query="", limit=99, today=date(2026, 12, 29))
            res_low = scan_universities(query="Purdue", state="IN", limit=0, today=date(2026, 12, 29))

        self.assertEqual(res_high["source"], "curated_fallback")
        self.assertGreaterEqual(len(res_high["universities"]), 10)
        self.assertLessEqual(len(res_high["universities"]), 20)

        self.assertEqual(res_low["source"], "curated_fallback")
        self.assertEqual(len(res_low["universities"]), 1)
        self.assertEqual(res_low["universities"][0]["name"], "Purdue University")


class TestScanProfessors(unittest.TestCase):
    def test_openalex_professor_extraction_and_no_fabricated_emails(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            url = str(request.url)
            self.assertEqual(request.headers.get("User-Agent"), USER_AGENT)
            if "api.openalex.org/institutions" in url:
                return httpx.Response(
                    200,
                    json={
                        "results": [
                            {
                                "id": "https://openalex.org/I219193219",
                                "display_name": "Purdue University",
                            }
                        ]
                    },
                )
            if "api.openalex.org/works" in url:
                self.assertIn("authorships.institutions.id%3AI219193219", url.replace(":", "%3A"))
                return httpx.Response(
                    200,
                    json={
                        "results": [
                            {
                                "id": "https://openalex.org/W100",
                                "display_name": "Efficient Graph Neural Networks",
                                "publication_year": 2025,
                                "doi": "https://doi.org/10.1234/gnn.2025",
                                "cited_by_count": 120,
                                "authorships": [
                                    {
                                        "author": {
                                            "id": "https://openalex.org/A111",
                                            "display_name": "Dr. Ada Lovelace",
                                            "orcid": "https://orcid.org/0000-0001-2345-6789",
                                        },
                                        "institutions": [
                                            {"id": "https://openalex.org/I219193219"}
                                        ],
                                    },
                                    {
                                        "author": {
                                            "id": "https://openalex.org/A999",
                                            "display_name": "External Coauthor",
                                        },
                                        "institutions": [
                                            {"id": "https://openalex.org/I888888"}
                                        ],
                                    },
                                ],
                            },
                            {
                                "id": "https://openalex.org/W200",
                                "display_name": "Robust ML Systems",
                                "publication_year": 2024,
                                "primary_location": {
                                    "landing_page_url": "https://example.org/paper/200"
                                },
                                "cited_by_count": 45,
                                "authorships": [
                                    {
                                        "author": {
                                            "id": "https://openalex.org/A111",
                                            "display_name": "Dr. Ada Lovelace",
                                        },
                                        "institutions": [
                                            {"id": "https://openalex.org/I219193219"}
                                        ],
                                    },
                                    {
                                        "author": {
                                            "id": "https://openalex.org/A222",
                                            "display_name": "Prof. Alan Turing",
                                        },
                                        "institutions": [
                                            {"id": "https://openalex.org/I219193219"}
                                        ],
                                    },
                                ],
                            },
                        ]
                    },
                )
            if "api.openalex.org/authors" in url:
                return httpx.Response(
                    200,
                    json={
                        "results": [
                            {
                                "id": "https://openalex.org/A111",
                                "works_count": 88,
                                "cited_by_count": 4200,
                            },
                            {
                                "id": "https://openalex.org/A222",
                                "works_count": 52,
                                "cited_by_count": 1900,
                            },
                        ]
                    },
                )
            return httpx.Response(404)

        with patch(
            "app.discovery._make_http_client",
            side_effect=_make_mock_client_factory(handler),
        ):
            res = scan_professors("Purdue University", "machine learning", limit=6)

        self.assertEqual(res["source"], "openalex")
        self.assertEqual(res["university"], "Purdue University")
        self.assertEqual(res["topic"], "machine learning")
        self.assertEqual(len(res["professors"]), 2)

        names = [p["name"] for p in res["professors"]]
        self.assertEqual(names, ["Dr. Ada Lovelace", "Prof. Alan Turing"])
        self.assertNotIn("External Coauthor", names)

        ada = res["professors"][0]
        self.assertEqual(ada["orcid"], "https://orcid.org/0000-0001-2345-6789")
        self.assertEqual(ada["openalex_url"], "https://openalex.org/A111")
        self.assertEqual(ada["works_count"], 88)
        self.assertEqual(ada["cited_by_count"], 4200)
        self.assertEqual(len(ada["recent_papers"]), 2)
        self.assertEqual(ada["recent_papers"][0]["title"], "Efficient Graph Neural Networks")
        self.assertEqual(ada["recent_papers"][0]["year"], 2025)
        self.assertEqual(ada["recent_papers"][0]["url"], "https://doi.org/10.1234/gnn.2025")
        self.assertIn("Efficient Graph Neural Networks", ada["outreach_hook"])
        self.assertEqual(ada["email_verification_note"], EMAIL_VERIFICATION_NOTE)

        # Ensure zero email addresses are fabricated anywhere in the response
        serialized = json.dumps(res)
        self.assertNotIn("@purdue.edu", serialized.lower())
        self.assertNotIn('"email":', serialized.lower())

    def test_fallback_when_offline_or_empty(self) -> None:
        def offline_handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectTimeout("timeout")

        with patch(
            "app.discovery._make_http_client",
            side_effect=_make_mock_client_factory(offline_handler),
        ):
            res = scan_professors("Purdue University", "systems", limit=25)

        self.assertEqual(res["source"], "fallback")
        self.assertEqual(res["professors"], [])
        self.assertIn(EMAIL_VERIFICATION_NOTE, res["note"])

        def empty_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"results": []})

        with patch(
            "app.discovery._make_http_client",
            side_effect=_make_mock_client_factory(empty_handler),
        ):
            res_empty = scan_professors("Unknown Imaginary University", "quantum")

        self.assertEqual(res_empty["source"], "fallback")
        self.assertEqual(res_empty["professors"], [])
        self.assertIn("directory", res_empty["note"].lower())

        res_blank = scan_professors("", "AI")
        self.assertEqual(res_blank["source"], "fallback")
        self.assertEqual(res_blank["professors"], [])


class TestInternshipDiscovery(unittest.TestCase):
    def test_user_agent_and_normalize_level(self) -> None:
        self.assertEqual(USER_AGENT, "grad-visa-mcp/0.9.0")
        for raw in ("internship", "intern", "j1", "j-1", "hospitality_intern", "trainee", "J-1"):
            self.assertEqual(_normalize_level(raw), "internship")
        self.assertEqual(_normalize_level("undergrad"), "undergraduate")
        self.assertEqual(_normalize_level("graduate"), "graduate")
        self.assertEqual(_normalize_level(None), "graduate")

    def test_compute_upcoming_seasons_internship_dec_30_2026(self) -> None:
        today = date(2026, 12, 30)
        res = compute_upcoming_seasons(application_level="internship", today=today)
        self.assertEqual(res["today"], "2026-12-30")
        self.assertEqual(res["application_level"], "internship")
        self.assertEqual(res["recommended_next_term"], "Summer 2027")

        # Chronological by regular deadline
        deadlines = [s["regular_deadline"] for s in res["seasons"]]
        self.assertEqual(deadlines, sorted(deadlines))

        # All 4 U.S. internship hiring windows represented
        season_names = {s["season"] for s in res["seasons"]}
        self.assertEqual(season_names, {"summer", "fall", "winter", "spring"})

        by_term = {s["term"]: s for s in res["seasons"]}
        self.assertIn("Summer 2027", by_term)
        self.assertIn("Fall 2027", by_term)
        self.assertIn("Winter 2028", by_term)
        self.assertIn("Spring 2028", by_term)

        self.assertEqual(by_term["Summer 2027"]["status"], "open_now")
        self.assertIn("j-1", by_term["Summer 2027"]["notes"].lower())
        self.assertIn("ds-2019", by_term["Summer 2027"]["notes"].lower())
        self.assertIn("resort", by_term["Winter 2028"]["notes"].lower())
        self.assertIn("rolling", by_term["Spring 2028"]["notes"].lower())

        # Alias normalization works inside compute_upcoming_seasons
        alias_res = compute_upcoming_seasons(application_level="j-1", today=today)
        self.assertEqual(alias_res["application_level"], "internship")
        self.assertEqual(alias_res["recommended_next_term"], "Summer 2027")

    def test_scan_internships_hospitality_contract_and_no_emails(self) -> None:
        required_keys = {
            "name",
            "country",
            "state",
            "homepage_url",
            "ror_or_id",
            "suggested_program",
            "suggested_term",
            "priority_deadline",
            "final_deadline",
            "intake_status",
            "funding_signal",
            "recommended_route",
            "suggested_route",
            "source",
            "host_type",
            "field",
            "estimated_upfront_usd",
            "estimated_monthly_stipend_usd",
            "housing_option",
            "affordability_tier",
            "notes",
        }
        res = scan_internships(
            query="Hotel Management",
            field="hospitality",
            season="summer",
            limit=20,
            today=date(2026, 12, 30),
        )
        self.assertEqual(res["source"], "curated_j1_directory")
        self.assertEqual(res["application_level"], "internship")
        self.assertEqual(res["recommended_next_term"], "Summer 2027")

        items = res["internships"]
        self.assertEqual(items, res["universities"])
        names = {item["name"] for item in items}

        # Verify all required hospitality hosts and J-1 sponsors are present
        for expected_name in (
            "Marriott International",
            "Hilton Worldwide",
            "Hyatt Hotels",
            "Four Seasons Resorts",
            "The Ritz-Carlton",
            "Omni Hotels & Resorts",
            "The Broadmoor",
            "Walt Disney World Hospitality",
            "HRC International",
            "Alliance Abroad Group",
            "CIEE Exchange",
            "InterExchange Career Training",
            "Intrax Global Internships",
            "Cultural Vistas",
        ):
            self.assertIn(expected_name, names)

        host_types = {item["host_type"] for item in items}
        self.assertEqual(host_types, {"employer", "j1_sponsor"})
        tiers = {item["affordability_tier"] for item in items}
        self.assertEqual(tiers, {"affordable", "moderate", "expensive"})
        housing = {item["housing_option"] for item in items}
        self.assertEqual(housing, {"included", "subsidized", "self_paid"})

        for item in items:
            self.assertTrue(required_keys.issubset(item.keys()))
            self.assertEqual(item["source"], "curated_j1_directory")
            self.assertEqual(item["suggested_term"], "Summer 2027")
            self.assertTrue(item["homepage_url"].startswith("https://"))
            self.assertIsInstance(item["estimated_upfront_usd"], int)
            self.assertIsInstance(item["estimated_monthly_stipend_usd"], int)
            self.assertIn(item["recommended_route"], {"direct_host_plus_sponsor", "j1_sponsor_placement"})

        # Default limit=8 includes BOTH hospitality hosts and J-1 sponsors
        top8 = scan_internships(field="hospitality", limit=8, today=date(2026, 12, 30))["internships"]
        self.assertEqual(len(top8), 8)
        self.assertIn("employer", {i["host_type"] for i in top8})
        self.assertIn("j1_sponsor", {i["host_type"] for i in top8})

        # Zero fabricated emails anywhere in serialized response
        serialized = json.dumps(res)
        self.assertNotIn("@", serialized)

    def test_scan_internships_food_science_and_software_engineering(self) -> None:
        food_res = scan_internships(field="Food Science", limit=10, today=date(2026, 12, 30))
        food_items = food_res["internships"]
        self.assertTrue(len(food_items) >= 2)
        food_names = [i["name"] for i in food_items]
        self.assertIn("Purdue University Food Science R&D", food_names[:2])
        self.assertIn("Cornell University Food Science R&D", food_names[:2])
        self.assertNotIn("Four Seasons Resorts", food_names)

        swe_res = scan_internships(query="Software Engineering", limit=10, today=date(2026, 12, 30))
        swe_items = swe_res["internships"]
        self.assertTrue(len(swe_items) >= 2)
        swe_names = [i["name"] for i in swe_items]
        self.assertIn("Google", swe_names[:2])
        self.assertIn("Microsoft", swe_names[:2])

        # Verify business and engineering entries also resolve cleanly
        biz_names = [i["name"] for i in scan_internships(field="business", limit=10)["internships"]]
        self.assertIn("Deloitte", biz_names)
        self.assertIn("J.P. Morgan", biz_names)

        eng_names = [i["name"] for i in scan_internships(field="engineering", limit=10)["internships"]]
        self.assertIn("Siemens", eng_names)
        self.assertIn("Boeing", eng_names)

    def test_scan_internships_state_filter_and_limit_clamp(self) -> None:
        fl_res = scan_internships(field="hospitality", state="FL", limit=10, today=date(2026, 12, 30))
        self.assertTrue(len(fl_res["internships"]) >= 3)
        for item in fl_res["internships"]:
            self.assertEqual(item["state"], "Florida")

        # Limit clamping: 0 -> 1, 99 -> <= 20
        low = scan_internships(field="hospitality", limit=0, today=date(2026, 12, 30))
        self.assertEqual(len(low["internships"]), 1)

        high = scan_internships(limit=99, today=date(2026, 12, 30))
        self.assertLessEqual(len(high["internships"]), 20)
        self.assertEqual(len(high["internships"]), 20)

    def test_scan_universities_delegates_for_internship_level(self) -> None:
        def fail_if_called():
            raise AssertionError("HTTP client should not be called for curated internship delegation")

        with patch("app.discovery._make_http_client", side_effect=fail_if_called):
            res = scan_universities(
                query="hotel",
                major="Hospitality",
                application_level="j1",
                season="summer",
                state="CO",
                limit=5,
                today=date(2026, 12, 30),
            )

        self.assertEqual(res["source"], "curated_j1_directory")
        self.assertEqual(res["application_level"], "internship")
        self.assertEqual(res["recommended_next_term"], "Summer 2027")
        self.assertEqual(len(res["universities"]), 1)
        broadmoor = res["universities"][0]
        self.assertEqual(broadmoor["name"], "The Broadmoor")
        self.assertEqual(broadmoor["state"], "Colorado")
        self.assertEqual(broadmoor["housing_option"], "included")
        self.assertEqual(broadmoor["affordability_tier"], "affordable")

    def test_openalex_api_key_forwarded_when_set(self) -> None:
        seen_params: list[dict[str, str]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen_params.append(dict(request.url.params))
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": "https://openalex.org/I1",
                            "display_name": "Purdue University",
                            "geo": {"country_code": "US", "region": "Indiana"},
                            "homepage_url": "https://www.purdue.edu/",
                        }
                    ]
                },
            )

        with (
            patch.dict("os.environ", {"OPENALEX_API_KEY": "oa_test_key_123"}, clear=False),
            patch("app.discovery._make_http_client", side_effect=_make_mock_client_factory(handler)),
        ):
            res = scan_universities(query="Purdue", limit=2)
        self.assertEqual(res["source"], "openalex")
        self.assertEqual(seen_params[0].get("api_key"), "oa_test_key_123")

        seen_params.clear()
        with (
            patch.dict("os.environ", {"OPENALEX_API_KEY": ""}, clear=False),
            patch("app.discovery._make_http_client", side_effect=_make_mock_client_factory(handler)),
        ):
            scan_universities(query="Purdue", limit=2)
        self.assertNotIn("api_key", seen_params[0])

    def test_scan_professors_recency_filter_relevance_sort_and_fallback(self) -> None:
        works_calls: list[dict[str, str]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            url = str(request.url)
            if "api.openalex.org/institutions" in url:
                return httpx.Response(
                    200,
                    json={"results": [{"id": "https://openalex.org/I99", "display_name": "MIT"}]},
                )
            if "api.openalex.org/works" in url:
                params = dict(request.url.params)
                works_calls.append(params)
                # First call (with publication_year filter) returns empty -> triggers fallback call
                if "publication_year:>" in params.get("filter", ""):
                    return httpx.Response(200, json={"results": []})
                return httpx.Response(
                    200,
                    json={
                        "results": [
                            {
                                "id": "https://openalex.org/W1",
                                "display_name": "Classic ML Theory",
                                "publication_year": 2018,
                                "cited_by_count": 500,
                                "authorships": [
                                    {
                                        "author": {"id": "https://openalex.org/A50", "display_name": "Dr. Grace Hopper"},
                                        "institutions": [{"id": "https://openalex.org/I99"}],
                                    }
                                ],
                            }
                        ]
                    },
                )
            if "api.openalex.org/authors" in url:
                return httpx.Response(200, json={"results": []})
            return httpx.Response(404)

        with patch("app.discovery._make_http_client", side_effect=_make_mock_client_factory(handler)):
            res = scan_professors("MIT", "machine learning", limit=4)

        self.assertEqual(res["source"], "openalex")
        self.assertEqual(len(works_calls), 2)
        expected_gt = date.today().year - 6
        self.assertIn(f"publication_year:>{expected_gt}", works_calls[0]["filter"])
        self.assertEqual(works_calls[0]["sort"], "relevance_score:desc")
        self.assertNotIn("publication_year:>", works_calls[1]["filter"])
        self.assertEqual(works_calls[1]["sort"], "relevance_score:desc")
        self.assertEqual(res["professors"][0]["name"], "Dr. Grace Hopper")

    def test_state_only_openalex_universities_top100_and_supplemental(self) -> None:
        inst_calls: list[dict[str, str]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            params = dict(request.url.params)
            inst_calls.append(params)
            if params.get("per-page") == "100":
                return httpx.Response(
                    200,
                    json={
                        "results": [
                            {
                                "id": "https://openalex.org/I1",
                                "display_name": "Stanford University",
                                "geo": {"country_code": "US", "region": "California"},
                                "homepage_url": "https://www.stanford.edu/",
                            },
                            {
                                "id": "https://openalex.org/I2",
                                "display_name": "MIT",
                                "geo": {"country_code": "US", "region": "Massachusetts"},
                                "homepage_url": "https://www.mit.edu/",
                            },
                        ]
                    },
                )
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": "https://openalex.org/I1",
                            "display_name": "Stanford University",
                            "geo": {"country_code": "US", "region": "California"},
                            "homepage_url": "https://www.stanford.edu/",
                        },
                        {
                            "id": "https://openalex.org/I3",
                            "display_name": "University of California, Berkeley",
                            "geo": {"country_code": "US", "region": "California"},
                            "homepage_url": "https://www.berkeley.edu/",
                        },
                    ]
                },
            )

        with patch("app.discovery._make_http_client", side_effect=_make_mock_client_factory(handler)):
            res = scan_universities(query="", major="CS", application_level="undergraduate", state="CA", limit=2)

        self.assertEqual(res["source"], "openalex")
        self.assertEqual(len(inst_calls), 2)
        self.assertEqual(inst_calls[0].get("sort"), "cited_by_count:desc")
        self.assertEqual(inst_calls[0].get("per-page"), "100")
        self.assertEqual(inst_calls[1].get("search"), "California")
        names = [u["name"] for u in res["universities"]]
        self.assertEqual(names, ["Stanford University", "University of California, Berkeley"])

    def test_scan_internships_tavily_live_and_fallback(self) -> None:
        def ok_handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(str(request.url), "https://api.tavily.com/search")
            body = json.loads(request.content.decode())
            self.assertEqual(body["api_key"], "tvly_test")
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "title": "Marriott J-1 Hospitality Intern 2027",
                            "url": "https://jobs.example.com/marriott-j1",
                            "content": "Paid 12-month front desk rotation for international hospitality students.",
                        }
                    ]
                },
            )

        with (
            patch.dict("os.environ", {"TAVILY_API_KEY": "tvly_test"}, clear=False),
            patch("app.discovery._make_http_client", side_effect=_make_mock_client_factory(ok_handler)),
        ):
            live_res = scan_internships(field="hospitality", limit=4, today=date(2026, 12, 30))

        self.assertEqual(live_res["source"], "live_web_tavily+curated_j1")
        self.assertEqual(len(live_res["internships"]), 4)
        first = live_res["internships"][0]
        self.assertEqual(first["source"], "live_web_tavily")
        self.assertEqual(first["host_type"], "live_listing")
        self.assertEqual(first["homepage_url"], "https://jobs.example.com/marriott-j1")

        # Error falls back cleanly to curated_j1_directory
        def err_handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectTimeout("boom")

        with (
            patch.dict("os.environ", {"TAVILY_API_KEY": "tvly_test"}, clear=False),
            patch("app.discovery._make_http_client", side_effect=_make_mock_client_factory(err_handler)),
        ):
            fb_res = scan_internships(field="hospitality", limit=4, today=date(2026, 12, 30))
        self.assertEqual(fb_res["source"], "curated_j1_directory")

        # Unset key returns curated_j1_directory without HTTP call
        with (
            patch.dict("os.environ", {"TAVILY_API_KEY": ""}, clear=False),
            patch("app.discovery._make_http_client", side_effect=AssertionError("should not call HTTP")),
        ):
            unset_res = scan_internships(field="hospitality", limit=4, today=date(2026, 12, 30))
        self.assertEqual(unset_res["source"], "curated_j1_directory")

    def test_course_start_dates_included_for_grad_and_internship(self) -> None:
        grad = compute_upcoming_seasons(application_level="graduate", today=date(2026, 12, 31))
        by_term = {s["term"]: s for s in grad["seasons"]}
        self.assertEqual(by_term["Fall 2027"]["course_start_date"], "2027-08-25")
        self.assertEqual(by_term["Fall 2027"]["course_start_window"], "Late Aug 2027")
        self.assertEqual(by_term["Spring 2028"]["course_start_date"], "2028-01-15")
        self.assertEqual(by_term["Summer 2027"]["course_start_date"], "2027-05-18")
        self.assertEqual(by_term["Winter 2028"]["course_start_date"], "2028-01-05")

        intern = compute_upcoming_seasons(application_level="internship", today=date(2026, 12, 31))
        iby = {s["term"]: s for s in intern["seasons"]}
        self.assertEqual(iby["Summer 2027"]["course_start_date"], "2027-05-15")
        self.assertEqual(iby["Summer 2027"]["course_start_window"], "May–Aug 2027")
        self.assertEqual(iby["Winter 2028"]["course_start_date"], "2027-12-01")

    def test_deepseek_universities_live_and_fallback(self) -> None:
        def ds_ok(request: httpx.Request) -> httpx.Response:
            url = str(request.url)
            if "/v1/tools/search" in url:
                return httpx.Response(
                    200,
                    json={"results": [{"title": "Cornell MS Food Science", "url": "https://foodscience.cals.cornell.edu/", "snippet": "Fall 2027 deadline Jan 15"}]},
                )
            self.assertIn("api.deepseek.com/chat/completions", url)
            content = json.dumps(
                {
                    "universities": [
                        {
                            "name": "Cornell University",
                            "state": "New York",
                            "homepage_url": "https://foodscience.cals.cornell.edu/",
                            "suggested_program": "MS Food Science",
                            "priority_deadline": "2026-12-01",
                            "final_deadline": "2027-01-15",
                            "course_start_date": "2027-08-25",
                            "funding_signal": "Graduate assistantships available",
                        }
                    ]
                }
            )
            return httpx.Response(200, json={"choices": [{"message": {"content": f"```json\n{content}\n```"}}]})

        with (
            patch.dict("os.environ", {"DEEPSEEK_API_KEY": "ds_test_key"}, clear=False),
            patch("app.discovery._make_deepseek_client", side_effect=_make_mock_client_factory(ds_ok)),
        ):
            res = scan_universities(major="MS Food Science", application_level="graduate", limit=4, today=date(2026, 12, 31))
        self.assertEqual(res["source"], "deepseek_web_search")
        self.assertEqual(res["universities"][0]["name"], "Cornell University")
        self.assertEqual(res["universities"][0]["course_start_date"], "2027-08-25")

        # Fallback to OpenAlex when DeepSeek fails
        def ds_fail(request: httpx.Request) -> httpx.Response:
            return httpx.Response(500, text="server error")

        def oa_ok(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={"results": [{"id": "https://openalex.org/I1", "display_name": "Purdue University", "geo": {"country_code": "US", "region": "Indiana"}, "homepage_url": "https://www.purdue.edu/"}]},
            )

        with (
            patch.dict("os.environ", {"DEEPSEEK_API_KEY": "ds_test_key"}, clear=False),
            patch("app.discovery._make_deepseek_client", side_effect=_make_mock_client_factory(ds_fail)),
            patch("app.discovery._make_http_client", side_effect=_make_mock_client_factory(oa_ok)),
        ):
            fb = scan_universities(query="Purdue", limit=2, today=date(2026, 12, 31))
        self.assertEqual(fb["source"], "openalex")

    def test_deepseek_internships_live_and_fallback(self) -> None:
        def ds_ok(request: httpx.Request) -> httpx.Response:
            if "/v1/tools/search" in str(request.url):
                return httpx.Response(
                    200,
                    json={"results": [{"title": "Four Seasons Resort Maui J-1", "url": "https://jobs.fourseasons.com/", "snippet": "Paid hospitality J-1 internship"}]},
                )
            content = json.dumps(
                {
                    "internships": [
                        {
                            "name": "Four Seasons Resort Maui J-1",
                            "state": "Hawaii",
                            "homepage_url": "https://jobs.fourseasons.com/",
                            "suggested_program": "Hospitality Operations J-1 Intern",
                            "host_type": "employer",
                            "estimated_upfront_usd": 4200,
                            "estimated_monthly_stipend_usd": 2900,
                            "housing_option": "subsidized",
                            "affordability_tier": "moderate",
                            "funding_signal": "Paid hourly stipend",
                            "notes": "Contact hr@fourseasons.example for info",
                        }
                    ]
                }
            )
            return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

        with (
            patch.dict("os.environ", {"DEEPSEEK_API_KEY": "ds_test_key"}, clear=False),
            patch("app.discovery._make_deepseek_client", side_effect=_make_mock_client_factory(ds_ok)),
        ):
            res = scan_internships(field="Hotel Management", limit=4, today=date(2026, 12, 31))
        self.assertEqual(res["source"], "deepseek_web_search+curated_j1")
        self.assertEqual(res["internships"][0]["name"], "Four Seasons Resort Maui J-1")
        self.assertNotIn("hr@fourseasons.example", res["internships"][0]["notes"])

        # Fallback to curated on error
        def ds_err(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectTimeout("timeout")

        with (
            patch.dict("os.environ", {"DEEPSEEK_API_KEY": "ds_test_key"}, clear=False),
            patch("app.discovery._make_deepseek_client", side_effect=_make_mock_client_factory(ds_err)),
        ):
            fb = scan_internships(field="Hotel Management", limit=4, today=date(2026, 12, 31))
        self.assertEqual(fb["source"], "curated_j1_directory")

    def test_deepseek_professors_strips_emails_and_two_step_fallback(self) -> None:
        calls: list[str] = []

        def two_step_handler(request: httpx.Request) -> httpx.Response:
            url = str(request.url)
            calls.append(url)
            body = json.loads(request.content.decode())
            if "/chat/completions" in url and body.get("tools"):
                # Simulate inline tool not supported -> HTTP 400
                return httpx.Response(400, text="unsupported tool")
            if "/v1/tools/search" in url:
                return httpx.Response(
                    200,
                    json={
                        "results": [
                            {
                                "title": "Prof. Jane Doe - Purdue Food Science",
                                "url": "https://ag.purdue.edu/department/foodsci/jane-doe",
                                "snippet": "Active research in food safety.",
                            }
                        ]
                    },
                )
            if "/chat/completions" in url:
                content = json.dumps(
                    {
                        "professors": [
                            {
                                "name": "Jane Doe (jdoe@purdue.edu)",
                                "profile_url": "https://ag.purdue.edu/department/foodsci/jane-doe",
                                "recent_papers": [
                                    {
                                        "title": "Rapid Food Safety Sensors",
                                        "year": 2025,
                                        "url": "https://doi.org/10.1000/test",
                                    }
                                ],
                            }
                        ]
                    }
                )
                return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})
            return httpx.Response(404)

        with (
            patch.dict("os.environ", {"DEEPSEEK_API_KEY": "ds_test_key"}, clear=False),
            patch("app.discovery._make_deepseek_client", side_effect=_make_mock_client_factory(two_step_handler)),
        ):
            res = scan_professors("Purdue University", "food science", limit=3)

        self.assertEqual(res["source"], "deepseek_web_search")
        self.assertEqual(len(calls), 2)
        self.assertIn("/v1/tools/search", calls[0])
        self.assertIn("/chat/completions", calls[1])
        self.assertEqual(len(res["professors"]), 1)
        prof = res["professors"][0]
        self.assertNotIn("@", json.dumps(res))
        self.assertEqual(prof["email_verification_note"], EMAIL_VERIFICATION_NOTE)
        self.assertEqual(prof["recent_papers"][0]["title"], "Rapid Food Safety Sensors")


if __name__ == "__main__":
    unittest.main()
