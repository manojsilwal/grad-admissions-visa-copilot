"""Unit tests for subject-driven & per-university dynamic document requirements."""

from __future__ import annotations

import sqlite3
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
from app.tools import dispatch_tool


class TestDynamicDocumentRequirements(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "req.db"
        self.store = GradVisaStore(f"sqlite:///{self.db_path}")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_subject_classification_and_core_document_differentiation(self) -> None:
        self.assertEqual(classify_subject("MS Computer Science")["key"], "cs_ai_data")
        self.assertEqual(classify_subject("MBA")["key"], "business_mba")
        self.assertEqual(classify_subject("MBA")["test_type"], "GMAT/GRE")
        self.assertEqual(classify_subject("M.Arch Architecture")["key"], "design_arch_arts")
        self.assertEqual(classify_subject("MPH Public Health")["key"], "health_bio_nursing")
        self.assertEqual(classify_subject("LL.M. Law")["key"], "humanities_law_policy")
        self.assertEqual(classify_subject("B.S. Computer Science", level="undergraduate")["test_type"], "SAT/ACT")

        cs_titles = {d["title"] for d in build_core_documents("graduate", "MS Computer Science")}
        mba_titles = {d["title"] for d in build_core_documents("graduate", "MBA")}
        arch_docs = build_core_documents("graduate", "M.Arch Architecture")
        mph_titles = {d["title"] for d in build_core_documents("graduate", "MPH Public Health")}
        llm_titles = {d["title"] for d in build_core_documents("graduate", "LL.M. Law")}

        self.assertTrue(any("GitHub" in t for t in cs_titles))
        self.assertFalse(any("GitHub" in t for t in mba_titles))
        self.assertTrue(any("Professional Resume" in t for t in mba_titles))
        self.assertTrue(any("GMAT" in t for t in mba_titles))

        arch_portfolio = next(d for d in arch_docs if "Portfolio" in d["title"])
        self.assertEqual(arch_portfolio["requirement_level"], "required")

        self.assertTrue(any("WES" in t for t in mph_titles))
        self.assertTrue(any("Writing Sample" in t for t in llm_titles))

    def test_food_technology_classification_and_tailored_docs(self) -> None:
        subj = classify_subject("MS Food Science & Technology", "Food Processing & Preservation", "graduate")
        self.assertEqual(subj["key"], "food_agri_bio")
        self.assertEqual(subj["label"], "Food Science, Agriculture & Life Sciences")
        self.assertEqual(subj["test_type"], "GRE")

        core_titles = {d["title"] for d in build_core_documents("graduate", "MS Food Science & Technology")}
        self.assertIn("Academic CV (Research & Lab Format)", core_titles)
        self.assertIn("Lab / Food Processing Research Summary", core_titles)
        self.assertFalse(any("GitHub" in t for t in core_titles))

        purdue = {d["category"]: d for d in build_university_documents("Purdue University", "MS Food Science & Technology", "graduate")}
        uga = {d["category"]: d for d in build_university_documents("University of Georgia (UGA)", "MS Food Science & Technology", "graduate")}
        asu = {d["category"]: d for d in build_university_documents("Arizona State University (ASU)", "MS Food Science & Technology", "graduate")}
        self.assertEqual(purdue["testing"]["requirement_level"], "not_required")
        self.assertEqual(uga["testing"]["requirement_level"], "required")
        self.assertEqual(asu["financial"]["requirement_level"], "required")
        self.assertIn("Chem / Microbio", purdue["academic"]["title"])

    def test_university_differentiation_same_subject_grad_and_undergrad(self) -> None:
        purdue = {d["category"]: d for d in build_university_documents("Purdue University", "MS Computer Science", "graduate")}
        uga = {d["category"]: d for d in build_university_documents("University of Georgia (UGA)", "MS Computer Science", "graduate")}
        asu = {d["category"]: d for d in build_university_documents("Arizona State University (ASU)", "MS Computer Science", "graduate")}
        uiuc = {d["category"]: d for d in build_university_documents("University of Illinois Urbana-Champaign (UIUC)", "MS Computer Science", "graduate")}

        # GRE differs across schools for the exact same subject
        self.assertEqual(purdue["testing"]["requirement_level"], "not_required")
        self.assertEqual(purdue["testing"]["status"], "ready")
        self.assertEqual(uga["testing"]["requirement_level"], "required")
        self.assertEqual(uiuc["testing"]["requirement_level"], "optional")
        self.assertEqual(asu["testing"]["requirement_level"], "conditional")

        # Financial proof timing differs across schools
        self.assertEqual(purdue["financial"]["requirement_level"], "conditional")
        self.assertEqual(asu["financial"]["requirement_level"], "required")
        self.assertIn("Upfront", asu["financial"]["title"])

        # English nuances differ across schools
        self.assertIn("Duolingo", asu["english"]["notes"])
        self.assertIn("7.5", uiuc["english"]["notes"])

        # Undergrad SAT/ACT differs across schools
        ug_purdue = {d["category"]: d for d in build_university_documents("Purdue University", "B.S. Computer Science", "undergraduate")}
        ug_asu = {d["category"]: d for d in build_university_documents("Arizona State University (ASU)", "B.S. Computer Science", "undergraduate")}
        self.assertEqual(ug_purdue["testing"]["requirement_level"], "required")
        self.assertEqual(ug_asu["testing"]["requirement_level"], "optional")

    def test_auto_generation_idempotent_sync_and_tenant_isolation(self) -> None:
        # Alice = MBA, Bob = M.Arch
        alice_res = dispatch_tool(
            self.store,
            "alice",
            "manage_applications",
            {
                "profile": {
                    "application_level": "graduate",
                    "prior_education": "BBA Finance",
                    "target_us_program": "MBA",
                    "course_type": "coursework_professional",
                },
                "force_reset_quickstart": True,
                "universities": [
                    {"name": "Custom State University", "program": "MBA", "phase": "prep"}
                ],
            },
        )
        bob_res = dispatch_tool(
            self.store,
            "bob",
            "manage_applications",
            {
                "profile": {
                    "application_level": "graduate",
                    "prior_education": "B.Arch",
                    "target_us_program": "M.Arch Architecture",
                    "course_type": "thesis_research",
                },
                "force_reset_quickstart": True,
            },
        )

        # Subject profiles and core checklists are completely tailored & isolated
        self.assertEqual(alice_res["workspace"]["subject_profile"]["key"], "business_mba")
        self.assertEqual(bob_res["workspace"]["subject_profile"]["key"], "design_arch_arts")

        alice_docs = alice_res["workspace"]["tables"]["documents"]
        bob_docs = bob_res["workspace"]["tables"]["documents"]
        self.assertTrue(any("GMAT / GRE" in d["title"] for d in alice_docs))
        self.assertFalse(any("Portfolio" in d["title"] for d in alice_docs))
        self.assertTrue(any("Portfolio" in d["title"] for d in bob_docs))
        self.assertFalse(any("GMAT / GRE" in d["title"] for d in bob_docs))

        # Newly added unknown university got 4 auto-generated docs
        custom_uni = next(u for u in alice_res["workspace"]["tables"]["universities"] if u["name"] == "Custom State University")
        custom_docs = [d for d in alice_docs if d["university_id"] == custom_uni["id"]]
        self.assertEqual(len(custom_docs), 4)
        self.assertTrue(any("GMAT / GRE" in d["title"] for d in custom_docs))

        # Calling sync-requirements REST endpoint again is idempotent (0 duplicates)
        app = create_app(
            database_url=f"sqlite:///{self.db_path}",
            settings=Settings(auth_mode="dev", dev_user_id="alice"),
        )
        client = TestClient(app)
        s1 = client.post("/api/documents/sync-requirements")
        self.assertEqual(s1.status_code, 200)
        self.assertEqual(s1.json()["sync_result"]["documents_created"], 0)

        # Deleting Alice's per-uni docs manually and calling sync regenerates them cleanly
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM documents WHERE user_id = ? AND university_id = ?", ("alice", custom_uni["id"]))
            conn.commit()
        s2 = client.post("/api/documents/sync-requirements")
        self.assertEqual(s2.status_code, 200)
        self.assertEqual(s2.json()["sync_result"]["documents_created"], 4)

    def test_idempotent_migration_from_legacy_documents_schema(self) -> None:
        legacy_db = Path(self._tmp.name) / "legacy_docs.db"
        with sqlite3.connect(legacy_db) as conn:
            conn.execute(
                """
                CREATE TABLE documents (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    university_id TEXT,
                    title TEXT NOT NULL,
                    bucket TEXT NOT NULL DEFAULT 'admissions',
                    status TEXT NOT NULL DEFAULT 'missing',
                    file_ref TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                INSERT INTO documents
                    (id, user_id, university_id, title, bucket, status, file_ref, notes, created_at, updated_at)
                VALUES ('doc_old', 'u1', NULL, 'Old CV', 'admissions', 'ready', '', '', '2026-01-01', '2026-01-01')
                """
            )
            conn.commit()

        migrated_store = GradVisaStore(f"sqlite:///{legacy_db}")
        docs = migrated_store.list_documents("u1")
        self.assertEqual(len(docs), 1)
        self.assertEqual(docs[0]["title"], "Old CV")
        self.assertEqual(docs[0]["requirement_level"], "required")
        self.assertEqual(docs[0]["category"], "general")


if __name__ == "__main__":
    unittest.main()
