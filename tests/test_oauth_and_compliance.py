"""End-to-end tests for OAuth 2.1 (PKCE S256 + DCR + JWKS + Rotation + Revocation) & Compliance."""

from __future__ import annotations

import base64
import hashlib
import re
import secrets
import tempfile
import unittest
import urllib.parse
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.oauth import reset_rate_limiter


def _pkce_pair() -> tuple[str, str]:
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest())
        .rstrip(b"=")
        .decode("ascii")
    )
    return verifier, challenge


def _extract_csrf(html_body: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html_body)
    assert match, "CSRF token input not found in /oauth/authorize HTML"
    return match.group(1)


class TestOAuthAndCompliance(unittest.TestCase):
    def setUp(self) -> None:
        reset_rate_limiter()
        self._tmpdir = tempfile.TemporaryDirectory()
        db_path = Path(self._tmpdir.name) / "oauth_test.db"
        self.base_url = "https://mcp.example.test"
        settings = Settings(
            auth_mode="oauth",
            public_base_url=self.base_url,
            allow_dev_user_header=False,
            oauth_allow_signup=True,
            cors_origins=["*"],
        )
        self.app = create_app(database_url=f"sqlite:///{db_path}", settings=settings)
        self.client = TestClient(self.app, base_url=self.base_url)

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def _register_and_authorize(self, email: str, password: str, redirect_uri: str) -> tuple[str, dict]:
        reg = self.client.post(
            "/oauth/register",
            json={
                "client_name": "Test MCP Client",
                "redirect_uris": [redirect_uri],
                "token_endpoint_auth_method": "none",
            },
        )
        self.assertEqual(reg.status_code, 201, reg.text)
        client_id = reg.json()["client_id"]

        verifier, challenge = _pkce_pair()
        auth_get = self.client.get(
            "/oauth/authorize",
            params={
                "response_type": "code",
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "scope": "mcp:read mcp:write",
                "state": "xyz-state",
                "code_challenge": challenge,
                "code_challenge_method": "S256",
                "resource": f"{self.base_url}/mcp",
            },
        )
        self.assertEqual(auth_get.status_code, 200, auth_get.text)
        csrf = _extract_csrf(auth_get.text)

        auth_post = self.client.post(
            "/oauth/authorize",
            data={
                "csrf_token": csrf,
                "mode": "signup",
                "decision": "approve",
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "scope": "mcp:read mcp:write",
                "state": "xyz-state",
                "code_challenge": challenge,
                "code_challenge_method": "S256",
                "resource": f"{self.base_url}/mcp",
                "display_name": "Tester",
                "email": email,
                "password": password,
            },
            follow_redirects=False,
        )
        self.assertEqual(auth_post.status_code, 302, auth_post.text)
        loc = urllib.parse.urlparse(auth_post.headers["location"])
        qs = urllib.parse.parse_qs(loc.query)
        self.assertEqual(qs["state"][0], "xyz-state")
        code = qs["code"][0]

        # Wrong PKCE verifier must fail
        bad_tok = self.client.post(
            "/oauth/token",
            data={
                "grant_type": "authorization_code",
                "client_id": client_id,
                "code": code,
                "redirect_uri": redirect_uri,
                "code_verifier": "wrong-verifier-value",
            },
        )
        # Note: code is consumed atomically on first attempt to prevent replay attacks
        self.assertEqual(bad_tok.status_code, 400)

        # Re-issue a fresh code for the happy-path exchange
        auth_get2 = self.client.get(
            "/oauth/authorize",
            params={
                "response_type": "code",
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "scope": "mcp:read mcp:write",
                "state": "xyz-2",
                "code_challenge": challenge,
                "code_challenge_method": "S256",
                "resource": f"{self.base_url}/mcp",
            },
        )
        csrf2 = _extract_csrf(auth_get2.text)
        auth_post2 = self.client.post(
            "/oauth/authorize",
            data={
                "csrf_token": csrf2,
                "mode": "signin",
                "decision": "approve",
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "scope": "mcp:read mcp:write",
                "state": "xyz-2",
                "code_challenge": challenge,
                "code_challenge_method": "S256",
                "resource": f"{self.base_url}/mcp",
                "email": email,
                "password": password,
            },
            follow_redirects=False,
        )
        self.assertEqual(auth_post2.status_code, 302)
        code2 = urllib.parse.parse_qs(urllib.parse.urlparse(auth_post2.headers["location"]).query)["code"][0]

        tok_res = self.client.post(
            "/oauth/token",
            data={
                "grant_type": "authorization_code",
                "client_id": client_id,
                "code": code2,
                "redirect_uri": redirect_uri,
                "code_verifier": verifier,
            },
        )
        self.assertEqual(tok_res.status_code, 200, tok_res.text)
        self.assertIn("no-store", tok_res.headers.get("cache-control", ""))
        return client_id, tok_res.json()

    def test_discovery_metadata_and_401_challenge(self) -> None:
        prm = self.client.get("/.well-known/oauth-protected-resource")
        self.assertEqual(prm.status_code, 200)
        self.assertEqual(prm.json()["resource"], f"{self.base_url}/mcp")
        self.assertEqual(prm.json()["authorization_servers"], [self.base_url])

        prm_mcp = self.client.get("/.well-known/oauth-protected-resource/mcp")
        self.assertEqual(prm_mcp.status_code, 200)
        self.assertEqual(prm_mcp.json()["resource"], f"{self.base_url}/mcp")

        asm = self.client.get("/.well-known/oauth-authorization-server")
        self.assertEqual(asm.status_code, 200)
        self.assertEqual(asm.json()["code_challenge_methods_supported"], ["S256"])
        self.assertEqual(asm.json()["registration_endpoint"], f"{self.base_url}/oauth/register")

        oidc = self.client.get("/.well-known/openid-configuration")
        self.assertEqual(oidc.status_code, 200)

        jwks = self.client.get("/oauth/jwks")
        self.assertEqual(jwks.status_code, 200)
        self.assertEqual(jwks.json()["keys"][0]["alg"], "RS256")

        unauth = self.client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize"},
        )
        self.assertEqual(unauth.status_code, 401)
        www = unauth.headers.get("www-authenticate", "")
        self.assertIn(f'resource_metadata="{self.base_url}/.well-known/oauth-protected-resource"', www)
        self.assertEqual(unauth.json()["error"]["code"], -32001)

    def test_dcr_rejects_insecure_redirect_uri(self) -> None:
        bad = self.client.post(
            "/oauth/register",
            json={"client_name": "Evil", "redirect_uris": ["http://evil.example.com/cb"]},
        )
        self.assertEqual(bad.status_code, 400)
        bad_wild = self.client.post(
            "/oauth/register",
            json={"client_name": "Wild", "redirect_uris": ["https://*.example.com/cb"]},
        )
        self.assertEqual(bad_wild.status_code, 400)

    def test_full_pkce_tenant_isolation_rotation_revocation_and_erasure(self) -> None:
        redirect = "https://vertexaisearch.cloud.google.com/oauth-redirect"
        cid_a, tok_a = self._register_and_authorize("alice@example.edu", "Str0ngPass!Alice", redirect)
        _cid_b, tok_b = self._register_and_authorize("bob@example.edu", "Str0ngPass!Bob12", redirect)

        headers_a = {"Authorization": f"Bearer {tok_a['access_token']}"}
        headers_b = {"Authorization": f"Bearer {tok_b['access_token']}"}

        # Wait: legacy tool names remain callable via dispatch_tool for backward compatibility
        init_res = self.client.post(
            "/mcp",
            headers=headers_a,
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize"},
        )
        self.assertEqual(init_res.status_code, 200)

        tools_res = self.client.post(
            "/mcp",
            headers=headers_a,
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        self.assertEqual(len(tools_res.json()["result"]["tools"]), 5)

        add_a = self.client.post(
            "/mcp",
            headers=headers_a,
            json={
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "university_upsert",
                    "arguments": {"name": "Alice University", "program": "MS CS"},
                },
            },
        )
        self.assertEqual(add_a.status_code, 200)
        self.assertFalse(add_a.json()["result"]["isError"])

        # Bob must NOT see Alice's university
        list_b = self.client.post(
            "/mcp",
            headers=headers_b,
            json={
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "university_list", "arguments": {}},
            },
        )
        self.assertEqual(list_b.json()["result"]["structuredContent"]["universities"], [])

        # Refresh token rotation + replay protection
        rot = self.client.post(
            "/oauth/token",
            data={
                "grant_type": "refresh_token",
                "client_id": cid_a,
                "refresh_token": tok_a["refresh_token"],
            },
        )
        self.assertEqual(rot.status_code, 200, rot.text)
        new_refresh = rot.json()["refresh_token"]
        self.assertNotEqual(new_refresh, tok_a["refresh_token"])

        # Replaying old refresh token fails and revokes the family
        replay = self.client.post(
            "/oauth/token",
            data={
                "grant_type": "refresh_token",
                "client_id": cid_a,
                "refresh_token": tok_a["refresh_token"],
            },
        )
        self.assertEqual(replay.status_code, 400)
        revoked_family = self.client.post(
            "/oauth/token",
            data={
                "grant_type": "refresh_token",
                "client_id": cid_a,
                "refresh_token": new_refresh,
            },
        )
        self.assertEqual(revoked_family.status_code, 400)

        # Compliance pages & security headers
        for path in ("/privacy", "/terms"):
            res = self.client.get(path)
            self.assertEqual(res.status_code, 200)
            self.assertIn("max-age=31536000", res.headers.get("strict-transport-security", ""))
            self.assertEqual(res.headers.get("x-content-type-options"), "nosniff")
            self.assertEqual(res.headers.get("x-frame-options"), "DENY")

        # Add a university for Bob, then erase Alice's data & account -> Bob untouched
        self.client.post(
            "/mcp",
            headers=headers_b,
            json={
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {
                    "name": "university_upsert",
                    "arguments": {"name": "Bob University", "program": "MS Data Science"},
                },
            },
        )
        del_data_a = self.client.delete("/api/account/data", headers=headers_a)
        self.assertEqual(del_data_a.status_code, 200)
        self.assertEqual(del_data_a.json()["deleted_counts"]["universities"], 1)

        del_acct_a = self.client.delete("/api/account", headers=headers_a)
        self.assertEqual(del_acct_a.status_code, 200)
        self.assertTrue(del_acct_a.json()["account_deleted"])

        list_b_after = self.client.post(
            "/mcp",
            headers=headers_b,
            json={
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {"name": "university_list", "arguments": {}},
            },
        )
        self.assertEqual(len(list_b_after.json()["result"]["structuredContent"]["universities"]), 1)

        # Revoke Bob's access token jti -> subsequent /mcp call must return 401
        rev = self.client.post("/oauth/revoke", data={"token": tok_b["access_token"]})
        self.assertEqual(rev.status_code, 200)
        after_rev = self.client.post(
            "/mcp",
            headers=headers_b,
            json={"jsonrpc": "2.0", "id": 7, "method": "ping"},
        )
        self.assertEqual(after_rev.status_code, 401)
