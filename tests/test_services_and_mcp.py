import asyncio
import base64
import json
import math
import os
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

import av
import httpx
import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from atelier_imagine_mcp.server import mcp  # noqa: E402
from atelier_imagine_mcp.services import (  # noqa: E402
    generate_image_media,
    generate_video_media,
    inspect_media_file,
    poll_oauth_device_token,
    start_oauth_device_flow,
)


def _make_real_mp4(path: Path, *, with_tone: bool, amplitude: float = 0.25) -> None:
    container = av.open(str(path), mode="w")
    v_stream = container.add_stream("libx264", rate=24)
    v_stream.width = 320
    v_stream.height = 240
    v_stream.pix_fmt = "yuv420p"

    a_stream = None
    if with_tone:
        a_stream = container.add_stream("aac", rate=48000)
        a_stream.layout = "mono"

    for i in range(24):
        arr = np.full((240, 320, 3), fill_value=(40 + i, 80, 140), dtype=np.uint8)
        frame = av.VideoFrame.from_ndarray(arr, format="rgb24")
        for packet in v_stream.encode(frame):
            container.mux(packet)

    if a_stream is not None:
        samples_per_frame = 1024
        total_samples = 48000
        for offset in range(0, total_samples, samples_per_frame):
            t = (np.arange(samples_per_frame, dtype=np.float32) + offset) / 48000.0
            wave = (amplitude * np.sin(2.0 * math.pi * 440.0 * t)).astype(np.float32)
            a_frame = av.AudioFrame.from_ndarray(wave.reshape(1, -1), format="fltp", layout="mono")
            a_frame.sample_rate = 48000
            a_frame.pts = offset
            a_frame.time_base = Fraction(1, 48000)
            for packet in a_stream.encode(a_frame):
                container.mux(packet)
        for packet in a_stream.encode(None):
            container.mux(packet)

    for packet in v_stream.encode(None):
        container.mux(packet)
    container.close()


class TestServicesAndMCP(unittest.IsolatedAsyncioTestCase):
    async def test_xai_and_openai_image_generation_route_contracts(self) -> None:
        seen_requests: list[tuple[str, str, str, dict[str, object]]] = []
        tiny_png = base64.b64encode(b"\x89PNG\r\n\x1a\nfake").decode("ascii")

        def handler(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content.decode("utf-8"))
            seen_requests.append(
                (
                    request.method,
                    str(request.url),
                    request.headers.get("Authorization", ""),
                    body,
                )
            )
            return httpx.Response(
                200,
                json={"data": [{"b64_json": tiny_png, "revised_prompt": "refined"}]},
            )

        transport = httpx.MockTransport(handler)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            env = {
                "XAI_API_KEY": "xai_good_token",
                "OPENAI_API_KEY": "openai_good_token",
                "ATELIER_LOCK_DIR": str(out_dir / "locks"),
            }
            with patch.dict(os.environ, env, clear=True):
                async with httpx.AsyncClient(transport=transport) as client:
                    res_xai = await generate_image_media(
                        provider="xai",
                        prompt="Literati ink fox",
                        subject="fox",
                        aspect_ratio="3:4",
                        output_dir=out_dir,
                        http_client=client,
                    )
                    res_oai = await generate_image_media(
                        provider="openai",
                        prompt="Studio portrait",
                        subject="fox",
                        aspect_ratio="1:1",
                        output_dir=out_dir,
                        http_client=client,
                    )

            self.assertEqual(Path(res_xai.saved_paths[0]).name, "fox_v1.png")
            self.assertEqual(Path(res_oai.saved_paths[0]).name, "fox_v2.png")

            self.assertEqual(seen_requests[0][1], "https://api.x.ai/v1/images/generations")
            self.assertEqual(seen_requests[0][2], "Bearer xai_good_token")
            self.assertEqual(seen_requests[0][3]["model"], "grok-imagine-image-2.0")
            self.assertEqual(seen_requests[0][3]["aspect_ratio"], "3:4")

            self.assertEqual(seen_requests[1][1], "https://api.openai.com/v1/images/generations")
            self.assertEqual(seen_requests[1][2], "Bearer openai_good_token")
            self.assertEqual(seen_requests[1][3]["model"], "gpt-image-2")

    async def test_xai_image_to_video_polling_and_openai_video_rejection(self) -> None:
        poll_count = 0
        captured_post: dict[str, object] = {}

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal poll_count, captured_post
            url = str(request.url)
            if request.method == "POST" and url == "https://api.x.ai/v1/videos/generations":
                captured_post = json.loads(request.content.decode("utf-8"))
                return httpx.Response(200, json={"request_id": "vid_req_77"})
            if request.method == "GET" and url == "https://api.x.ai/v1/videos/vid_req_77":
                poll_count += 1
                if poll_count == 1:
                    return httpx.Response(200, json={"status": "pending"})
                return httpx.Response(
                    200,
                    json={"status": "done", "video": {"url": "https://cdn.x.ai/out/clip.mp4"}},
                )
            if request.method == "GET" and url == "https://cdn.x.ai/out/clip.mp4":
                return httpx.Response(200, content=b"\x00\x00\x00\x18ftypmp42fakevideo")
            return httpx.Response(404, json={"error": "not found"})

        transport = httpx.MockTransport(handler)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            ref_img = out_dir / "ref_portrait.png"
            Image.new("RGB", (64, 64), color=(120, 140, 180)).save(ref_img)

            env = {
                "XAI_API_KEY": "xai_vid_key",
                "OPENAI_API_KEY": "openai_key",
                "ATELIER_LOCK_DIR": str(out_dir / "locks"),
            }
            with patch.dict(os.environ, env, clear=True):
                async with httpx.AsyncClient(transport=transport) as client:
                    vid_res = await generate_video_media(
                        provider="xai",
                        prompt="[Action] Warm candid smile",
                        subject="portrait_clip",
                        source_image_path=ref_img,
                        duration_seconds=5,
                        resolution="720p",
                        poll_interval_seconds=0.01,
                        output_dir=out_dir,
                        http_client=client,
                    )
                    self.assertEqual(vid_res.request_id, "vid_req_77")
                    self.assertEqual(vid_res.polls, 2)
                    self.assertTrue(Path(vid_res.saved_path).is_file())
                    image_field = captured_post["image"]
                    assert isinstance(image_field, dict)
                    self.assertTrue(str(image_field["url"]).startswith("data:image/png;base64,"))

                    with self.assertRaises(ValueError):
                        await generate_video_media(
                            provider="openai",
                            prompt="Should reject because Sora is retired",
                            subject="nope",
                            output_dir=out_dir,
                            http_client=client,
                        )

    async def test_oauth_device_flow_requires_explicit_client_id_and_saves_token(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            url = str(request.url)
            if url == "https://accounts.x.ai/oauth2/device":
                return httpx.Response(
                    200,
                    json={
                        "device_code": "dev_999",
                        "user_code": "ABCD-1234",
                        "verification_uri": "https://accounts.x.ai/activate",
                        "expires_in": 600,
                        "interval": 5,
                    },
                )
            if url == "https://accounts.x.ai/oauth2/token":
                return httpx.Response(
                    200,
                    json={"access_token": "fresh_oauth_token", "expires_in": 3600},
                )
            return httpx.Response(404)

        transport = httpx.MockTransport(handler)
        with tempfile.TemporaryDirectory() as tmp:
            tok_file = Path(tmp) / "auth.json"
            async with httpx.AsyncClient(transport=transport) as client:
                started = await start_oauth_device_flow(
                    provider="xai",
                    client_id="public_user_client_id",
                    http_client=client,
                )
                self.assertEqual(started.user_code, "ABCD-1234")
                saved_path = await poll_oauth_device_token(
                    provider="xai",
                    client_id="public_user_client_id",
                    device_code="dev_999",
                    token_output_file=tok_file,
                    http_client=client,
                )
                self.assertTrue(saved_path.is_file())
                saved_data = json.loads(saved_path.read_text(encoding="utf-8"))
                self.assertEqual(saved_data["access_token"], "fresh_oauth_token")

    async def test_real_pyav_video_and_image_qc_without_mocks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            good_mp4 = tmp_dir / "good_tone.mp4"
            silent_mp4 = tmp_dir / "silent.mp4"
            good_img = tmp_dir / "clean.png"

            await asyncio.to_thread(_make_real_mp4, good_mp4, with_tone=True, amplitude=0.35)
            await asyncio.to_thread(_make_real_mp4, silent_mp4, with_tone=False)
            Image.new("RGB", (512, 512), color=(80, 110, 140)).save(good_img)

            rep_good = await inspect_media_file(good_mp4, require_audio=True)
            self.assertEqual(rep_good.backend_used, "pyav")
            self.assertTrue(rep_good.passed, f"Expected pass, got issues: {rep_good.issues}")
            self.assertEqual((rep_good.width, rep_good.height), (320, 240))
            self.assertTrue(rep_good.has_audio)
            assert rep_good.mean_dbfs is not None
            self.assertGreater(rep_good.mean_dbfs, -30.0)

            rep_silent = await inspect_media_file(silent_mp4, require_audio=True)
            self.assertFalse(rep_silent.passed)
            self.assertFalse(rep_silent.has_audio)
            self.assertTrue(any("audio" in issue.lower() for issue in rep_silent.issues))

            rep_img = await inspect_media_file(good_img)
            self.assertEqual(rep_img.media_type, "image")
            self.assertTrue(rep_img.passed)
            self.assertEqual((rep_img.width, rep_img.height), (512, 512))

    async def test_multi_reference_image_edit_and_vision_qc_loop(self) -> None:
        captured_edits: list[tuple[str, dict[str, object]]] = []
        tiny_png = base64.b64encode(b"\x89PNG\r\n\x1a\nfake").decode("ascii")

        def handler(request: httpx.Request) -> httpx.Response:
            url = str(request.url)
            body = json.loads(request.content.decode("utf-8"))
            if url.endswith("/images/edits"):
                captured_edits.append((url, body))
                return httpx.Response(200, json={"data": [{"b64_json": tiny_png}]})
            if url.endswith("/chat/completions"):
                return httpx.Response(
                    200,
                    json={
                        "choices": [
                            {"message": {"content": "FIX: Left hand shows 6 fingers near cuff."}}
                        ]
                    },
                )
            return httpx.Response(404)

        transport = httpx.MockTransport(handler)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            ref1 = out_dir / "ref1.png"
            ref2 = out_dir / "ref2.png"
            Image.new("RGB", (128, 128), color=(90, 100, 120)).save(ref1)
            Image.new("RGB", (128, 128), color=(120, 100, 90)).save(ref2)

            env = {
                "XAI_API_KEY": "xai_edit_key",
                "OPENAI_API_KEY": "oai_edit_key",
                "ATELIER_LOCK_DIR": str(out_dir / "locks"),
            }
            with patch.dict(os.environ, env, clear=True):
                async with httpx.AsyncClient(transport=transport) as client:
                    # 1. xAI single-image edit must send singular 'image' with type='image_url'
                    await generate_image_media(
                        provider="xai",
                        prompt="Add ink rim light",
                        reference_image_paths=[ref1],
                        output_dir=out_dir,
                        http_client=client,
                    )
                    # 2. xAI multi-image edit must send plural 'images' with type='image_url'
                    await generate_image_media(
                        provider="xai",
                        prompt="Merge both references",
                        reference_image_paths=[ref1, ref2],
                        output_dir=out_dir,
                        http_client=client,
                    )
                    # 3. OpenAI gpt-image-2 edit must send 'images': [{'image_url': ...}]
                    await generate_image_media(
                        provider="openai",
                        prompt="Watercolor wash",
                        reference_image_paths=[ref1],
                        output_dir=out_dir,
                        http_client=client,
                    )
                    # 4. Vision QC loop must mark passed=False when director returns FIX
                    qc_rep = await inspect_media_file(
                        ref1,
                        vision_provider="xai",
                        http_client=client,
                    )

            self.assertEqual(captured_edits[0][0], "https://api.x.ai/v1/images/edits")
            xai_single_img = captured_edits[0][1]["image"]
            assert isinstance(xai_single_img, dict)
            self.assertEqual(xai_single_img["type"], "image_url")
            self.assertTrue(str(xai_single_img["url"]).startswith("data:image/png;base64,"))

            xai_multi_imgs = captured_edits[1][1]["images"]
            assert isinstance(xai_multi_imgs, list)
            self.assertEqual(len(xai_multi_imgs), 2)
            self.assertEqual(xai_multi_imgs[0]["type"], "image_url")

            self.assertEqual(captured_edits[2][0], "https://api.openai.com/v1/images/edits")
            oai_imgs = captured_edits[2][1]["images"]
            assert isinstance(oai_imgs, list)
            self.assertIn("image_url", oai_imgs[0])

            self.assertFalse(qc_rep.passed)
            self.assertIn("6 fingers", str(qc_rep.vision_verdict))

    async def test_fastmcp_exposes_five_core_tools(self) -> None:
        tools = await mcp.list_tools()
        names = {t.name for t in tools}
        self.assertEqual(
            names,
            {
                "auth_manage",
                "compile_director_brief",
                "generate_image",
                "generate_video",
                "inspect_media_qc",
            },
        )


if __name__ == "__main__":
    unittest.main()
