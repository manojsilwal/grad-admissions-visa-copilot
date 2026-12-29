"""Tests for MCP Apps ui:// resource, 4 grouped tools, and Fall 2027 Quickstart Defaults."""

from __future__ import annotations

import base64
import hashlib
import re
import secrets
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.db import GradVisaStore
from app.main import create_app
from app.mcp_server import handle_mcp_message
from app.oauth import reset_rate_limiter
from app.tools import MCP_APP_MIME, MCP_APP_URI, dispatch_tool


def _pkce_pair() -> tuple[str, str]:
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest())
        .rstrip(b"=")
        .decode("ascii")
    )
    return verifier, challenge


class TestMCPAppAndQuickstart(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "app_test.db"
        self.store = GradVisaStore(f"sqlite:///{self.db_path}")
        self.user_a = "usr-alice"
        self.user_b = "usr-bob"

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def test_initialize_capabilities_and_ui_resource(self) -> None:
        init_res = handle_mcp_message(
            self.store,
            self.user_a,
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}},
        )
        assert init_res is not None
        caps = init_res["result"]["capabilities"]
        self.assertIn("resources", caps)
        self.assertEqual(
            caps["extensions"]["io.modelcontextprotocol/ui"]["mimeTypes"],
            [MCP_APP_MIME],
        )

        rlist = handle_mcp_message(
            self.store,
            self.user_a,
            {"jsonrpc": "2.0", "id": 2, "method": "resources/list"},
        )
        assert rlist is not None
        resources = rlist["result"]["resources"]
        self.assertEqual(len(resources), 1)
        self.assertEqual(resources[0]["uri"], MCP_APP_URI)
        self.assertEqual(resources[0]["mimeType"], MCP_APP_MIME)

        rread = handle_mcp_message(
            self.store,
            self.user_a,
            {"jsonrpc": "2.0", "id": 3, "method": "resources/read", "params": {"uri": MCP_APP_URI}},
        )
        assert rread is not None
        content = rread["result"]["contents"][0]
        self.assertEqual(content["uri"], MCP_APP_URI)
        self.assertEqual(content["mimeType"], MCP_APP_MIME)
        html_text = content["text"]
        self.assertGreater(len(html_text), 1000)
        self.assertLess(len(html_text.encode("utf-8")), 1_048_576)
        self.assertNotIn("<script src=", html_text.lower())
        self.assertNotIn("<link rel=\"stylesheet\" href=", html_text.lower())
        self.assertIn("ui/initialize", html_text)
        self.assertIn("B.Tech Food Technology", html_text)
        self.assertIn("University-specific requirements", html_text)

        # tools/call for grouped UI tools returns SEP-1865 _meta.ui.resourceUri
        tcall = handle_mcp_message(
            self.store,
            self.user_a,
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "open_copilot_dashboard", "arguments": {}}},
        )
        assert tcall is not None
        self.assertEqual(tcall["result"]["_meta"]["ui"]["resourceUri"], MCP_APP_URI)
        self.assertEqual(tcall["result"]["_meta"]["ui/resourceUri"], MCP_APP_URI)

        bad_read = handle_mcp_message(
            self.store,
            self.user_a,
            {"jsonrpc": "2.0", "id": 4, "method": "resources/read", "params": {"uri": "ui://unknown"}},
        )
        assert bad_read is not None
        self.assertEqual(bad_read["error"]["code"], -32602)

    def test_four_grouped_tools_metadata_and_batched_calls(self) -> None:
        tlist = handle_mcp_message(
            self.store,
            self.user_a,
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert tlist is not None
        tools = tlist["result"]["tools"]
        self.assertEqual(len(tools), 5)
        by_name = {t["name"]: t for t in tools}

        for tool in tools:
            self.assertEqual(tool["_meta"]["ui"]["resourceUri"], MCP_APP_URI)
            self.assertEqual(tool["_meta"]["ui/resourceUri"], MCP_APP_URI)
            self.assertIn("annotations", tool)

        self.assertTrue(by_name["open_copilot_dashboard"]["annotations"]["readOnlyHint"])
        self.assertIn("com.google.antigravity/ui", by_name["open_copilot_dashboard"]["_meta"])

        # 1. Batched manage_applications: quickstart + custom uni + doc + task in ONE call
        app_res = dispatch_tool(
            self.store,
            self.user_a,
            "manage_applications",
            {
                "seed_quickstart": True,
                "universities": [{"name": "Custom Tech", "program": "MS AI", "phase": "prep"}],
                "documents": [{"title": "Writing Sample", "bucket": "admissions", "status": "ready"}],
                "tasks": [{"title": "Book IELTS", "phase": "prep", "priority": "high"}],
            },
        )
        self.assertTrue(app_res["quickstart"]["seeded"])
        tables = app_res["workspace"]["tables"]
        self.assertEqual(len(tables["universities"]), 10)  # 9 quickstart + 1 custom
        self.assertEqual(len(tables["email_drafts"]), 3)
        # 13 shared core + (9 quickstart * 4 per-uni) + (1 custom * 4 per-uni) + 1 custom core doc = 54
        core_docs = [d for d in tables["documents"] if not d.get("university_id")]
        uni_docs = [d for d in tables["documents"] if d.get("university_id")]
        self.assertEqual(len(core_docs), 14)
        self.assertEqual(len(uni_docs), 10 * 4)
        self.assertEqual(len(tables["future_tasks"]), 6)  # 5 quickstart + 1 custom
        self.assertEqual(len(tables["incoming_replies"]), 1)
        self.assertEqual(len(tables["visa_qa_sessions"]), 2)

        # Idempotent re-seed does NOT duplicate
        second = dispatch_tool(self.store, self.user_a, "manage_applications", {"seed_quickstart": True})
        self.assertFalse(second["quickstart"]["seeded"])
        self.assertEqual(len(second["workspace"]["tables"]["universities"]), 10)

        # Force reset resets cleanly to exact 9 defaults
        reset = dispatch_tool(
            self.store,
            self.user_a,
            "manage_applications",
            {"force_reset_quickstart": True},
        )
        self.assertTrue(reset["quickstart"]["seeded"])
        self.assertEqual(len(reset["workspace"]["tables"]["universities"]), 9)

        # 2. Batched manage_communications: create + approve + log reply in ONE call
        draft_id = reset["workspace"]["tables"]["email_drafts"][0]["id"]
        comm_res = dispatch_tool(
            self.store,
            self.user_a,
            "manage_communications",
            {
                "create_drafts": [
                    {
                        "recipient_name": "Prof. Test",
                        "subject": "Inquiry",
                        "body": "Hello Professor.",
                    }
                ],
                "edit_drafts": [{"id": draft_id, "subject": "Updated Subject"}],
                "approve_drafts": [{"id": draft_id, "reviewer_note": "Ready"}],
                "log_replies": [
                    {
                        "sender_name": "Prof. Test",
                        "summary": "Positive reply.",
                        "sentiment": "positive",
                    }
                ],
            },
        )
        self.assertEqual(len(comm_res["created_drafts"]), 1)
        self.assertEqual(len(comm_res["edited_drafts"]), 1)
        self.assertFalse(comm_res["approved_drafts"][0]["sent"])
        self.assertEqual(len(comm_res["logged_replies"]), 1)

        # 3. Batched practice_visa_interview: save answer + draw next question
        visa_res = dispatch_tool(
            self.store,
            self.user_a,
            "practice_visa_interview",
            {
                "save_answers": [
                    {
                        "category": "home_ties",
                        "question": "What after graduation?",
                        "user_answer": "Return home to lead ML engineering.",
                        "readiness_score": 5,
                    }
                ],
                "draw_next_question": True,
                "category": "funding",
                "seed": 7,
            },
        )
        self.assertEqual(visa_res["ui_tab"], "visa")
        self.assertEqual(len(visa_res["saved_answers"]), 1)
        self.assertEqual(visa_res["next_question"]["category"], "funding")

        # Tenant isolation: bob still sees empty workspace
        bob_dash = dispatch_tool(self.store, self.user_b, "open_copilot_dashboard", {})
        self.assertEqual(len(bob_dash["workspace"]["tables"]["universities"]), 0)

    def test_auto_seed_quickstart_on_oauth_signup(self) -> None:
        reset_rate_limiter()
        base_url = "https://mcp.example.test"
        settings = Settings(
            auth_mode="oauth",
            public_base_url=base_url,
            allow_dev_user_header=False,
            oauth_allow_signup=True,
            auto_seed_quickstart=True,
        )
        app = create_app(database_url=f"sqlite:///{self.db_path}", settings=settings)
        client = TestClient(app, base_url=base_url)

        redirect = "https://vertexaisearch.cloud.google.com/oauth-redirect"
        reg = client.post(
            "/oauth/register",
            json={"client_name": "AutoSeed Test", "redirect_uris": [redirect]},
        )
        cid = reg.json()["client_id"]
        verifier, challenge = _pkce_pair()
        ag = client.get(
            "/oauth/authorize",
            params={
                "response_type": "code",
                "client_id": cid,
                "redirect_uri": redirect,
                "scope": "mcp:read mcp:write",
                "state": "s1",
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            },
        )
        csrf = re.search(r'name="csrf_token"\s+value="([^"]+)"', ag.text).group(1)
        ap = client.post(
            "/oauth/authorize",
            data={
                "csrf_token": csrf,
                "mode": "signup",
                "decision": "approve",
                "client_id": cid,
                "redirect_uri": redirect,
                "scope": "mcp:read mcp:write",
                "state": "s1",
                "code_challenge": challenge,
                "code_challenge_method": "S256",
                "email": "newstudent@example.edu",
                "password": "Str0ng!Password1",
            },
            follow_redirects=False,
        )
        self.assertEqual(ap.status_code, 302)
        import urllib.parse

        code = urllib.parse.parse_qs(urllib.parse.urlparse(ap.headers["location"]).query)["code"][0]
        tok = client.post(
            "/oauth/token",
            data={
                "grant_type": "authorization_code",
                "client_id": cid,
                "code": code,
                "redirect_uri": redirect,
                "code_verifier": verifier,
            },
        )
        self.assertEqual(tok.status_code, 200)
        headers = {"Authorization": f"Bearer {tok.json()['access_token']}"}
        ov = client.get("/api/dashboard", headers=headers)
        self.assertEqual(ov.status_code, 200)
        self.assertEqual(ov.json()["totals"]["universities"], 9)
        self.assertEqual(ov.json()["totals"]["drafts"], 3)
        self.assertEqual(ov.json()["totals"]["visa_qa_sessions"], 2)

    def test_initial_setup_profile_route_guidance_and_tailored_quickstart(self) -> None:
        # Before profile setup, onboarding_required is True with onboarding_questions
        dash = dispatch_tool(self.store, self.user_a, "open_copilot_dashboard", {})
        self.assertTrue(dash["onboarding_required"])
        self.assertEqual(len(dash["onboarding_questions"]), 5)
        self.assertEqual(len(dash["undergrad_doc_questions"]), 8)

        # Coursework / professional track -> recommends direct_university_rep
        res_direct = dispatch_tool(
            self.store,
            self.user_a,
            "manage_applications",
            {
                "profile": {
                    "bachelor_degree": "BBA",
                    "bachelor_major": "Finance",
                    "target_us_master_program": "MS Business Analytics",
                    "target_term": "Fall 2027",
                    "course_type": "coursework_professional",
                    "application_route": "auto_recommend",
                },
                "force_reset_quickstart": True,
            },
        )
        self.assertFalse(res_direct["onboarding_required"])
        prof_direct = res_direct["student_profile"]
        self.assertEqual(prof_direct["recommended_route"], "direct_university_rep")
        self.assertEqual(prof_direct["application_route"], "direct_university_rep")
        self.assertTrue(any("GA" in r for r in prof_direct["eligible_roles"]))
        # Quickstart schools & draft 1 tailored to MS Business Analytics + direct rep
        unis = res_direct["workspace"]["tables"]["universities"]
        self.assertEqual(len(unis), 9)
        self.assertTrue(all(u["program"] == "MS Business Analytics" for u in unis))
        drafts = res_direct["workspace"]["tables"]["email_drafts"]
        self.assertTrue(any("Representative" in d["recipient_name"] for d in drafts))
        # Profile preserved across force_reset_quickstart
        self.assertIsNotNone(res_direct["workspace"]["student_profile"])

        # Thesis / research track -> recommends professor_ra_ta_ga
        res_res = dispatch_tool(
            self.store,
            self.user_b,
            "manage_applications",
            {
                "profile": {
                    "bachelor_degree": "B.Sc. Computer Science",
                    "research_or_work_experience": "Undergraduate AI research lab and IEEE paper",
                    "target_us_master_program": "MS Artificial Intelligence",
                    "target_term": "Spring 2028",
                    "course_type": "thesis_research",
                    "application_route": "auto_recommend",
                },
                "force_reset_quickstart": True,
            },
        )
        prof_res = res_res["student_profile"]
        self.assertEqual(prof_res["recommended_route"], "professor_ra_ta_ga")
        self.assertTrue(any("RA" in r for r in prof_res["eligible_roles"]))
        self.assertTrue(
            all(u["term"] == "Spring 2028" for u in res_res["workspace"]["tables"]["universities"])
        )
        self.assertTrue(
            any("Faculty" in d["recipient_name"] for d in res_res["workspace"]["tables"]["email_drafts"])
        )

        # REST /api/profile endpoints & tenant isolation + data erasure
        settings = Settings(auth_mode="dev", dev_user_id="rest-user")
        app = create_app(database_url=f"sqlite:///{self.db_path}", settings=settings)
        client = TestClient(app)
        g1 = client.get("/api/profile")
        self.assertEqual(g1.status_code, 200)
        self.assertTrue(g1.json()["onboarding_required"])
        p1 = client.put(
            "/api/profile?reseed_quickstart=true",
            json={
                "bachelor_degree": "B.E. Civil Engineering",
                "target_us_master_program": "MS Structural Engineering",
                "course_type": "either_unsure",
                "application_route": "auto_recommend",
            },
        )
        self.assertEqual(p1.status_code, 200)
        self.assertEqual(p1.json()["profile"]["recommended_route"], "hybrid_both")
        self.assertEqual(p1.json()["overview"]["totals"]["universities"], 9)
        self.client_del = client.delete("/api/account/data")
        self.assertEqual(self.client_del.status_code, 200)
        g2 = client.get("/api/profile")
        self.assertTrue(g2.json()["onboarding_required"])


if __name__ == "__main__":
    unittest.main()
