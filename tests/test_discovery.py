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
    compute_upcoming_seasons,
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


if __name__ == "__main__":
    unittest.main()
