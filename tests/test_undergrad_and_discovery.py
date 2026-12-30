"""Tests for v0.5.0 undergraduate onboarding, doc readiness, discovery tool/API, and DB migration."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.db import GradVisaStore
from app.main import create_app
from app.models import StudentProfileUpsert
from app.tools import TOOL_DEFINITIONS, dispatch_tool, summarize_tool_output


def _make_fake_discovery_module() -> types.ModuleType:
    mod = types.ModuleType("app.discovery")

    def compute_upcoming_seasons(application_level: str = "graduate", today=None) -> dict:
        if application_level == "undergraduate":
            return {
                "today": "2026-12-29",
                "application_level": "undergraduate",
                "recommended_next_term": "Fall 2027",
                "seasons": [
                    {
                        "season": "fall",
                        "year": 2027,
                        "term": "Fall 2027",
                        "status": "closing_soon",
                        "priority_deadline": "2026-11-01",
                        "regular_deadline": "2027-01-15",
                        "days_until_priority": -58,
                        "days_until_regular": 17,
                        "notes": "Common App EA/priority Nov 1, regular Jan 15.",
                    },
                    {
                        "season": "summer",
                        "year": 2027,
                        "term": "Summer 2027",
                        "status": "open_now",
                        "priority_deadline": "2027-02-01",
                        "regular_deadline": "2027-03-15",
                        "days_until_priority": 34,
                        "days_until_regular": 76,
                        "notes": "Summer intake open.",
                    },
                    {
                        "season": "winter",
                        "year": 2027,
                        "term": "Winter 2027",
                        "status": "upcoming",
                        "priority_deadline": "2027-07-01",
                        "regular_deadline": "2027-08-15",
                        "days_until_priority": 184,
                        "days_until_regular": 229,
                        "notes": "Limited rolling/transfer programs.",
                    },
                    {
                        "season": "spring",
                        "year": 2028,
                        "term": "Spring 2028",
                        "status": "upcoming",
                        "priority_deadline": "2027-09-01",
                        "regular_deadline": "2027-10-15",
                        "days_until_priority": 246,
                        "days_until_regular": 290,
                        "notes": "Spring undergraduate intake.",
                    },
                ],
            }
        return {
            "today": "2026-12-29",
            "application_level": "graduate",
            "recommended_next_term": "Fall 2027",
            "seasons": [
                {
                    "season": "fall",
                    "year": 2027,
                    "term": "Fall 2027",
                    "status": "closing_soon",
                    "priority_deadline": "2026-12-01",
                    "regular_deadline": "2027-01-15",
                    "days_until_priority": -28,
                    "days_until_regular": 17,
                    "notes": "Graduate priority Dec 1, regular Jan 15.",
                },
                {
                    "season": "spring",
                    "year": 2028,
                    "term": "Spring 2028",
                    "status": "upcoming",
                    "priority_deadline": "2027-09-01",
                    "regular_deadline": "2027-10-15",
                    "days_until_priority": 246,
                    "days_until_regular": 290,
                    "notes": "Graduate Spring intake.",
                },
            ],
        }

    def scan_universities(
        query: str = "",
        major: str = "",
        application_level: str = "graduate",
        season: str | None = None,
        state: str = "",
        limit: int = 8,
        today=None,
    ) -> dict:
        seasons_data = compute_upcoming_seasons(application_level=application_level)
        return {
            "source": "openalex",
            "today": seasons_data["today"],
            "application_level": application_level,
            "recommended_next_term": seasons_data["recommended_next_term"],
            "seasons": seasons_data["seasons"],
            "universities": [
                {
                    "name": query or "Purdue University",
                    "country": "US",
                    "state": state or "Indiana",
                    "homepage_url": "https://www.purdue.edu/",
                    "ror_or_id": "https://openalex.org/I219193219",
                    "suggested_program": (
                        f"B.S. {major or 'Computer Science'}"
                        if application_level == "undergraduate"
                        else f"MS {major or 'Computer Science'}"
                    ),
                    "suggested_term": f"{season.title()} 2027" if season else "Fall 2027",
                    "priority_deadline": "2026-11-01" if application_level == "undergraduate" else "2026-12-01",
                    "final_deadline": "2027-01-15",
                    "intake_status": "closing_soon",
                    "suggested_route": "common_app_direct" if application_level == "undergraduate" else "hybrid_both",
                    "funding_signal": "Merit scholarship" if application_level == "undergraduate" else "RA/TA funding",
                }
            ][:limit],
        }

    def scan_professors(university: str, topic: str, limit: int = 6) -> dict:
        return {
            "source": "openalex",
            "university": university,
            "topic": topic,
            "professors": [
                {
                    "name": "Dr. Ada Researcher",
                    "openalex_url": "https://openalex.org/A123456789",
                    "orcid": "https://orcid.org/0000-0000-0000-0001",
                    "cited_by_count": 4200,
                    "works_count": 85,
                    "recent_papers": [
                        {
                            "title": f"Advances in {topic or 'Machine Learning'}",
                            "year": 2026,
                            "url": "https://doi.org/10.1000/example",
                        }
                    ],
                    "outreach_hook": f"Mentioned their 2026 paper on {topic or 'Machine Learning'}.",
                    "email_verification_note": "Verify official .edu faculty email on the university department directory before sending.",
                }
            ][:limit],
            "note": "Verify emails on the official university directory.",
        }

    mod.compute_upcoming_seasons = compute_upcoming_seasons  # type: ignore[attr-defined]
    mod.scan_universities = scan_universities  # type: ignore[attr-defined]
    mod.scan_professors = scan_professors  # type: ignore[attr-defined]
    return mod


class TestUndergradAndDiscovery(unittest.TestCase):
    def setUp(self) -> None:
        self._discovery_patch = patch.dict(sys.modules, {"app.discovery": _make_fake_discovery_module()})
        self._discovery_patch.start()
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "v050_test.db"
        self.store = GradVisaStore(f"sqlite:///{self.db_path}")

    def tearDown(self) -> None:
        self._tmpdir.cleanup()
        self._discovery_patch.stop()

    def test_app_version_default_is_080(self) -> None:
        self.assertEqual(Settings().app_version, "0.9.0")

    def test_undergraduate_profile_readiness_and_seeded_docs(self) -> None:
        readiness = {
            "high_school_transcripts": "ready",
            "board_exam_certificate": "in_progress",
            "english_proficiency": "ready",
            "sat_act_status": "not_applicable",
            "personal_essay": "in_progress",
            "counselor_teacher_lors": "missing",
            "financial_support_docs": "in_progress",
            "valid_passport": "ready",
        }
        res = dispatch_tool(
            self.store,
            "ug-student",
            "manage_applications",
            {
                "profile": {
                    "application_level": "undergraduate",
                    "prior_education": "+2 Science (NEB)",
                    "gpa_or_percentage": "3.85 / 4.0",
                    "test_scores_summary": "IELTS 7.5, Test-Optional SAT",
                    "target_us_program": "B.S. Computer Science",
                    "target_term": "auto",
                    "intake_season": "auto",
                    "course_type": "undergrad_major",
                    "application_route": "auto_recommend",
                    "undergrad_doc_readiness": readiness,
                },
                "force_reset_quickstart": True,
            },
        )
        prof = res["student_profile"]
        self.assertEqual(prof["application_level"], "undergraduate")
        self.assertEqual(prof["prior_education"], "+2 Science (NEB)")
        self.assertEqual(prof["bachelor_degree"], "+2 Science (NEB)")
        self.assertEqual(prof["target_us_program"], "B.S. Computer Science")
        self.assertEqual(prof["target_us_master_program"], "B.S. Computer Science")
        self.assertEqual(prof["target_term"], "Fall 2027")
        self.assertEqual(prof["test_scores_summary"], "IELTS 7.5, Test-Optional SAT")
        self.assertEqual(prof["recommended_route"], "common_app_direct")
        self.assertEqual(prof["application_route"], "common_app_direct")
        self.assertEqual(prof["undergrad_doc_readiness"], readiness)
        self.assertTrue(any("Scholarship" in r for r in prof["eligible_roles"]))
        self.assertIn("do NOT email professors", prof["route_guidance"])

        # Seeded undergrad core documents reflect all 8 readiness statuses directly,
        # AND each university gets its own tailored requirement docs (SAT/ACT, English, Financial, Essay).
        all_docs = res["workspace"]["tables"]["documents"]
        core_docs = [d for d in all_docs if not d.get("university_id")]
        uni_docs = [d for d in all_docs if d.get("university_id")]
        self.assertEqual(len(core_docs), 13)
        self.assertEqual(len(uni_docs), 9 * 4)
        docs = {d["title"]: d for d in core_docs}
        self.assertEqual(docs["High School Transcripts (Grades 9–12)"]["status"], "ready")
        self.assertEqual(docs["+2 / Board Exam Certificate"]["status"], "in_progress")
        self.assertEqual(docs["English Proficiency (IELTS / TOEFL / Duolingo)"]["status"], "ready")
        self.assertEqual(docs["SAT / ACT Score Plan"]["status"], "ready")
        self.assertIn("Not Applicable", docs["SAT / ACT Score Plan"]["notes"])
        self.assertEqual(docs["Common App Personal Essay & Supplements"]["status"], "in_progress")
        self.assertEqual(docs["Counselor Report & Teacher LORs"]["status"], "missing")
        self.assertEqual(docs["Financial Support & Bank Sponsor Letters"]["status"], "in_progress")
        self.assertEqual(docs["Valid Passport (6+ Months Validity)"]["status"], "ready")

        # Verify school-specific SAT/ACT differentiation: Purdue/UGA required vs UIUC optional
        unis_by_name = {u["name"]: u["id"] for u in res["workspace"]["tables"]["universities"]}
        purdue_sat = next(
            d for d in uni_docs if d["university_id"] == unis_by_name["Purdue University"] and d["category"] == "testing"
        )
        uiuc_sat = next(
            d
            for d in uni_docs
            if d["university_id"] == unis_by_name["University of Illinois Urbana-Champaign (UIUC)"]
            and d["category"] == "testing"
        )
        self.assertEqual(purdue_sat["requirement_level"], "required")
        self.assertEqual(uiuc_sat["requirement_level"], "optional")

        # Seeded undergrad drafts mention Common App / Counselor, not cold RA emails
        drafts = res["workspace"]["tables"]["email_drafts"]
        self.assertEqual(len(drafts), 3)
        self.assertTrue(any("Common App" in d["subject"] for d in drafts))
        self.assertTrue(any("Counselor" in d["recipient_name"] for d in drafts))

        # Seeded undergrad universities use undergrad EA deadline 2026-11-01
        unis = res["workspace"]["tables"]["universities"]
        self.assertEqual(len(unis), 9)
        self.assertEqual(unis[0]["priority_deadline"], "2026-11-01")
        self.assertTrue(all(u["program"] == "B.S. Computer Science" for u in unis))

    def test_graduate_backwards_compatibility_and_validation(self) -> None:
        # Old v0.4.0 payload with only bachelor_degree + target_us_master_program still works
        model = StudentProfileUpsert(
            bachelor_degree="B.E. Computer Engineering",
            target_us_master_program="MS Data Science",
            course_type="thesis_research",
            application_route="auto_recommend",
        )
        self.assertEqual(model.prior_education, "B.E. Computer Engineering")
        self.assertEqual(model.target_us_program, "MS Data Science")
        self.assertEqual(model.application_level, "graduate")

        saved = self.store.upsert_student_profile("grad-compat", model)
        self.assertEqual(saved["recommended_route"], "professor_ra_ta_ga")
        self.assertEqual(saved["target_term"], "Fall 2027")

        # Missing both prior education fields fails cleanly
        with self.assertRaises(ValidationError):
            StudentProfileUpsert(target_us_master_program="MS Computer Science")

        # Missing both target program fields fails cleanly
        with self.assertRaises(ValidationError):
            StudentProfileUpsert(bachelor_degree="B.Sc. Physics")

    def test_discover_tool_dispatch_and_summary(self) -> None:
        disc_tool = next(t for t in TOOL_DEFINITIONS if t["name"] == "discover_universities_and_faculty")
        self.assertTrue(disc_tool["annotations"]["readOnlyHint"])
        self.assertTrue(disc_tool["annotations"]["openWorldHint"])

        out = dispatch_tool(
            self.store,
            "disc-user",
            "discover_universities_and_faculty",
            {
                "mode": "all",
                "application_level": "undergraduate",
                "query": "Purdue",
                "major_or_topic": "machine learning",
                "university_for_professors": "Purdue University",
                "season": "fall",
                "state": "Indiana",
                "limit": 4,
            },
        )
        self.assertEqual(out["ui_tab"], "discover")
        self.assertEqual(out["today"], "2026-12-29")
        self.assertEqual(out["recommended_next_term"], "Fall 2027")
        self.assertEqual(len(out["seasons"]), 4)
        self.assertEqual(len(out["universities_found"]), 1)
        self.assertEqual(out["universities_found"][0]["name"], "Purdue")
        self.assertEqual(len(out["professors_found"]), 1)
        self.assertEqual(out["sources"]["universities"], "openalex")
        self.assertEqual(out["sources"]["professors"], "openalex")
        self.assertIn("workspace", out)

        summary = summarize_tool_output("discover_universities_and_faculty", out)
        assert summary is not None
        self.assertIn("Discovery Live Scan:", summary)
        self.assertIn("Fall 2027", summary)

        # mode="professors" without university_for_professors skips cleanly
        skip_out = dispatch_tool(
            self.store,
            "disc-user",
            "discover_universities_and_faculty",
            {"mode": "professors", "application_level": "graduate"},
        )
        self.assertEqual(skip_out["professors_found"], [])
        self.assertEqual(skip_out["sources"]["professors"], "skipped")

    def test_seasons_and_discover_rest_endpoints(self) -> None:
        settings = Settings(auth_mode="dev", dev_user_id="rest-disc-user")
        app = create_app(database_url=f"sqlite:///{self.db_path}", settings=settings)
        client = TestClient(app)

        ug_seasons = client.get("/api/seasons?application_level=undergraduate")
        self.assertEqual(ug_seasons.status_code, 200)
        self.assertEqual(ug_seasons.json()["application_level"], "undergraduate")
        self.assertEqual(ug_seasons.json()["recommended_next_term"], "Fall 2027")

        grad_seasons = client.get("/api/seasons?application_level=graduate")
        self.assertEqual(grad_seasons.status_code, 200)
        self.assertEqual(grad_seasons.json()["application_level"], "graduate")

        bad_seasons = client.get("/api/seasons?application_level=postdoc")
        self.assertEqual(bad_seasons.status_code, 400)

        disc = client.post(
            "/api/discover",
            json={
                "mode": "all",
                "application_level": "graduate",
                "query": "Purdue University",
                "major_or_topic": "AI",
                "university_for_professors": "Purdue University",
                "limit": 3,
            },
        )
        self.assertEqual(disc.status_code, 200)
        body = disc.json()
        self.assertEqual(body["ui_tab"], "discover")
        self.assertEqual(len(body["universities_found"]), 1)
        self.assertEqual(len(body["professors_found"]), 1)

        # In oauth mode, both endpoints must reject unauthenticated calls with 401
        oauth_app = create_app(
            database_url=f"sqlite:///{self.db_path}",
            settings=Settings(auth_mode="oauth", public_base_url="https://mcp.example.test"),
        )
        oauth_client = TestClient(oauth_app, base_url="https://mcp.example.test")
        self.assertEqual(oauth_client.get("/api/seasons").status_code, 401)
        self.assertEqual(oauth_client.post("/api/discover", json={}).status_code, 401)

    def test_idempotent_migration_from_v040_student_profile(self) -> None:
        old_db = Path(self._tmpdir.name) / "legacy_v040.db"
        conn = sqlite3.connect(old_db)
        conn.executescript(
            """
            CREATE TABLE student_profile (
                id TEXT PRIMARY KEY,
                user_id TEXT UNIQUE NOT NULL,
                bachelor_degree TEXT NOT NULL DEFAULT '',
                bachelor_major TEXT NOT NULL DEFAULT '',
                gpa_or_percentage TEXT NOT NULL DEFAULT '',
                research_or_work_experience TEXT NOT NULL DEFAULT '',
                target_us_master_program TEXT NOT NULL DEFAULT '',
                target_term TEXT NOT NULL DEFAULT 'Fall 2027',
                course_type TEXT NOT NULL DEFAULT 'either_unsure',
                application_route TEXT NOT NULL DEFAULT 'auto_recommend',
                recommended_route TEXT NOT NULL DEFAULT '',
                eligible_roles_json TEXT NOT NULL DEFAULT '[]',
                route_guidance TEXT NOT NULL DEFAULT '',
                onboarding_completed INTEGER NOT NULL DEFAULT 0,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            INSERT INTO student_profile
                (id, user_id, bachelor_degree, bachelor_major, gpa_or_percentage,
                 research_or_work_experience, target_us_master_program, target_term,
                 course_type, application_route, recommended_route, eligible_roles_json,
                 route_guidance, onboarding_completed, notes, created_at, updated_at)
            VALUES
                ('prf_old', 'legacy-user', 'B.Tech CS', 'CS', '3.7',
                 '1 year SWE', 'MS Computer Science', 'Fall 2027',
                 'coursework_professional', 'direct_university_rep', 'direct_university_rep',
                 '["Merit Scholarship"]', 'Apply direct.', 1, 'Legacy note',
                 '2026-10-01T00:00:00+00:00', '2026-10-01T00:00:00+00:00');
            """
        )
        conn.commit()
        conn.close()

        # Opening GradVisaStore runs migration automatically
        migrated_store = GradVisaStore(f"sqlite:///{old_db}")
        # Calling init_schema a second time must be completely idempotent
        migrated_store.init_schema()

        profile = migrated_store.get_student_profile("legacy-user")
        assert profile is not None
        self.assertEqual(profile["application_level"], "graduate")
        self.assertEqual(profile["bachelor_degree"], "B.Tech CS")
        self.assertEqual(profile["prior_education"], "B.Tech CS")
        self.assertEqual(profile["target_us_master_program"], "MS Computer Science")
        self.assertEqual(profile["target_us_program"], "MS Computer Science")
        self.assertEqual(profile["intake_season"], "auto")
        self.assertEqual(profile["undergrad_doc_readiness"], {})
        self.assertEqual(profile["notes"], "Legacy note")

        # Updating the migrated row with v0.5.0 fields succeeds cleanly
        updated = migrated_store.upsert_student_profile(
            "legacy-user",
            StudentProfileUpsert(
                application_level="graduate",
                prior_education="B.Tech CS",
                test_scores_summary="GRE 325, TOEFL 108",
                target_us_program="MS Artificial Intelligence",
                intake_season="spring",
                target_term="auto",
                course_type="thesis_research",
                application_route="auto_recommend",
            ),
        )
        self.assertEqual(updated["target_term"], "Spring 2028")
        self.assertEqual(updated["test_scores_summary"], "GRE 325, TOEFL 108")
        self.assertEqual(updated["recommended_route"], "professor_ra_ta_ga")


if __name__ == "__main__":
    unittest.main()
