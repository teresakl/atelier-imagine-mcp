import base64
import os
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

from atelier_imagine_mcp.contracts import PROVIDER_SPECS, DirectorBriefInput  # noqa: E402
from atelier_imagine_mcp.domain import compile_director_brief  # noqa: E402
from atelier_imagine_mcp.server import mcp  # noqa: E402
from atelier_imagine_mcp.services import generate_image_media, generate_video_media  # noqa: E402
from atelier_imagine_mcp.storage import detect_image_extension  # noqa: E402


class TestGeneralImageAndSkillDepth(unittest.IsolatedAsyncioTestCase):
    def test_magic_bytes_extension_detection_prevents_misnamed_jpeg_or_webp(self) -> None:
        self.assertEqual(detect_image_extension(b"\x89PNG\r\n\x1a\nrest"), "png")
        self.assertEqual(detect_image_extension(b"\xff\xd8\xff\xe0jfif"), "jpg")
        self.assertEqual(detect_image_extension(b"RIFF\x24\x00\x00\x00WEBPVP8 "), "webp")

    async def test_cdn_png_url_returning_jpeg_bytes_saves_with_true_jpg_extension(self) -> None:
        jpeg_bytes = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01fakejpeg"

        def handler(request: httpx.Request) -> httpx.Response:
            url = str(request.url)
            if url.endswith("/images/generations"):
                return httpx.Response(
                    200,
                    json={"data": [{"url": "https://imgen.x.ai/tmp/misleading_name.png"}]},
                )
            if url == "https://imgen.x.ai/tmp/misleading_name.png":
                return httpx.Response(200, content=jpeg_bytes)
            return httpx.Response(404)

        transport = httpx.MockTransport(handler)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            env = {"XAI_API_KEY": "k1", "ATELIER_LOCK_DIR": str(out_dir / "locks")}
            with patch.dict(os.environ, env, clear=True):
                async with httpx.AsyncClient(transport=transport) as client:
                    res = await generate_image_media(
                        provider="xai",
                        prompt="Candid street portrait",
                        subject="portrait",
                        output_dir=out_dir,
                        http_client=client,
                    )
            self.assertEqual(Path(res.saved_paths[0]).name, "portrait_v1.jpg")
            b64_webp = base64.b64encode(b"RIFF\x20\x00\x00\x00WEBPVP8 ").decode("ascii")
            self.assertTrue(len(b64_webp) > 0)

    def test_general_styles_supine_disambiguation_and_flat_texture_guards(self) -> None:
        supine_brief = compile_director_brief(
            DirectorBriefInput(
                subject="long-haired silver cat resting on mattress",
                modality="image",
                style="editorial_portrait",
                pose_mode="supine",
                focal_length_mm=85,
            )
        )
        self.assertIn("85mm", supine_brief.prompt)
        self.assertIn("belly", supine_brief.prompt.lower())
        self.assertIn("not prone", supine_brief.prompt.lower())
        self.assertIn("mechanical_pose_supine", supine_brief.applied_rules)

        flat_tex = compile_director_brief(
            DirectorBriefInput(
                subject="botanical stationery border pattern",
                modality="image",
                style="product_flat_texture",
            )
        )
        self.assertIn("orthographic", flat_tex.prompt.lower())
        self.assertIn("cast shadow", flat_tex.negative_guards.lower())
        self.assertEqual(flat_tex.recommended_aspect_ratio, "1:1")

        duo = compile_director_brief(
            DirectorBriefInput(
                subject="two musicians tuning guitars in warm studio",
                modality="image",
                style="stylized_illustration",
                pose_mode="two_subject_interaction",
            )
        )
        self.assertIn("shared directional lighting", duo.prompt.lower())
        self.assertIn("card-like", duo.negative_guards.lower())

    async def test_four_comprehensive_skills_exist_and_are_exposed_via_mcp(self) -> None:
        skills_dir = REPO_ROOT / "skills"
        expected = (
            "general-image-brief-and-qa",
            "cinematic-director-brief",
            "video-motion-timeline-sync",
            "oriental-ink-and-mineral-art",
        )
        for slug in expected:
            path = skills_dir / slug / "SKILL.md"
            self.assertTrue(path.is_file(), f"Missing skill {slug}")
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertGreaterEqual(
                len(lines),
                110,
                f"Skill {slug} is too thin ({len(lines)} lines; expected >=110 lines)",
            )

        resources = await mcp.list_resources()
        uris = {str(r.uri) for r in resources}
        for slug in expected:
            self.assertIn(f"skill://{slug}", uris)

    async def test_provider_reference_limits_5_xai_16_openai_14_video_and_fidelity_flags(
        self,
    ) -> None:
        self.assertEqual(PROVIDER_SPECS["xai"].max_image_references, 5)
        self.assertEqual(PROVIDER_SPECS["openai"].max_image_references, 16)
        self.assertEqual(PROVIDER_SPECS["xai"].max_video_references, 7)

        captured_bodies: list[tuple[str, dict[str, object]]] = []
        tiny_png = base64.b64encode(b"\x89PNG\r\n\x1a\nfake").decode("ascii")

        def handler(request: httpx.Request) -> httpx.Response:
            url = str(request.url)
            if request.method == "POST":
                captured_bodies.append((url, json.loads(request.content.decode("utf-8"))))
            if url.endswith("/images/edits"):
                return httpx.Response(200, json={"data": [{"b64_json": tiny_png}]})
            if url.endswith("/videos/generations"):
                return httpx.Response(200, json={"request_id": "vid_ref14"})
            if url.endswith("/videos/vid_ref14"):
                return httpx.Response(
                    200,
                    json={"status": "done", "video": {"url": "https://cdn.x.ai/v.mp4"}},
                )
            if url == "https://cdn.x.ai/v.mp4":
                return httpx.Response(200, content=b"\x00\x00\x00\x18ftypmp42vid")
            return httpx.Response(404)

        import json

        transport = httpx.MockTransport(handler)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            refs = []
            for idx in range(17):
                p = out_dir / f"r_{idx}.png"
                p.write_bytes(b"\x89PNG\r\n\x1a\nref")
                refs.append(p)

            env = {
                "XAI_API_KEY": "xk",
                "OPENAI_API_KEY": "ok",
                "ATELIER_LOCK_DIR": str(out_dir / "locks"),
            }
            with patch.dict(os.environ, env, clear=True):
                async with httpx.AsyncClient(transport=transport) as client:
                    # xAI rejects >5 image refs
                    with self.assertRaises(ValueError):
                        await generate_image_media(
                            provider="xai",
                            prompt="6 refs should fail on xai",
                            reference_image_paths=refs[:6],
                            output_dir=out_dir,
                            http_client=client,
                        )

                    # OpenAI accepts 6..16 image refs, rejects 17
                    await generate_image_media(
                        provider="openai",
                        prompt="6 refs succeed on gpt-image-2",
                        reference_image_paths=refs[:6],
                        high_reference_fidelity=True,
                        output_dir=out_dir,
                        http_client=client,
                    )
                    with self.assertRaises(ValueError):
                        await generate_image_media(
                            provider="openai",
                            prompt="17 refs fail on openai",
                            reference_image_paths=refs[:17],
                            output_dir=out_dir,
                            http_client=client,
                        )

                    # Legacy gpt-image-1.5 gets input_fidelity='high'; gpt-image-2 omits it
                    await generate_image_media(
                        provider="openai",
                        model="gpt-image-1.5",
                        prompt="Legacy high fidelity flag",
                        reference_image_paths=refs[:1],
                        high_reference_fidelity=True,
                        output_dir=out_dir,
                        http_client=client,
                    )

                    # xAI high_reference_fidelity injects resolution='2k' and quality='medium'
                    await generate_image_media(
                        provider="xai",
                        prompt="High fidelity xai edit",
                        reference_image_paths=refs[:2],
                        high_reference_fidelity=True,
                        output_dir=out_dir,
                        http_client=client,
                    )

                    # xAI video accepts <=7 reference_images on grok-imagine-video; rejects 8
                    await generate_video_media(
                        provider="xai",
                        prompt="Multi-ref video <IMAGE_0> <IMAGE_1>",
                        reference_image_paths=refs[:7],
                        poll_interval_seconds=0.01,
                        output_dir=out_dir,
                        http_client=client,
                    )
                    with self.assertRaises(ValueError):
                        await generate_video_media(
                            provider="xai",
                            prompt="8 video refs fail",
                            reference_image_paths=refs[:8],
                            output_dir=out_dir,
                            http_client=client,
                        )

            # Verify exact fidelity payloads
            gpt2_body = captured_bodies[0][1]
            self.assertNotIn("input_fidelity", gpt2_body)
            self.assertEqual(gpt2_body.get("quality"), "high")

            gpt15_body = captured_bodies[1][1]
            self.assertEqual(gpt15_body.get("input_fidelity"), "high")

            xai_hi_body = captured_bodies[2][1]
            self.assertEqual(xai_hi_body.get("resolution"), "2k")
            self.assertEqual(xai_hi_body.get("quality"), "medium")

            vid_ref_body = captured_bodies[3][1]
            self.assertEqual(vid_ref_body["model"], "grok-imagine-video")
            vid_imgs = vid_ref_body["reference_images"]
            assert isinstance(vid_imgs, list)
            self.assertEqual(len(vid_imgs), 7)
            self.assertIn("url", vid_imgs[0])

    def test_reference_role_binding_compiles_anti_bleed_and_video_image_tags(self) -> None:
        img_compiled = compile_director_brief(
            DirectorBriefInput(
                subject="character reading by warm window",
                modality="image",
                style="editorial_portrait",
                reference_roles=[
                    "identity anchor (face, silver-gray hair, blue eyes ONLY)",
                    "linen coat cut and drape ONLY",
                ],
            )
        )
        self.assertIn("Reference Image 1", img_compiled.prompt)
        self.assertIn("Reference Image 2", img_compiled.prompt)
        self.assertIn("do NOT blend facial", img_compiled.prompt)
        self.assertIn("multi_reference_role_binding", img_compiled.applied_rules)

        vid_compiled = compile_director_brief(
            DirectorBriefInput(
                subject="character turning toward camera in sunlit room",
                modality="video",
                style="photoreal_candid",
                reference_roles=[
                    "primary character identity",
                    "sunny studio background",
                ],
            )
        )
        self.assertIn("<IMAGE_0>", vid_compiled.prompt)
        self.assertIn("<IMAGE_1>", vid_compiled.prompt)


if __name__ == "__main__":
    unittest.main()
