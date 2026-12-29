"""Validation, filename sanitization, and lightweight text extraction for uploaded files."""

from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB per file
MAX_USER_STORAGE_BYTES = 25 * 1024 * 1024  # 25 MB total per user
MAX_EXTRACTED_CHARS = 50_000
MAX_DOCX_XML_BYTES = 10 * 1024 * 1024  # Zip-bomb guard for word/document.xml

EXTENSION_CONTENT_TYPES: dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
    ".csv": "text/csv; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}

ALLOWED_EXTENSIONS: frozenset[str] = frozenset(EXTENSION_CONTENT_TYPES.keys())

_IMAGE_EXTENSIONS: frozenset[str] = frozenset({".png", ".jpg", ".jpeg", ".webp"})
_TEXT_EXTENSIONS: frozenset[str] = frozenset({".txt", ".md", ".csv", ".json"})
_CTRL_AND_UNSAFE_RE = re.compile(r'[\x00-\x1f\x7f"\\/:*?<>|]+')
_DOCX_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def sanitize_filename(name: str | None) -> str:
    """Strip directory components and unsafe characters; cap length at 160 chars."""
    raw = (name or "").replace("\\", "/").strip()
    base = Path(raw).name if raw else ""
    cleaned = _CTRL_AND_UNSAFE_RE.sub("_", base).strip(" ._")
    if not cleaned:
        return "document.bin"
    if len(cleaned) > 160:
        suffix = Path(cleaned).suffix[:16]
        stem = cleaned[: max(1, 160 - len(suffix))]
        cleaned = f"{stem}{suffix}"
    return cleaned


def get_extension(filename: str) -> str:
    """Return lowercased file extension (including leading dot)."""
    return Path(filename).suffix.lower()


def resolve_content_type(filename: str) -> str:
    """Resolve safe MIME type strictly from the allowlisted extension."""
    return EXTENSION_CONTENT_TYPES.get(get_extension(filename), "application/octet-stream")


def _truncate_text(text: str) -> str:
    if len(text) > MAX_EXTRACTED_CHARS:
        return text[:MAX_EXTRACTED_CHARS] + "\n...[truncated]"
    return text


def extract_text_from_bytes(
    filename: str,
    content_type: str,
    raw: bytes,
) -> tuple[str, str]:
    """Extract plain text from supported files so Gemini Web can inspect them via MCP."""
    del content_type  # Extension is already allowlisted.
    ext = get_extension(filename)

    if ext in _TEXT_EXTENSIONS:
        text = raw.decode("utf-8", errors="replace").strip()
        if not text:
            return "", "File stored, but it contains no text."
        return _truncate_text(text), ""

    if ext == ".pdf":
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(raw))
            chunks: list[str] = []
            total_len = 0
            for page in reader.pages:
                page_txt = (page.extract_text() or "").strip()
                if not page_txt:
                    continue
                chunks.append(page_txt)
                total_len += len(page_txt)
                if total_len >= MAX_EXTRACTED_CHARS:
                    break
            joined = "\n\n".join(chunks).strip()
            if not joined:
                return "", "PDF stored; no extractable text found (may be scanned image)."
            return _truncate_text(joined), ""
        except Exception:
            return "", "PDF stored; no extractable text found (may be scanned image)."

    if ext == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                info = zf.getinfo("word/document.xml")
                if info.file_size > MAX_DOCX_XML_BYTES:
                    return "", "DOCX stored; document XML exceeded safety limit for text extraction."
                xml_bytes = zf.read(info)
            root = ET.fromstring(xml_bytes)
            paragraphs: list[str] = []
            total_len = 0
            for para in root.iter(f"{_DOCX_NS}p"):
                parts = [t.text for t in para.iter(f"{_DOCX_NS}t") if t.text]
                line = "".join(parts).strip()
                if not line:
                    continue
                paragraphs.append(line)
                total_len += len(line)
                if total_len >= MAX_EXTRACTED_CHARS:
                    break
            joined = "\n".join(paragraphs).strip()
            if not joined:
                return "", "DOCX stored; no extractable text found."
            return _truncate_text(joined), ""
        except Exception:
            return "", "DOCX stored; text extraction failed."

    if ext in _IMAGE_EXTENSIONS:
        return "", "Image stored; visual OCR not run."

    return "", "File stored; text extraction is not supported for this format."
