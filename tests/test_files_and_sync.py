"""Unit tests for per-user file uploads, text extraction, tenant isolation, and Gemini MCP access."""

from __future__ import annotations

import base64
import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app.config import Settings
from app.files import MAX_FILE_BYTES, extract_text_from_bytes, sanitize_filename
from app.main import create_app


def _make_minimal_pdf_bytes() -> bytes:
    """Create a valid single-page PDF (empty text layer tested gracefully alongside text files)."""
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _make_minimal_docx_bytes(text: str) -> bytes:
    """Create a minimal valid .docx archive containing one paragraph of text."""
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body><w:p><w:r><w:t>"
        f"{text}"
        "</w:t></w:r></w:p></w:body></w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", doc_xml)
    return buf.getvalue()


def _make_tiny_png_bytes() -> bytes:
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )


class TestFilesAndMcpAccess(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        db = Path(self._tmp.name) / "files.db"
        self.app = create_app(
            database_url=f"sqlite:///{db}",
            settings=Settings(
                auth_mode="oauth",
                dev_bearer_tokens="tok-alice:usr-alice,tok-bob:usr-bob",
                auto_seed_quickstart=False,
            ),
        )
        self.client = TestClient(self.app)
        self.headers_a = {"Authorization": "Bearer tok-alice"}
        self.headers_b = {"Authorization": "Bearer tok-bob"}

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _mcp(self, headers: dict[str, str], method: str, params: dict | None = None) -> dict:
        res = self.client.post(
            "/mcp",
            headers=headers,
            json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
        )
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()

    def test_sanitize_and_extract_helpers(self) -> None:
        self.assertEqual(sanitize_filename("../../evil/my:cv?.pdf"), "my_cv_.pdf")
        self.assertEqual(sanitize_filename("   "), "document.bin")
        long_name = "a" * 200 + ".txt"
        self.assertLessEqual(len(sanitize_filename(long_name)), 160)
        self.assertTrue(sanitize_filename(long_name).endswith(".txt"))

        txt, note = extract_text_from_bytes("cv.txt", "text/plain", b"Hello Alisha CV")
        self.assertEqual(txt, "Hello Alisha CV")
        self.assertEqual(note, "")

        docx_txt, docx_note = extract_text_from_bytes(
            "sop.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            _make_minimal_docx_bytes("Statement of Purpose for MS CS"),
        )
        self.assertEqual(docx_txt, "Statement of Purpose for MS CS")
        self.assertEqual(docx_note, "")

        img_txt, img_note = extract_text_from_bytes("scan.png", "image/png", _make_tiny_png_bytes())
        self.assertEqual(img_txt, "")
        self.assertIn("OCR", img_note)

    def test_upload_link_read_delete_and_validation(self) -> None:
        # Before upload: resources/list only has the MCP App UI resource.
        rlist0 = self._mcp(self.headers_a, "resources/list")["result"]["resources"]
        self.assertEqual(len(rlist0), 1)

        # Create a checklist document to link against.
        doc_res = self.client.post(
            "/api/tool/manage_applications",
            headers=self.headers_a,
            json={"documents": [{"title": "Academic CV", "bucket": "admissions", "status": "in_progress"}]},
        )
        self.assertEqual(doc_res.status_code, 200, doc_res.text)
        doc_id = doc_res.json()["documents"][0]["id"]

        # Reject disallowed extension, empty file, and oversized > 5 MB file.
        bad_ext = self.client.post(
            "/api/files",
            headers=self.headers_a,
            files={"file": ("malware.exe", b"nope", "application/octet-stream")},
        )
        self.assertEqual(bad_ext.status_code, 400)

        empty = self.client.post(
            "/api/files",
            headers=self.headers_a,
            files={"file": ("empty.txt", b"", "text/plain")},
        )
        self.assertEqual(empty.status_code, 400)

        too_big = self.client.post(
            "/api/files",
            headers=self.headers_a,
            files={"file": ("huge.txt", b"x" * (MAX_FILE_BYTES + 10), "text/plain")},
        )
        self.assertEqual(too_big.status_code, 413)

        # Upload .txt linked to Academic CV.
        up_txt = self.client.post(
            "/api/files",
            headers=self.headers_a,
            files={"file": ("my_cv.txt", b"B.Sc. CS, GPA 3.8, ML Lab experience", "text/plain")},
            data={"document_id": doc_id},
        )
        self.assertEqual(up_txt.status_code, 200, up_txt.text)
        meta_txt = up_txt.json()["file"]
        file_id_txt = meta_txt["id"]
        self.assertTrue(meta_txt["has_text"])
        self.assertEqual(meta_txt["document_id"], doc_id)
        self.assertNotIn("content_b64", meta_txt)

        # Document file_ref is now linked.
        docs_after = up_txt.json()["workspace"]["tables"]["documents"]
        linked_doc = next(d for d in docs_after if d["id"] == doc_id)
        self.assertEqual(linked_doc["file_ref"], file_id_txt)

        # Upload .docx, .pdf, and .png.
        up_docx = self.client.post(
            "/api/files",
            headers=self.headers_a,
            files={
                "file": (
                    "sop_draft.docx",
                    _make_minimal_docx_bytes("Pursuing AI research in Fall 2027."),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        self.assertEqual(up_docx.status_code, 200, up_docx.text)
        self.assertTrue(up_docx.json()["file"]["has_text"])

        up_pdf = self.client.post(
            "/api/files",
            headers=self.headers_a,
            files={"file": ("blank.pdf", _make_minimal_pdf_bytes(), "application/pdf")},
        )
        self.assertEqual(up_pdf.status_code, 200, up_pdf.text)
        self.assertFalse(up_pdf.json()["file"]["has_text"])
        self.assertIn("PDF stored", up_pdf.json()["file"]["extraction_note"])

        up_png = self.client.post(
            "/api/files",
            headers=self.headers_a,
            files={"file": ("diagram.png", _make_tiny_png_bytes(), "image/png")},
        )
        self.assertEqual(up_png.status_code, 200, up_png.text)
        file_id_png = up_png.json()["file"]["id"]

        # GET /api/files excludes content_b64.
        flist = self.client.get("/api/files", headers=self.headers_a).json()["files"]
        self.assertEqual(len(flist), 4)
        for item in flist:
            self.assertNotIn("content_b64", item)

        # Download & text endpoints work for owner.
        dl = self.client.get(f"/api/files/{file_id_txt}", headers=self.headers_a)
        self.assertEqual(dl.status_code, 200)
        self.assertEqual(dl.content, b"B.Sc. CS, GPA 3.8, ML Lab experience")
        self.assertIn("attachment", dl.headers.get("content-disposition", ""))

        txt_res = self.client.get(f"/api/files/{file_id_txt}/text", headers=self.headers_a)
        self.assertEqual(txt_res.status_code, 200)
        self.assertIn("ML Lab experience", txt_res.json()["extracted_text"])

        # MCP open_copilot_dashboard lists uploaded files & reads a specific file.
        dash = self._mcp(
            self.headers_a,
            "tools/call",
            {"name": "open_copilot_dashboard", "arguments": {}},
        )["result"]
        self.assertFalse(dash["isError"])
        self.assertEqual(len(dash["structuredContent"]["workspace"]["uploaded_files"]), 4)
        self.assertIn("my_cv.txt", dash["content"][0]["text"])
        self.assertIn("read_file_id", dash["content"][0]["text"])

        read_res = self._mcp(
            self.headers_a,
            "tools/call",
            {"name": "open_copilot_dashboard", "arguments": {"read_file_id": file_id_txt}},
        )["result"]
        self.assertFalse(read_res["isError"])
        self.assertIn("ML Lab experience", read_res["structuredContent"]["file_content"]["extracted_text"])
        self.assertIn("ML Lab experience", read_res["content"][0]["text"])

        # MCP resources/list and resources/read expose text and binary blobs.
        rlist1 = self._mcp(self.headers_a, "resources/list")["result"]["resources"]
        self.assertEqual(len(rlist1), 5)  # 1 UI + 4 uploaded files

        rr_txt = self._mcp(
            self.headers_a,
            "resources/read",
            {"uri": f"gradvisa://files/{file_id_txt}"},
        )["result"]["contents"][0]
        self.assertEqual(rr_txt["mimeType"], "text/plain")
        self.assertIn("ML Lab experience", rr_txt["text"])

        rr_png = self._mcp(
            self.headers_a,
            "resources/read",
            {"uri": f"gradvisa://files/{file_id_png}"},
        )["result"]["contents"][0]
        self.assertEqual(rr_png["mimeType"], "image/png")
        self.assertEqual(base64.b64decode(rr_png["blob"]), _make_tiny_png_bytes())

        # Tenant isolation: Bob cannot access or delete Alice's files via REST or MCP.
        self.assertEqual(self.client.get(f"/api/files/{file_id_txt}", headers=self.headers_b).status_code, 404)
        self.assertEqual(self.client.get(f"/api/files/{file_id_txt}/text", headers=self.headers_b).status_code, 404)
        self.assertEqual(self.client.delete(f"/api/files/{file_id_txt}", headers=self.headers_b).status_code, 404)
        self.assertEqual(self.client.get("/api/files", headers=self.headers_b).json()["files"], [])

        bob_mcp = self._mcp(
            self.headers_b,
            "tools/call",
            {"name": "open_copilot_dashboard", "arguments": {"read_file_id": file_id_txt}},
        )["result"]
        self.assertTrue(bob_mcp["isError"])

        bob_res_read = self._mcp(
            self.headers_b,
            "resources/read",
            {"uri": f"gradvisa://files/{file_id_txt}"},
        )
        self.assertEqual(bob_res_read["error"]["code"], -32602)

        # Delete unlinks documents.file_ref cleanly.
        del_res = self.client.delete(f"/api/files/{file_id_txt}", headers=self.headers_a)
        self.assertEqual(del_res.status_code, 200)
        self.assertTrue(del_res.json()["deleted"])
        ws_after_del = self.client.get("/api/workspace", headers=self.headers_a).json()["workspace"]
        linked_after = next(d for d in ws_after_del["tables"]["documents"] if d["id"] == doc_id)
        self.assertEqual(linked_after["file_ref"], "")

        # Erasure endpoints remove uploaded_files too.
        wipe = self.client.delete("/api/account/data", headers=self.headers_a)
        self.assertEqual(wipe.status_code, 200)
        self.assertEqual(wipe.json()["deleted_counts"]["uploaded_files"], 3)
        self.assertEqual(self.client.get("/api/files", headers=self.headers_a).json()["files"], [])


if __name__ == "__main__":
    unittest.main()
