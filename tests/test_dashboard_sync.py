"""Two-way sync between the web dashboard (REST) and Gemini (MCP /mcp)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


class TestDashboardSync(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        db = Path(self._tmp.name) / "sync.db"
        self.app = create_app(
            database_url=f"sqlite:///{db}",
            settings=Settings(auth_mode="dev", dev_user_id="sync-user", auto_seed_quickstart=False),
        )
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _mcp(self, name: str, args: dict) -> dict:
        res = self.client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}},
        )
        self.assertEqual(res.status_code, 200)
        return res.json()["result"]

    def test_web_preferences_are_prefilled_for_gemini_and_back(self) -> None:
        # Fresh account: Gemini is told to ask (and where the web setup lives).
        first = self._mcp("open_copilot_dashboard", {})
        self.assertTrue(first["structuredContent"]["onboarding_required"])
        self.assertIn("web dashboard", first["content"][0]["text"])

        # User fills setup on the WEB dashboard.
        put = self.client.put(
            "/api/profile?reseed_quickstart=true",
            json={
                "application_level": "undergraduate",
                "prior_education": "+2 Science",
                "target_us_program": "B.S. Computer Science",
                "intake_season": "fall",
                "undergrad_doc_readiness": {"high_school_transcripts": "ready", "valid_passport": "missing"},
            },
        )
        self.assertEqual(put.status_code, 200, put.text)

        # Gemini now sees the saved preferences and is told NOT to re-ask.
        second = self._mcp("open_copilot_dashboard", {})
        sc = second["structuredContent"]
        self.assertFalse(sc["onboarding_required"])
        self.assertEqual(sc["student_profile"]["target_us_program"], "B.S. Computer Science")
        text = second["content"][0]["text"]
        self.assertIn("do NOT re-ask", text)
        self.assertIn("B.S. Computer Science", text)
        self.assertIn("high_school_transcripts=ready", text)

        # Gemini changes something; the web workspace reflects it and tags the source.
        self._mcp(
            "manage_applications",
            {"tasks": [{"title": "Book SAT date", "priority": "high"}]},
        )
        ws = self.client.get("/api/workspace").json()
        self.assertEqual(ws["sync"]["last_change"]["source"], "gemini")
        self.assertTrue(any(t["title"] == "Book SAT date" for t in ws["workspace"]["tables"]["future_tasks"]))
        version_after_gemini = ws["sync"]["version"]

        # A web action (generic tool endpoint) changes the version and is tagged "web".
        task = next(t for t in ws["workspace"]["tables"]["future_tasks"] if t["title"] == "Book SAT date")
        done = self.client.post(
            "/api/tool/manage_applications",
            json={"tasks": [{"id": task["id"], "title": task["title"], "status": "done", "priority": "high"}]},
        )
        self.assertEqual(done.status_code, 200, done.text)
        ws2 = self.client.get("/api/workspace").json()
        self.assertNotEqual(ws2["sync"]["version"], version_after_gemini)
        self.assertEqual(ws2["sync"]["last_change"]["source"], "web")

    def test_tool_endpoint_is_whitelisted_and_validates(self) -> None:
        self.assertEqual(self.client.post("/api/tool/not_a_tool", json={}).status_code, 404)
        self.assertEqual(self.client.post("/api/tool/dashboard_get_overview", json={}).status_code, 404)
        bad = self.client.post("/api/tool/manage_applications", json={"tasks": [{"priority": "high"}]})
        self.assertEqual(bad.status_code, 422)

    def test_dashboard_page_is_self_contained(self) -> None:
        html = self.client.get("/").text
        self.assertIn("Grad &amp; Visa Copilot", html)
        self.assertNotIn('src="http', html)
        self.assertNotIn('href="http', html)


if __name__ == "__main__":
    unittest.main()
