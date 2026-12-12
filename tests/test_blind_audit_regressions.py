import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from atelier_imagine_mcp.contracts import PROVIDER_SPECS, AuthError, DirectorBriefInput  # noqa: E402
from atelier_imagine_mcp.domain import compile_director_brief  # noqa: E402
from atelier_imagine_mcp.services import (  # noqa: E402
    download_media_resumable,
    generate_video_media,
    inspect_media_file,
    poll_oauth_device_token,
)
from atelier_imagine_mcp.storage import inspect_auth_status, resolve_bearer_headers  # noqa: E402


def _make_minimal_mp4_boxes(*handler_types: bytes) -> bytes:
    def box(btype: bytes, payload: bytes) -> bytes:
        return struct.pack(">I4s", 8 + len(payload), btype) + payload

    ftyp = box(b"ftyp", b"isom\x00\x00\x02\x00isommp42")
    traks = b"".join(
        box(b"trak", box(b"mdia", box(b"hdlr", b"\x00" * 8 + htype + b"\x00" * 12)))
        for htype in handler_types
    )
    moov = box(b"moov", traks)
    return ftyp + moov


class TestBlindAuditRegressions(unittest.IsolatedAsyncioTestCase):
    def test_provider_specs_own_oauth_client_env_and_video_status_template(self) -> None:
        self.assertEqual(PROVIDER_SPECS["xai"].oauth_client_id_env, "XAI_OAUTH_CLIENT_ID")
        self.assertEqual(
            PROVIDER_SPECS["xai"].video_status_path_template,
            "/videos/{request_id}",
        )

    def test_windows_quoted_token_command_succeeds(self) -> None:
        py_exe = sys.executable
        quoted_cmd = f'"{py_exe}" -c "print(\'cmd_bearer_ok\')"'
        with patch.dict(os.environ, {"XAI_TOKEN_COMMAND": quoted_cmd}, clear=True):
            headers = resolve_bearer_headers("xai")
            self.assertEqual(headers["Authorization"], "Bearer cmd_bearer_ok")

    def test_inspect_auth_status_gracefully_handles_corrupt_json_and_missing_cmd(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_json = Path(tmp) / "corrupt.json"
            bad_json.write_text("{not-valid-json", encoding="utf-8")
            env = {
                "XAI_OAUTH_TOKEN_FILE": str(bad_json),
                "OPENAI_TOKEN_COMMAND": '"C:\\nonexistent_dir_xyz\\missing_cli.exe" token',
            }
            with patch.dict(os.environ, env, clear=True):
                xai_rep = inspect_auth_status("xai")
                oai_rep = inspect_auth_status("openai")
                self.assertFalse(xai_rep.configured)
                self.assertFalse(oai_rep.configured)

    async def test_oauth_token_error_never_leaks_raw_secret_payload(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={"refresh_token": "SUPER_SECRET_REFRESH_999", "id_token": "SECRET_ID"},
            )

        transport = httpx.MockTransport(handler)
        with tempfile.TemporaryDirectory() as tmp:
            env = {"ATELIER_LOCK_DIR": str(Path(tmp) / "locks")}
            with patch.dict(os.environ, env, clear=True):
                async with httpx.AsyncClient(transport=transport) as client:
                    with self.assertRaises(AuthError) as ctx:
                        await poll_oauth_device_token(
                            provider="xai",
                            client_id="pub_client",
                            device_code="dev_1",
                            token_output_file=Path(tmp) / "out.json",
                            http_client=client,
                        )
                    self.assertNotIn("SUPER_SECRET_REFRESH_999", str(ctx.exception))
                    self.assertNotIn("SECRET_ID", str(ctx.exception))

    async def test_mp4_atom_fallback_rejects_corrupt_zero_byte_and_honors_vision_fail_fast(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            empty_mp4 = Path(tmp) / "empty.mp4"
            empty_mp4.write_bytes(b"")

            valid_vo_mp4 = Path(tmp) / "video_only.mp4"
            valid_vo_mp4.write_bytes(_make_minimal_mp4_boxes(b"vide"))

            with patch.dict(sys.modules, {"av": None}):
                rep_empty = await inspect_media_file(empty_mp4, require_audio=False)
                self.assertFalse(rep_empty.passed)

                rep_vo = await inspect_media_file(valid_vo_mp4, require_audio=False)
                self.assertEqual(rep_vo.backend_used, "mp4_atom_fallback")
                self.assertTrue(rep_vo.passed)
                self.assertFalse(rep_vo.has_audio)

                # Explicit vision_provider when mid_png cannot be extracted must NOT pass silently
                rep_vis = await inspect_media_file(valid_vo_mp4, vision_provider="xai")
                self.assertFalse(rep_vis.passed)

    def test_video_compiler_strips_all_banned_words_and_wires_negative_guards(self) -> None:
        for style in ("mineral_heavy_color", "digital_oriental", "literati_ink"):
            compiled = compile_director_brief(
                DirectorBriefInput(
                    subject="celestial crane",
                    modality="video",
                    style=style,
                )
            )
            self.assertNotIn("subtle", compiled.prompt.lower())
            self.assertIn("[Avoid]", compiled.prompt)
            self.assertIn(compiled.negative_guards, compiled.prompt)

    async def test_resumable_range_download_recovers_from_midstream_disconnect_and_resume_id(
        self,
    ) -> None:
        full_blob = b"ABCDEFGHIJ" * 1000  # 10,000 bytes
        calls: list[str] = []

        class TruncatingStream(httpx.AsyncByteStream):
            def __init__(self, head: bytes) -> None:
                self._head = head

            async def __aiter__(self):
                yield self._head
                raise httpx.RemoteProtocolError("simulated CDN mid-stream drop")

        def handler(request: httpx.Request) -> httpx.Response:
            url = str(request.url)
            if url == "https://api.x.ai/v1/videos/vid_existing_99":
                return httpx.Response(
                    200,
                    json={"status": "done", "video": {"url": "https://vidgen.x.ai/v99.mp4"}},
                )
            rng = request.headers.get("Range", "")
            calls.append(rng)
            if rng.startswith("bytes=0-"):
                return httpx.Response(
                    206,
                    headers={"Content-Range": f"bytes 0-3499/{len(full_blob)}"},
                    stream=TruncatingStream(full_blob[:3500]),
                )
            if rng.startswith("bytes=3500-"):
                return httpx.Response(
                    206,
                    headers={"Content-Range": f"bytes 3500-6999/{len(full_blob)}"},
                    stream=TruncatingStream(full_blob[3500:7000]),
                )
            if rng.startswith("bytes=7000-"):
                return httpx.Response(
                    206,
                    headers={"Content-Range": f"bytes 7000-9999/{len(full_blob)}"},
                    content=full_blob[7000:],
                )
            return httpx.Response(416)

        transport = httpx.MockTransport(handler)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            env = {"XAI_API_KEY": "xk", "ATELIER_LOCK_DIR": str(out_dir / "locks")}
            with patch.dict(os.environ, env, clear=True):
                async with httpx.AsyncClient(transport=transport) as client:
                    raw = await download_media_resumable(
                        client, "https://vidgen.x.ai/v99.mp4", retry_delay=0.01
                    )
                    self.assertEqual(raw, full_blob)
                    self.assertEqual(len(calls), 3)

                    calls.clear()
                    res = await generate_video_media(
                        provider="xai",
                        prompt="resume test",
                        subject="resumed_vid",
                        resume_request_id="vid_existing_99",
                        output_dir=out_dir,
                        http_client=client,
                    )
                    self.assertEqual(res.request_id, "vid_existing_99")
                    self.assertEqual(Path(res.saved_path).read_bytes(), full_blob)
                    self.assertEqual(res.video_url, "https://vidgen.x.ai/v99.mp4")

    async def test_video_status_poll_retries_transient_remote_protocol_error(self) -> None:
        poll_hits = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal poll_hits
            url = str(request.url)
            if url.endswith("/videos/generations"):
                return httpx.Response(200, json={"request_id": "vid_flaky_1"})
            if url.endswith("/videos/vid_flaky_1"):
                poll_hits += 1
                if poll_hits == 1:
                    raise httpx.RemoteProtocolError(
                        "Server disconnected without sending a response."
                    )
                if poll_hits == 2:
                    return httpx.Response(503, text="upstream busy")
                return httpx.Response(
                    200,
                    json={"status": "done", "video": {"url": "https://vidgen.x.ai/flaky.mp4"}},
                )
            if url == "https://vidgen.x.ai/flaky.mp4":
                return httpx.Response(200, content=b"\x00\x00\x00\x18ftypmp42ok")
            return httpx.Response(404)

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            env = {"XAI_API_KEY": "xk", "ATELIER_LOCK_DIR": str(out_dir / "locks")}
            with patch.dict(os.environ, env, clear=True):
                async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                    res = await generate_video_media(
                        provider="xai",
                        prompt="flaky poll recovery",
                        subject="flaky_vid",
                        poll_interval_seconds=0.01,
                        output_dir=out_dir,
                        http_client=client,
                    )
            self.assertEqual(poll_hits, 3)
            self.assertEqual(res.request_id, "vid_flaky_1")
            self.assertTrue(Path(res.saved_path).is_file())


if __name__ == "__main__":
    unittest.main()
