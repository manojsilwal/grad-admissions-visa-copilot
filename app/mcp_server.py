"""Streamable HTTP MCP server handler (JSON-RPC 2.0) with MCP Apps UI resource support."""

from __future__ import annotations

import json
import logging
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import ValidationError

from app.config import get_settings
from app.db import GradVisaStore, activity_source
from app.tools import (
    GROUPED_TOOL_NAMES,
    MCP_APP_MIME,
    MCP_APP_URI,
    TOOL_DEFINITIONS,
    dispatch_tool,
    summarize_tool_output,
)

logger = logging.getLogger("grad_visa.mcp")

SUPPORTED_PROTOCOL_VERSION = "2025-03-26"
BASE_DIR = Path(__file__).resolve().parent.parent
MCP_APP_HTML_PATH = BASE_DIR / "web" / "mcp_app.html"

router = APIRouter(tags=["mcp"])


def _jsonrpc_result(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": req_id, "error": err}


def _resource_meta() -> dict[str, Any]:
    return {
        "ui": {"prefersBorder": True},
        "com.google.antigravity/ui": {"scrollable": False},
    }


def _read_mcp_app_html() -> str:
    if not MCP_APP_HTML_PATH.exists():
        raise FileNotFoundError(f"MCP App bundle not found at {MCP_APP_HTML_PATH}")
    return MCP_APP_HTML_PATH.read_text(encoding="utf-8")


def handle_mcp_message(
    store: GradVisaStore,
    user_id: str,
    message: dict[str, Any],
) -> dict[str, Any] | None:
    """Process one JSON-RPC 2.0 MCP message and return a response dict (or None for notifications)."""
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return _jsonrpc_error(None, -32600, "Invalid Request: expected JSON-RPC 2.0 object")

    method = message.get("method")
    req_id = message.get("id")
    params = message.get("params") or {}

    if not isinstance(method, str):
        return _jsonrpc_error(req_id, -32600, "Invalid Request: missing method")

    # Notifications have no id and receive no response body.
    if method.startswith("notifications/") and req_id is None:
        return None

    settings = get_settings()

    if method == "initialize":
        logger.info("mcp method=%s", method)
        client_version = params.get("protocolVersion") if isinstance(params, dict) else None
        return _jsonrpc_result(
            req_id,
            {
                "protocolVersion": client_version or SUPPORTED_PROTOCOL_VERSION,
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"listChanged": False},
                    "extensions": {
                        "io.modelcontextprotocol/ui": {
                            "mimeTypes": [MCP_APP_MIME],
                        }
                    },
                },
                "serverInfo": {
                    "name": settings.app_name,
                    "version": settings.app_version,
                },
            },
        )

    if method == "ping":
        return _jsonrpc_result(req_id, {})

    if method == "tools/list":
        logger.info("mcp method=%s", method)
        return _jsonrpc_result(req_id, {"tools": TOOL_DEFINITIONS})

    if method == "resources/list":
        logger.info("mcp method=%s", method)
        resources: list[dict[str, Any]] = [
            {
                "uri": MCP_APP_URI,
                "name": "Grad & Visa Command Center",
                "description": "Interactive 8-tab command center for graduate admissions, approval-gated drafts, split docs, tasks, and F-1 visa prep.",
                "mimeType": MCP_APP_MIME,
                "_meta": _resource_meta(),
            }
        ]
        for f in store.list_uploaded_files(user_id):
            resources.append(
                {
                    "uri": f"gradvisa://files/{f['id']}",
                    "name": f["filename"],
                    "description": f"Uploaded file ({f['size_bytes']} bytes, {f['content_type']})",
                    "mimeType": "text/plain" if f.get("has_text") else f["content_type"],
                }
            )
        return _jsonrpc_result(req_id, {"resources": resources})

    if method == "resources/read":
        uri = params.get("uri") if isinstance(params, dict) else None
        logger.info("mcp method=%s uri=%s", method, uri)
        if isinstance(uri, str) and uri.startswith("gradvisa://files/"):
            file_id = uri[len("gradvisa://files/") :].strip()
            rec = store.get_uploaded_file(user_id, file_id, include_binary=True, include_text=True)
            if not rec:
                return _jsonrpc_error(req_id, -32602, f"Unknown resource URI: {uri}")
            if rec.get("extracted_text"):
                return _jsonrpc_result(
                    req_id,
                    {
                        "contents": [
                            {
                                "uri": uri,
                                "mimeType": "text/plain",
                                "text": rec["extracted_text"],
                            }
                        ]
                    },
                )
            return _jsonrpc_result(
                req_id,
                {
                    "contents": [
                        {
                            "uri": uri,
                            "mimeType": rec["content_type"],
                            "blob": rec["content_b64"],
                        }
                    ]
                },
            )
        if uri != MCP_APP_URI:
            return _jsonrpc_error(req_id, -32602, f"Unknown resource URI: {uri}")
        try:
            html_text = _read_mcp_app_html()
        except FileNotFoundError as exc:
            return _jsonrpc_error(req_id, -32603, str(exc))
        return _jsonrpc_result(
            req_id,
            {
                "contents": [
                    {
                        "uri": MCP_APP_URI,
                        "mimeType": MCP_APP_MIME,
                        "text": html_text,
                        "_meta": _resource_meta(),
                    }
                ]
            },
        )

    if method == "tools/call":
        if not isinstance(params, dict):
            return _jsonrpc_error(req_id, -32602, "Invalid params for tools/call")
        tool_name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(tool_name, str) or not isinstance(arguments, dict):
            return _jsonrpc_error(req_id, -32602, "Expected string 'name' and object 'arguments'")
        logger.info("mcp method=%s tool=%s", method, tool_name)
        source_token = activity_source.set("gemini")
        try:
            output = dispatch_tool(
                store,
                user_id,
                tool_name,
                arguments,
                auto_seed_quickstart=settings.auto_seed_quickstart,
            )
            summary = summarize_tool_output(tool_name, output)
            text_payload = summary if summary is not None else json.dumps(output, indent=2, ensure_ascii=False)
            result_payload: dict[str, Any] = {
                "content": [{"type": "text", "text": text_payload}],
                "structuredContent": output,
                "isError": False,
            }
            if tool_name in GROUPED_TOOL_NAMES:
                result_payload["_meta"] = {
                    "ui": {"resourceUri": MCP_APP_URI},
                    "ui/resourceUri": MCP_APP_URI,
                }
            return _jsonrpc_result(req_id, result_payload)
        except ValidationError as exc:
            return _jsonrpc_result(
                req_id,
                {
                    "content": [{"type": "text", "text": f"Validation error: {exc}"}],
                    "isError": True,
                },
            )
        except KeyError as exc:
            return _jsonrpc_result(
                req_id,
                {
                    "content": [{"type": "text", "text": f"Not found: {exc}"}],
                    "isError": True,
                },
            )
        except ValueError as exc:
            return _jsonrpc_error(req_id, -32601, str(exc))
        except Exception as exc:
            return _jsonrpc_result(
                req_id,
                {
                    "content": [{"type": "text", "text": f"Tool execution failed: {exc}"}],
                    "isError": True,
                },
            )
        finally:
            activity_source.reset(source_token)

    return _jsonrpc_error(req_id, -32601, f"Method not found: {method}")


@router.post("/mcp")
async def mcp_post(request: Request) -> Response:
    """Streamable HTTP MCP endpoint supporting single and batch JSON-RPC requests."""
    store: GradVisaStore = request.app.state.store
    user_id: str = request.state.user_id

    try:
        payload = await request.json()
    except Exception:
        return JSONResponse(
            status_code=400,
            content=_jsonrpc_error(None, -32700, "Parse error: invalid JSON body"),
        )

    session_id = request.headers.get("mcp-session-id") or uuid.uuid4().hex
    headers = {"Mcp-Session-Id": session_id}

    if isinstance(payload, list):
        responses = []
        for item in payload:
            res = handle_mcp_message(store, user_id, item)
            if res is not None:
                responses.append(res)
        if not responses:
            return Response(status_code=202, headers=headers)
        body: Any = responses
    else:
        res = handle_mcp_message(store, user_id, payload)
        if res is None:
            return Response(status_code=202, headers=headers)
        body = res

    accept = request.headers.get("accept", "")
    if "text/event-stream" in accept and "application/json" not in accept:
        async def _sse():
            yield f"event: message\ndata: {json.dumps(body, ensure_ascii=False)}\n\n"

        return StreamingResponse(_sse(), media_type="text/event-stream", headers=headers)

    return JSONResponse(content=body, headers=headers)


@router.get("/mcp")
async def mcp_get(request: Request) -> JSONResponse:
    """Return MCP endpoint metadata for quick connectivity checks."""
    settings = get_settings()
    return JSONResponse(
        content={
            "server": settings.app_name,
            "version": settings.app_version,
            "transport": "streamable-http",
            "endpoint": "/mcp",
            "protocolVersion": SUPPORTED_PROTOCOL_VERSION,
            "toolCount": len(TOOL_DEFINITIONS),
            "uiResource": MCP_APP_URI,
            "tenantUserId": request.state.user_id,
        }
    )


@router.delete("/mcp")
async def mcp_delete() -> Response:
    """Acknowledge Streamable HTTP session termination."""
    return Response(status_code=204)
