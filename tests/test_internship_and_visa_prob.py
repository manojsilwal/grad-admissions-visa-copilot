"""Tests for v0.8.0 J-1 internship flow, visa probability & affordability estimator, and APIs."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.db import GradVisaStore
from app.main import create_app
from app.requirements import (
    build_core_documents,
    build_university_documents,
    classify_subject,
)
from app.tools import dispatch_tool, summarize_tool_output
from app.visa_probability import compute_visa_probability


class TestInternshipAndVisaProbability(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "v080_test.db"
        self.store = GradVisaStore(f"sqlite:///{self.db_path}")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_hospitality_classification_and_j1_core_and_host_docs(self) -> None:
        subj = classify_subject("Hotel & Hospitality J-1 Internship", "Hotel Management", "internship")
        self.assertEqual(subj["key"], "hospitality_hotel")
        self.assertEqual(subj["label"], "Hospitality & Hotel Management")
        self.assertEqual(subj["test_type"], "English Oral / IELTS")

        # Also classify grad hospitality cleanly as GRE
        grad_subj = classify_subject("MS Hospitality Management", "", "graduate")
        self.assertEqual(grad_subj["key"], "hospitality_hotel")
        self.assertEqual(grad_subj["test_type"], "GRE")

        # Food & beverage routes to hospitality rather than food science
        fb_subj = classify_subject("Food & Beverage Management Intern", "", "internship")
        self.assertEqual(fb_subj["key"], "hospitality_hotel")

        core = build_core_documents("internship", "Hotel & Hospitality J-1 Internship", "Hotel Management")
        adm = [d for d in core if d["bucket"] == "admissions"]
        visa = [d for d in core if d["bucket"] == "visa"]
        self.assertEqual(len(adm), 6)
        self.assertEqual(len(visa), 8)
        titles = {d["title"] for d in core}
        self.assertIn("Enrollment Verification & NOC (Pre-Graduation)", titles)
        self.assertIn("Form DS-7002 (Training/Internship Placement Plan)", titles)
        self.assertIn("Form DS-2019 (Issued by J-1 Sponsor)", titles)
        self.assertIn("J-1 SEVIS I-901 Fee Receipt ($220)", titles)
        self.assertIn("Home Ties & Return-to-Complete-Degree Proof", titles)

        marriott = {d["category"]: d for d in build_university_documents("Marriott International", "F&B Internship", "internship")}
        hrc = {d["category"]: d for d in build_university_documents("HRC International", "Hotel Management", "internship")}
        custom = {d["category"]: d for d in build_university_documents("Boutique Resort Group", "Front Office Intern", "internship")}
        self.assertEqual(len(marriott), 4)
        self.assertEqual(len(hrc), 4)
        self.assertEqual(len(custom), 4)
        self.assertIn("HRC International", marriott["visa"]["notes"])
        self.assertIn("Self-Arranged", hrc["visa"]["notes"])

    def test_j1_onboarding_seed_drafts_tasks_and_visa_qas(self) -> None:
        res = dispatch_tool(
            self.store,
            "bhm-student",
            "manage_applications",
            {
                "profile": {
                    "application_level": "internship",
                    "prior_education": "Bachelor in Hotel Management (Final Year)",
                    "bachelor_major": "Hospitality & Tourism",
                    "gpa_or_percentage": "3.6 / 4.0",
                    "test_scores_summary": "IELTS 6.5, Oral English confident",
                    "target_us_program": "Hotel Management J-1 Internship (F&B / Front Office)",
                    "course_type": "j1_internship",
                    "application_route": "auto_recommend",
                    "funding_source": "paid_stipend",
                    "annual_budget_usd": 4500,
                    "expected_stipend_monthly_usd": 2100,
                    "internship_duration_months": 12,
                    "housing_provided": "included",
                    "home_ties_summary": "Enrolled final-year BHM student returning with NOC to graduate and join hotel chain back home.",
                },
                "force_reset_quickstart": True,
            },
        )
        prof = res["student_profile"]
        self.assertEqual(prof["application_level"], "internship")
        self.assertEqual(prof["recommended_route"], "direct_host_plus_sponsor")
        self.assertEqual(prof["application_route"], "direct_host_plus_sponsor")
        self.assertIn("1,200", prof["route_guidance"])
        self.assertEqual(prof["housing_provided"], "included")
        self.assertEqual(prof["expected_stipend_monthly_usd"], 2100)
        self.assertEqual(prof["internship_duration_months"], 12)
        self.assertEqual(prof["annual_budget_usd"], 4500)
        self.assertEqual(prof["funding_source"], "paid_stipend")
        self.assertIn("NOC", prof["home_ties_summary"])

        ws = res["workspace"]
        self.assertEqual(len(ws["tables"]["universities"]), 8)
        self.assertEqual(len(ws["tables"]["email_drafts"]), 3)
        self.assertEqual(len(ws["tables"]["future_tasks"]), 5)
        self.assertEqual(len(ws["tables"]["incoming_replies"]), 1)
        self.assertEqual(len(ws["tables"]["visa_qa_sessions"]), 3)

        draft_subjects = " | ".join(d["subject"] for d in ws["tables"]["email_drafts"])
        self.assertIn("DS-7002", draft_subjects)
        self.assertIn("Fee Comparison", draft_subjects)
        self.assertIn("NOC", draft_subjects)

        vp = ws["visa_probability"]
        self.assertEqual(vp["visa_type"], "J-1 Intern")
        self.assertGreaterEqual(vp["probability_pct"], 15)
        self.assertLessEqual(vp["probability_pct"], 92)
        self.assertEqual(vp["financial_breakdown"]["affordability_verdict"], "Self-Sustaining")

        # Dashboard summary mentions visa estimate cleanly
        dash = dispatch_tool(self.store, "bhm-student", "open_copilot_dashboard", {})
        summary = summarize_tool_output("open_copilot_dashboard", dash)
        assert summary is not None
        self.assertIn("Visa estimate:", summary)
        self.assertIn("J-1 Intern", summary)

    def test_internship_affordability_self_sustaining_vs_too_expensive(self) -> None:
        base_ws = {
            "student_profile": {
                "application_level": "internship",
                "prior_education": "BHM Final Year",
                "target_us_program": "Hotel Management Internship",
                "gpa_or_percentage": "3.5/4.0",
                "test_scores_summary": "IELTS 6.5",
                "home_ties_summary": "Returning to complete final semester and graduate with NOC.",
            },
            "tables": {
                "universities": [{"name": "Marriott International"}],
                "documents": [{"status": "ready"}] * 6,
                "visa_qa_sessions": [{"readiness_score": 4}] * 3,
            },
        }
        good = compute_visa_probability(
            base_ws,
            overrides={
                "application_route": "direct_host_plus_sponsor",
                "expected_stipend_monthly_usd": 2200,
                "housing_provided": "included",
                "internship_duration_months": 12,
                "annual_budget_usd": 5000,
            },
        )
        bad = compute_visa_probability(
            base_ws,
            overrides={
                "application_route": "j1_sponsor_placement",
                "expected_stipend_monthly_usd": 600,
                "housing_provided": "self_paid",
                "internship_duration_months": 12,
                "annual_budget_usd": 1500,
            },
        )
        self.assertEqual(good["financial_breakdown"]["affordability_verdict"], "Self-Sustaining")
        self.assertEqual(bad["financial_breakdown"]["affordability_verdict"], "Too Expensive — Seek Paid + Housing Host")
        self.assertGreater(bad["financial_breakdown"]["upfront_cost_usd"], good["financial_breakdown"]["upfront_cost_usd"])
        # Financials, Document Readiness, Home Ties & Mock Practice are NOT factored into the visa approval probability score
        self.assertEqual(good["probability_pct"], bad["probability_pct"])
        self.assertEqual(
            {f["key"] for f in good["factors"]},
            {"academic_fit", "institution_strength", "test_english"},
        )
        self.assertEqual(
            [f["max_score"] for f in good["factors"]],
            [40, 30, 30],
        )
        self.assertEqual(sum(f["max_score"] for f in good["factors"]), 100)
        docs_low = compute_visa_probability(base_ws, overrides={"docs_ready_pct": 0})
        docs_high = compute_visa_probability(base_ws, overrides={"docs_ready_pct": 100})
        self.assertEqual(docs_low["probability_pct"], docs_high["probability_pct"])
        ht_none = compute_visa_probability(base_ws, overrides={"home_ties_summary": "", "visa_qa_sessions": 0})
        ht_done = compute_visa_probability(
            base_ws,
            overrides={
                "home_ties_summary": "Returning with NOC to complete my final semester and graduate.",
                "visa_qa_sessions": 3,
                "visa_avg_readiness": 4.5,
            },
        )
        self.assertEqual(ht_none["probability_pct"], ht_done["probability_pct"])
        self.assertEqual(
            [s["key"] for s in ht_none["interview_prep_steps"]],
            ["home_ties", "mock_practice", "story_review"],
        )
        self.assertEqual(ht_none["interview_prep_steps"][0]["status"], "pending")
        self.assertEqual(ht_none["interview_prep_steps"][1]["status"], "pending")
        self.assertEqual(ht_done["interview_prep_steps"][0]["status"], "done")
        self.assertEqual(ht_done["interview_prep_steps"][1]["status"], "done")
        self.assertEqual(ht_done["interview_prep_steps"][2]["status"], "done")

    def test_degree_visa_probability_strong_vs_weak(self) -> None:
        strong_ws = {
            "student_profile": {
                "application_level": "graduate",
                "prior_education": "B.E. Computer Science",
                "gpa_or_percentage": "3.85 / 4.0",
                "test_scores_summary": "IELTS 7.5, GRE 325",
                "target_us_program": "MS Computer Science",
                "funding_source": "assistantship_scholarship",
                "annual_budget_usd": 15000,
                "home_ties_summary": "Returning to home country to lead AI systems at family tech firm.",
            },
            "tables": {
                "universities": [{"name": "Purdue University"}],
                "documents": [{"status": "ready"}] * 10,
                "visa_qa_sessions": [{"readiness_score": 5}, {"readiness_score": 4}, {"readiness_score": 5}],
            },
        }
        weak_ws = {
            "student_profile": {
                "application_level": "graduate",
                "prior_education": "B.Sc.",
                "gpa_or_percentage": "2.4 / 4.0",
                "test_scores_summary": "IELTS 5.5",
                "target_us_program": "MS Computer Science",
                "funding_source": "",
                "annual_budget_usd": 5000,
                "home_ties_summary": "",
            },
            "tables": {
                "universities": [],
                "documents": [{"status": "missing"}] * 10,
                "visa_qa_sessions": [],
            },
        }
        strong = compute_visa_probability(strong_ws)
        weak = compute_visa_probability(weak_ws)
        self.assertEqual(strong["visa_type"], "F-1 Graduate")
        self.assertEqual(strong["band"], "Strong")
        self.assertGreater(strong["probability_pct"], weak["probability_pct"] + 30)
        self.assertEqual(
            {f["key"] for f in strong["factors"]},
            {"academic_fit", "institution_strength", "test_english"},
        )
        self.assertEqual(sum(f["max_score"] for f in strong["factors"]), 100)

    def test_visa_probability_rest_and_non_mutating_simulate(self) -> None:
        dispatch_tool(
            self.store,
            "api-user",
            "manage_applications",
            {
                "profile": {
                    "application_level": "internship",
                    "prior_education": "BHM Year 4",
                    "target_us_program": "Hospitality Internship",
                    "expected_stipend_monthly_usd": 900,
                    "housing_provided": "self_paid",
                    "annual_budget_usd": 2000,
                    "internship_duration_months": 12,
                },
                "force_reset_quickstart": True,
            },
        )
        app = create_app(
            database_url=f"sqlite:///{self.db_path}",
            settings=Settings(auth_mode="dev", dev_user_id="api-user"),
        )
        client = TestClient(app)

        base = client.get("/api/visa-probability")
        self.assertEqual(base.status_code, 200)
        base_json = base.json()
        self.assertEqual(base_json["visa_type"], "J-1 Intern")
        self.assertEqual(
            base_json["financial_breakdown"]["affordability_verdict"],
            "Too Expensive — Seek Paid + Housing Host",
        )

        sim = client.post(
            "/api/visa-probability/simulate",
            json={
                "gpa_or_percentage": "3.9/4.0",
                "test_scores_summary": "IELTS 8.0",
                "expected_stipend_monthly_usd": 2300,
                "housing_provided": "included",
                "annual_budget_usd": 5000,
                "home_ties_summary": "Returning with NOC to complete final semester and graduate.",
            },
        )
        self.assertEqual(sim.status_code, 200)
        sim_json = sim.json()
        self.assertEqual(sim_json["financial_breakdown"]["affordability_verdict"], "Self-Sustaining")
        self.assertGreater(sim_json["probability_pct"], base_json["probability_pct"])
        self.assertEqual(sim_json["interview_prep_steps"][0]["status"], "done")

        # Verify DB was NOT mutated by simulate
        after = client.get("/api/visa-probability").json()
        self.assertEqual(after["probability_pct"], base_json["probability_pct"])
        self.assertEqual(after["financial_breakdown"]["monthly_stipend_usd"], 900)
        prof = self.store.get_student_profile("api-user")
        assert prof is not None
        self.assertEqual(prof["expected_stipend_monthly_usd"], 900)
        self.assertEqual(prof["housing_provided"], "self_paid")

        # GET /api/seasons accepts internship
        seasons = client.get("/api/seasons?application_level=internship")
        self.assertEqual(seasons.status_code, 200)


if __name__ == "__main__":
    unittest.main()
