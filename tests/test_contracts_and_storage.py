import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from atelier_imagine_mcp.contracts import PROVIDER_SPECS, AuthError, ProviderName  # noqa: E402
from atelier_imagine_mcp.storage import (  # noqa: E402
    provider_serial_lock,
    resolve_bearer_headers,
    save_versioned_media,
)


class TestContractsAndStorage(unittest.TestCase):
    def test_provider_specs_match_official_endpoints_and_models(self) -> None:
        self.assertEqual(PROVIDER_SPECS["xai"].base_url, "https://api.x.ai/v1")
        self.assertEqual(PROVIDER_SPECS["xai"].default_image_model, "grok-imagine-image-2.0")
        self.assertEqual(PROVIDER_SPECS["xai"].default_video_model, "grok-imagine-video-1.5")
        self.assertEqual(PROVIDER_SPECS["openai"].base_url, "https://api.openai.com/v1")
        self.assertEqual(PROVIDER_SPECS["openai"].default_image_model, "gpt-image-2")
        self.assertIsNone(PROVIDER_SPECS["openai"].default_video_model)

    def test_provider_key_poison_canary_isolation(self) -> None:
        providers: tuple[ProviderName, ...] = ("xai", "openai")
        for target in providers:
            env = {
                "XAI_API_KEY": "CANARY_OK_XAI" if target == "xai" else "POISON_LEAKED_XAI",
                "OPENAI_API_KEY": "CANARY_OK_OPENAI"
                if target == "openai"
                else "POISON_LEAKED_OPENAI",
            }
            with patch.dict(os.environ, env, clear=True):
                headers = resolve_bearer_headers(target)
                raw = repr(headers)
                self.assertIn(f"CANARY_OK_{target.upper()}", raw)
                self.assertNotIn("POISON_LEAKED", raw, f"{target} leaked sibling provider key!")

    def test_oauth_token_file_and_fail_fast_on_missing_credentials(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            token_path = Path(tmp) / "xai_oauth.json"
            token_path.write_text(
                json.dumps({"access_token": "oauth_tok_123", "expires_at": time.time() + 3600}),
                encoding="utf-8",
            )
            with patch.dict(
                os.environ,
                {"XAI_OAUTH_TOKEN_FILE": str(token_path), "OPENAI_API_KEY": "POISON_LEAKED"},
                clear=True,
            ):
                headers = resolve_bearer_headers("xai")
                self.assertEqual(headers["Authorization"], "Bearer oauth_tok_123")

            with patch.dict(os.environ, {}, clear=True):
                with self.assertRaises(AuthError):
                    resolve_bearer_headers("xai")

    def test_save_versioned_media_never_overwrites_existing_versions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            p1 = save_versioned_media(out_dir, subject="silver fox", data=b"frame-1", ext="png")
            p2 = save_versioned_media(out_dir, subject="silver fox", data=b"frame-2", ext=".png")
            p3 = save_versioned_media(out_dir, subject="silver fox", data=b"frame-3", ext="png")

            self.assertEqual(p1.name, "silver_fox_v1.png")
            self.assertEqual(p2.name, "silver_fox_v2.png")
            self.assertEqual(p3.name, "silver_fox_v3.png")
            self.assertEqual(p1.read_bytes(), b"frame-1")
            self.assertEqual(p2.read_bytes(), b"frame-2")
            self.assertEqual(p3.read_bytes(), b"frame-3")

    def test_provider_serial_lock_prevents_concurrent_overlap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            lock_dir = Path(tmp)
            active = 0
            max_active = 0
            guard = threading.Lock()

            def worker() -> None:
                nonlocal active, max_active
                with provider_serial_lock("xai", lock_dir=lock_dir):
                    with guard:
                        active += 1
                        max_active = max(max_active, active)
                    time.sleep(0.04)
                    with guard:
                        active -= 1

            threads = [threading.Thread(target=worker) for _ in range(3)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            self.assertEqual(max_active, 1)


if __name__ == "__main__":
    unittest.main()
