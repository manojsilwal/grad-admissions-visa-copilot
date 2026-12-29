"""Unit tests for GradVisaStore, MCP tools, tenant isolation, and JSON snapshot round-trip."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from app.db import GradVisaStore
from app.mcp_server import handle_mcp_message
from app.tools import TOOL_DEFINITIONS, dispatch_tool


class TestGradVisaMCPStore(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        db_path = Path(self._tmpdir.name) / "test.db"
        self.store = GradVisaStore(f"sqlite:///{db_path}")
        self.user_a = "tenant-alice"
        self.user_b = "tenant-bob"

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def test_full_crud_lifecycle_and_activity_history(self) -> None:
        # 1. Create & update university
        uni = dispatch_tool(
            self.store,
            self.user_a,
            "university_upsert",
            {
                "name": "Example State University",
                "program": "MS Computer Science",
                "phase": "prep",
                "status": "drafting_sop",
                "priority_deadline": "2026-12-15",
            },
        )
        self.assertEqual(uni["name"], "Example State University")
        uni_id = uni["id"]

        uni_updated = dispatch_tool(
            self.store,
            self.user_a,
            "university_upsert",
            {
                "id": uni_id,
                "name": "Example State University",
                "program": "MS Computer Science",
                "phase": "outreach",
                "status": "faculty_outreach",
                "priority_deadline": "2026-12-15",
            },
        )
        self.assertEqual(uni_updated["phase"], "outreach")
        unis = dispatch_tool(self.store, self.user_a, "university_list", {"phase": "outreach"})
        self.assertEqual(len(unis["universities"]), 1)

        # 2. Draft create -> approve (never sent) -> edit resets approval
        draft = dispatch_tool(
            self.store,
            self.user_a,
            "draft_create",
            {
                "university_id": uni_id,
                "recipient_name": "Prof. Example",
                "subject": "Prospective MS Student Inquiry",
                "body": "Hello Professor, I am interested in your systems lab.",
                "attachment_reminder": "Attach CV PDF",
            },
        )
        self.assertEqual(draft["status"], "draft")
        draft_id = draft["id"]

        approved = dispatch_tool(
            self.store,
            self.user_a,
            "draft_approve",
            {"id": draft_id, "reviewer_note": "Looks concise and specific."},
        )
        self.assertEqual(approved["status"], "approved")
        self.assertFalse(approved["sent"])
        self.assertIn("never sends external emails silently", approved["gate_notice"])

        edited = dispatch_tool(
            self.store,
            self.user_a,
            "draft_edit",
            {"id": draft_id, "subject": "Prospective Fall 2027 MS Inquiry"},
        )
        self.assertEqual(edited["status"], "draft")
        self.assertIsNone(edited["approved_at"])

        # 3. Documents
        doc = dispatch_tool(
            self.store,
            self.user_a,
            "document_update",
            {
                "title": "Academic CV",
                "bucket": "admissions",
                "status": "ready",
                "university_id": uni_id,
            },
        )
        self.assertEqual(doc["status"], "ready")
        docs = dispatch_tool(self.store, self.user_a, "document_list", {"bucket": "admissions"})
        self.assertEqual(len(docs["documents"]), 1)

        # 4. Replies
        reply = dispatch_tool(
            self.store,
            self.user_a,
            "reply_log",
            {
                "university_id": uni_id,
                "sender_name": "Prof. Example",
                "sentiment": "positive",
                "summary": "Encouraged applying before priority deadline.",
                "next_step": "Submit portal application and send follow-up note.",
            },
        )
        self.assertEqual(reply["sentiment"], "positive")
        replies = dispatch_tool(self.store, self.user_a, "reply_list", {"university_id": uni_id})
        self.assertEqual(len(replies["replies"]), 1)

        # 5. Tasks
        task = dispatch_tool(
            self.store,
            self.user_a,
            "task_upsert",
            {
                "title": "Follow up with Prof. Example",
                "university_id": uni_id,
                "phase": "outreach",
                "due_date": "2027-01-10",
                "priority": "high",
                "status": "open",
            },
        )
        self.assertEqual(task["priority"], "high")
        tasks = dispatch_tool(self.store, self.user_a, "task_list", {"status": "open"})
        self.assertEqual(len(tasks["tasks"]), 1)

        # 6. Visa mock question & answer save
        q = dispatch_tool(
            self.store,
            self.user_a,
            "visa_mock_question",
            {"category": "funding", "seed": 42},
        )
        self.assertEqual(q["category"], "funding")
        self.assertTrue(q["question"])

        saved_qa = dispatch_tool(
            self.store,
            self.user_a,
            "visa_answer_save",
            {
                "category": "funding",
                "question": q["question"],
                "user_answer": "My family savings and merit scholarship cover tuition and living.",
                "refined_answer": "A merit scholarship covers 50% of tuition and family savings cover the balance.",
                "critique": "Good clarity; add exact annual amount matching I-20.",
                "readiness_score": 4,
            },
        )
        self.assertEqual(saved_qa["readiness_score"], 4)

        # 7. Dashboard overview & automatic activity_history
        overview = dispatch_tool(self.store, self.user_a, "dashboard_get_overview", {})
        self.assertEqual(overview["totals"]["universities"], 1)
        self.assertEqual(overview["totals"]["drafts_awaiting_approval"], 1)
        self.assertEqual(overview["totals"]["incoming_replies"], 1)
        self.assertEqual(overview["totals"]["open_tasks"], 1)
        self.assertEqual(overview["totals"]["visa_avg_readiness"], 4.0)

        history = dispatch_tool(self.store, self.user_a, "history_list", {"limit": 50})
        actions = [h["action"] for h in history["history"]]
        self.assertIn("approved", actions)
        self.assertIn("edited", actions)
        self.assertIn("logged", actions)
        self.assertGreaterEqual(len(history["history"]), 8)

    def test_tenant_isolation_between_users(self) -> None:
        uni_a = dispatch_tool(
            self.store,
            self.user_a,
            "university_upsert",
            {"name": "Alice University", "program": "MS AI", "phase": "prep"},
        )
        draft_a = dispatch_tool(
            self.store,
            self.user_a,
            "draft_create",
            {
                "university_id": uni_a["id"],
                "recipient_name": "Prof. Secret",
                "subject": "Alice Draft",
                "body": "Private body for Alice only.",
            },
        )
        dispatch_tool(
            self.store,
            self.user_a,
            "document_update",
            {"title": "Alice SOP", "bucket": "admissions", "status": "ready"},
        )
        dispatch_tool(
            self.store,
            self.user_a,
            "reply_log",
            {"sender_name": "Prof. Secret", "summary": "Alice-only reply"},
        )
        dispatch_tool(
            self.store,
            self.user_a,
            "task_upsert",
            {"title": "Alice-only task", "status": "open"},
        )

        # User B sees zero of User A's records.
        self.assertEqual(dispatch_tool(self.store, self.user_b, "university_list", {})["universities"], [])
        self.assertEqual(dispatch_tool(self.store, self.user_b, "document_list", {})["documents"], [])
        self.assertEqual(dispatch_tool(self.store, self.user_b, "reply_list", {})["replies"], [])
        self.assertEqual(dispatch_tool(self.store, self.user_b, "task_list", {})["tasks"], [])
        self.assertEqual(dispatch_tool(self.store, self.user_b, "history_list", {})["history"], [])

        # User B cannot edit or approve User A's draft.
        with self.assertRaises(KeyError):
            dispatch_tool(self.store, self.user_b, "draft_edit", {"id": draft_a["id"], "subject": "Hijacked"})
        with self.assertRaises(KeyError):
            dispatch_tool(self.store, self.user_b, "draft_approve", {"id": draft_a["id"]})

        # User B cannot overwrite User A's row via snapshot import ID collision.
        snapshot_a = self.store.export_state(self.user_a)
        tampered = json.loads(json.dumps(snapshot_a))
        tampered["tables"]["universities"][0]["name"] = "Overwritten By Bob"
        self.store.import_state(self.user_b, tampered, replace=False)
        alice_unis = dispatch_tool(self.store, self.user_a, "university_list", {})["universities"]
        self.assertEqual(alice_unis[0]["name"], "Alice University")

    def test_json_export_import_round_trip(self) -> None:
        dispatch_tool(
            self.store,
            self.user_a,
            "university_upsert",
            {"name": "Roundtrip Tech", "program": "PhD Data Science", "phase": "decision"},
        )
        dispatch_tool(
            self.store,
            self.user_a,
            "task_upsert",
            {"title": "Compare funding offers", "priority": "high", "status": "open"},
        )
        exported = self.store.export_state(self.user_a)
        # Validate pure JSON serializability.
        encoded = json.dumps(exported)
        decoded = json.loads(encoded)

        # Import into a brand-new database under a different user_id.
        new_db_path = Path(self._tmpdir.name) / "restored.db"
        restored_store = GradVisaStore(f"sqlite:///{new_db_path}")
        res = restored_store.import_state("restored-user", decoded, replace=True)
        self.assertEqual(res["imported_counts"]["universities"], 1)
        self.assertEqual(res["imported_counts"]["future_tasks"], 1)

        re_exported = restored_store.export_state("restored-user")
        self.assertEqual(len(re_exported["tables"]["universities"]), 1)
        self.assertEqual(re_exported["tables"]["universities"][0]["user_id"], "restored-user")
        self.assertEqual(re_exported["tables"]["universities"][0]["name"], "Roundtrip Tech")

    def test_mcp_jsonrpc_protocol(self) -> None:
        init_res = handle_mcp_message(
            self.store,
            self.user_a,
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}},
        )
        assert init_res is not None
        self.assertEqual(init_res["result"]["protocolVersion"], "2025-03-26")

        notif = handle_mcp_message(
            self.store,
            self.user_a,
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
        )
        self.assertIsNone(notif)

        list_res = handle_mcp_message(
            self.store,
            self.user_a,
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        assert list_res is not None
        names = [t["name"] for t in list_res["result"]["tools"]]
        self.assertEqual(len(names), len(TOOL_DEFINITIONS))
        self.assertEqual(len(names), 5)
        self.assertEqual(
            names,
            [
                "open_copilot_dashboard",
                "manage_applications",
                "manage_communications",
                "practice_visa_interview",
                "discover_universities_and_faculty",
            ],
        )

        call_res = handle_mcp_message(
            self.store,
            self.user_a,
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "dashboard_get_overview", "arguments": {}},
            },
        )
        assert call_res is not None
        self.assertFalse(call_res["result"]["isError"])
        self.assertEqual(call_res["result"]["structuredContent"]["user_id"], self.user_a)

        bad_res = handle_mcp_message(
            self.store,
            self.user_a,
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "does_not_exist", "arguments": {}},
            },
        )
        assert bad_res is not None
        self.assertEqual(bad_res["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
