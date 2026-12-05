import base64
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from atelier_imagine_mcp.contracts import AuthError  # noqa: E402
from atelier_imagine_mcp.server import mcp  # noqa: E402
from atelier_imagine_mcp.services import (  # noqa: E402
    exchange_pkce_authorization_code,
    poll_oauth_device_token,
    refresh_owned_oauth_if_needed,
    start_pkce_oauth_flow,
)
from atelier_imagine_mcp.storage import (  # noqa: E402
    discover_and_resolve_token,
    resolve_provider_auth,
)


class TestMultiHarnessOAuthAndPKCE(unittest.IsolatedAsyncioTestCase):
    def test_parses_pi_opencode_hermes_codex_and_dsh_schemas_with_canary_isolation(self) -> None:
        future_ms = int((time.time() + 3600) * 1000)
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp)

            # 1. Pi schema (~/.pi/agent/auth.json): uses 'access' + 'expires' (ms)
            pi_file = fake_home / ".pi" / "agent" / "auth.json"
            pi_file.parent.mkdir(parents=True, exist_ok=True)
            pi_file.write_text(
                json.dumps(
                    {
                        "xai": {"type": "oauth", "access": "pi_xai_tok", "expires": future_ms},
                        "openai": {
                            "type": "oauth",
                            "access": "POISON_PI_OPENAI",
                            "expires": future_ms,
                        },
                    }
                ),
                encoding="utf-8",
            )
            tok, src = discover_and_resolve_token("xai", home_dir=fake_home, dsh_home=None)
            self.assertEqual(tok, "pi_xai_tok")
            self.assertIn("pi", src)
            self.assertNotIn("POISON", tok)

            # 2. Codex CLI schema (~/.codex/auth.json): nested tokens.access_token
            codex_file = fake_home / ".codex" / "auth.json"
            codex_file.parent.mkdir(parents=True, exist_ok=True)
            codex_file.write_text(
                json.dumps(
                    {
                        "auth_mode": "chatgpt",
                        "tokens": {"access_token": "codex_cli_tok", "refresh_token": "r1"},
                    }
                ),
                encoding="utf-8",
            )
            oai_tok, oai_src = discover_and_resolve_token(
                "openai", home_dir=fake_home, dsh_home=None
            )
            self.assertEqual(oai_tok, "codex_cli_tok")
            self.assertIn("codex", oai_src)

            # 3. DeepSeek Harness schema ($DSH_HOME/.grok-build-auth.json) priority check
            dsh_dir = fake_home / "dsh_custom"
            dsh_dir.mkdir(parents=True, exist_ok=True)
            (dsh_dir / ".grok-build-auth.json").write_text(
                json.dumps({"access_token": "dsh_grok_tok", "expires_at": time.time() + 3600}),
                encoding="utf-8",
            )
            dsh_tok, dsh_src = discover_and_resolve_token(
                "xai", home_dir=fake_home, dsh_home=dsh_dir
            )
            self.assertEqual(dsh_tok, "dsh_grok_tok")
            self.assertIn("dsh", dsh_src)

            # 4. Windows LOCALAPPDATA credential_pool + Codex JWT headers & base_url routing
            jwt_claims = {
                "exp": int(time.time() + 3600),
                "https://api.openai.com/auth": {
                    "chatgpt_account_id": "acct_test_42",
                    "chatgpt_data_residency": "us",
                },
            }
            jwt_b64 = (
                base64.urlsafe_b64encode(json.dumps(jwt_claims).encode("utf-8"))
                .rstrip(b"=")
                .decode("ascii")
            )
            fake_codex_jwt = f"eyJhbGciOiJub25lIn0.{jwt_b64}.sig"

            local_app = fake_home / "AppData" / "Local"
            win_store = local_app / "hermes" / "auth.json"
            win_store.parent.mkdir(parents=True, exist_ok=True)
            win_store.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "credential_pool": {
                            "xai-oauth": [
                                {
                                    "auth_type": "oauth",
                                    "access_token": "win_pool_xai_tok",
                                    "base_url": "https://api.x.ai/v1",
                                    "expires_at_ms": future_ms,
                                }
                            ],
                            "openai-codex": [
                                {
                                    "auth_type": "oauth",
                                    "access_token": fake_codex_jwt,
                                    "base_url": "https://chatgpt.com/backend-api/codex",
                                }
                            ],
                        },
                    }
                ),
                encoding="utf-8-sig",
            )
            with patch.dict(
                os.environ,
                {
                    "LOCALAPPDATA": str(local_app),
                    "ATELIER_OAUTH_SOURCE": "hermes",
                    "USERPROFILE": str(fake_home),
                    "HOME": str(fake_home),
                },
                clear=True,
            ):
                xai_auth = resolve_provider_auth("xai")
                self.assertEqual(xai_auth.headers["Authorization"], "Bearer win_pool_xai_tok")
                self.assertEqual(xai_auth.base_url, "https://api.x.ai/v1")

                oai_auth = resolve_provider_auth("openai")
                self.assertEqual(oai_auth.base_url, "https://chatgpt.com/backend-api/codex")
                self.assertEqual(oai_auth.headers.get("ChatGPT-Account-ID"), "acct_test_42")
                self.assertEqual(oai_auth.headers.get("x-openai-internal-codex-residency"), "us")

    async def test_external_expired_token_is_never_mutated_while_owned_token_auto_refreshes(
        self,
    ) -> None:
        past_sec = time.time() - 120
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp)
            # External Pi expired token must fail cleanly without touching the file
            pi_file = fake_home / ".pi" / "agent" / "auth.json"
            pi_file.parent.mkdir(parents=True, exist_ok=True)
            original_raw = json.dumps(
                {
                    "xai": {
                        "type": "oauth",
                        "access": "expired_pi_tok",
                        "refresh": "pi_secret_refresh",
                        "expires": int(past_sec * 1000),
                    }
                }
            )
            pi_file.write_text(original_raw, encoding="utf-8")
            with self.assertRaises(AuthError):
                discover_and_resolve_token("xai", home_dir=fake_home, dsh_home=None)
            self.assertEqual(pi_file.read_text(encoding="utf-8"), original_raw)

            # Atelier-owned token file CAN refresh safely via refresh_token
            owned_file = fake_home / ".config" / "atelier-imagine-mcp" / "xai_oauth.json"
            owned_file.parent.mkdir(parents=True, exist_ok=True)
            owned_file.write_text(
                json.dumps(
                    {
                        "owned_by": "atelier-imagine-mcp",
                        "client_id": "pub_client_123",
                        "access_token": "old_owned_tok",
                        "refresh_token": "owned_refresh_tok",
                        "expires_at": past_sec,
                    }
                ),
                encoding="utf-8",
            )

            def handler(request: httpx.Request) -> httpx.Response:
                return httpx.Response(
                    200,
                    json={
                        "access_token": "rotated_owned_tok",
                        "refresh_token": "rotated_refresh_tok",
                        "expires_in": 3600,
                    },
                )

            transport = httpx.MockTransport(handler)
            with patch.dict(
                os.environ,
                {"ATELIER_LOCK_DIR": str(fake_home / "locks")},
                clear=True,
            ):
                async with httpx.AsyncClient(transport=transport) as client:
                    refreshed = await refresh_owned_oauth_if_needed(
                        "xai",
                        home_dir=fake_home,
                        http_client=client,
                    )
                    self.assertEqual(refreshed, "rotated_owned_tok")
                    updated = json.loads(owned_file.read_text(encoding="utf-8"))
                    self.assertEqual(updated["access_token"], "rotated_owned_tok")
                    self.assertEqual(updated["owned_by"], "atelier-imagine-mcp")

    async def test_fresh_user_pkce_s256_oauth_flow_saves_owned_credentials(self) -> None:
        captured_token_form: str = ""

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal captured_token_form
            captured_token_form = request.content.decode("utf-8")
            return httpx.Response(
                200,
                json={
                    "access_token": "brand_new_user_tok",
                    "refresh_token": "brand_new_refresh",
                    "expires_in": 3600,
                },
            )

        transport = httpx.MockTransport(handler)
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp)
            env = {"ATELIER_LOCK_DIR": str(fake_home / "locks")}
            with patch.dict(os.environ, env, clear=True):
                pkce_start = start_pkce_oauth_flow(
                    provider="xai",
                    client_id="fresh_user_client",
                    redirect_uri="http://127.0.0.1:54321/callback",
                )
                self.assertIn("code_challenge=", pkce_start.authorize_url)
                self.assertIn("code_challenge_method=S256", pkce_start.authorize_url)

                async with httpx.AsyncClient(transport=transport) as client:
                    saved = await exchange_pkce_authorization_code(
                        provider="xai",
                        client_id="fresh_user_client",
                        code="auth_code_xyz",
                        code_verifier=pkce_start.code_verifier,
                        redirect_uri="http://127.0.0.1:54321/callback",
                        home_dir=fake_home,
                        http_client=client,
                    )
                self.assertTrue(saved.is_file())
                self.assertIn("code_verifier=", captured_token_form)
                data = json.loads(saved.read_text(encoding="utf-8"))
                self.assertEqual(data["access_token"], "brand_new_user_tok")
                self.assertEqual(data["owned_by"], "atelier-imagine-mcp")

            # Immediately usable without setting ATELIER_OAUTH_SOURCE or API keys
            with patch.dict(
                os.environ,
                {
                    "HOME": str(fake_home),
                    "USERPROFILE": str(fake_home),
                    "ATELIER_LOCK_DIR": str(fake_home / "locks"),
                },
                clear=True,
            ):
                resolved = resolve_provider_auth("xai")
                self.assertEqual(resolved.source, "owned_oauth")
                self.assertEqual(resolved.headers["Authorization"], "Bearer brand_new_user_tok")

    async def test_openai_sign_in_with_chatgpt_pkce_and_token_exchange(self) -> None:
        captured_url: str = ""

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal captured_url
            captured_url = str(request.url)
            return httpx.Response(
                200,
                json={
                    "access_token": "siwc_openai_access_tok",
                    "refresh_token": "siwc_openai_refresh_tok",
                    "expires_in": 3600,
                },
            )

        transport = httpx.MockTransport(handler)
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp)
            env = {
                "OPENAI_OAUTH_CLIENT_ID": "oaiapp_public_demo",
                "HOME": str(fake_home),
                "USERPROFILE": str(fake_home),
                "ATELIER_LOCK_DIR": str(fake_home / "locks"),
            }
            with patch.dict(os.environ, env, clear=True):
                started = start_pkce_oauth_flow(provider="openai")
                self.assertTrue(
                    started.authorize_url.startswith("https://auth.openai.com/api/accounts/authorize")
                )
                self.assertIn("oaiapp_public_demo", started.authorize_url)
                self.assertIn("chatgpt.tokens.use.direct", started.authorize_url)
                self.assertIn("code_challenge_method=S256", started.authorize_url)

                async with httpx.AsyncClient(transport=transport) as client:
                    saved = await exchange_pkce_authorization_code(
                        provider="openai",
                        code="oai_auth_code_99",
                        code_verifier=started.code_verifier,
                        home_dir=fake_home,
                        http_client=client,
                    )
                self.assertEqual(captured_url, "https://auth.openai.com/api/accounts/oauth/token")
                self.assertTrue(saved.is_file())
                resolved = resolve_provider_auth("openai")
                self.assertEqual(resolved.source, "owned_oauth")
                self.assertEqual(resolved.headers["Authorization"], "Bearer siwc_openai_access_tok")

    async def test_device_oauth_polls_authorization_pending_until_user_approves(self) -> None:
        attempts = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                return httpx.Response(400, json={"error": "authorization_pending"})
            if attempts == 2:
                return httpx.Response(400, json={"error": "slow_down"})
            return httpx.Response(
                200,
                json={
                    "access_token": "device_approved_tok",
                    "refresh_token": "device_refresh_tok",
                    "expires_in": 3600,
                },
            )

        def denied_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(400, json={"error": "access_denied"})

        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp)
            env = {
                "XAI_OAUTH_CLIENT_ID": "xai_public_demo",
                "HOME": str(fake_home),
                "USERPROFILE": str(fake_home),
                "ATELIER_LOCK_DIR": str(fake_home / "locks"),
            }
            with patch.dict(os.environ, env, clear=True):
                async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                    saved = await poll_oauth_device_token(
                        provider="xai",
                        device_code="dev_code_pending_1",
                        poll_interval_seconds=0.01,
                        timeout_seconds=10.0,
                        home_dir=fake_home,
                        http_client=client,
                    )
                self.assertEqual(attempts, 3)
                self.assertTrue(saved.is_file())
                resolved = resolve_provider_auth("xai")
                self.assertEqual(resolved.headers["Authorization"], "Bearer device_approved_tok")

                async with httpx.AsyncClient(
                    transport=httpx.MockTransport(denied_handler)
                ) as denied_client:
                    with self.assertRaises(AuthError):
                        await poll_oauth_device_token(
                            provider="xai",
                            device_code="dev_code_denied",
                            poll_interval_seconds=0.01,
                            timeout_seconds=5.0,
                            home_dir=fake_home,
                            http_client=denied_client,
                        )

    async def test_mcp_exposes_three_bundled_skills_as_resources(self) -> None:
        resources = await mcp.list_resources()
        uris = {str(r.uri) for r in resources}
        self.assertIn("skill://cinematic-director-brief", uris)
        self.assertIn("skill://video-motion-timeline-sync", uris)
        self.assertIn("skill://oriental-ink-and-mineral-art", uris)


if __name__ == "__main__":
    unittest.main()
