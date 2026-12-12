from pathlib import Path
from typing import Literal

from mcp.server.fastmcp import FastMCP

from atelier_imagine_mcp.contracts import (
    DirectorBriefInput,
    PoseMode,
    ProviderName,
    StyleBranch,
)
from atelier_imagine_mcp.domain import compile_director_brief as _compile_brief
from atelier_imagine_mcp.services import (
    exchange_pkce_authorization_code,
    generate_image_media,
    generate_video_media,
    inspect_media_file,
    poll_oauth_device_token,
    start_oauth_device_flow,
    start_pkce_oauth_flow,
)
from atelier_imagine_mcp.storage import inspect_auth_status

__all__ = ["main", "mcp"]

_SKILLS_ROOT = Path(__file__).resolve().parents[2] / "skills"

mcp = FastMCP(
    "atelier-imagine-mcp",
    instructions=(
        "Director-grade image & video studio MCP for xAI Grok Imagine 2.0 / Video 1.5 "
        "and OpenAI GPT Image 2 with multi-harness OAuth discovery, PKCE/Device login, "
        "single-lane serialized execution, and automated media QC. When running inside "
        "Antigravity, chain GPT Image 2 keyframes -> Antigravity native Nano Banana "
        "(image-generator) de-mottling refinement -> Grok Video 1.5 I2V for crisp motion."
    ),
)


def _load_bundled_skill(slug: str) -> str:
    skill_path = _SKILLS_ROOT / slug / "SKILL.md"
    if not skill_path.is_file():
        raise FileNotFoundError(f"Bundled skill not found: {skill_path}")
    return skill_path.read_text(encoding="utf-8")


@mcp.resource("skill://general-image-brief-and-qa")
def resource_general_image_brief_and_qa() -> str:
    """Universal story-driven image workflow, pose disambiguation, flat-texture guards & QA."""
    return _load_bundled_skill("general-image-brief-and-qa")


@mcp.resource("skill://cinematic-director-brief")
def resource_cinematic_director_brief() -> str:
    """8-axis cinematography shot mental model, camera arcs, and lighting matrices."""
    return _load_bundled_skill("cinematic-director-brief")


@mcp.resource("skill://video-motion-timeline-sync")
def resource_video_motion_timeline_sync() -> str:
    """4-layer quantified kinematics and 3-phase timeline audio sync protocol."""
    return _load_bundled_skill("video-motion-timeline-sync")


@mcp.resource("skill://oriental-ink-and-mineral-art")
def resource_oriental_ink_and_mineral_art() -> str:
    """8-layer East Asian ink brushwork, anti-muddy watercolor wash, and visual proxies."""
    return _load_bundled_skill("oriental-ink-and-mineral-art")


@mcp.tool()
async def auth_manage(
    action: Literal[
        "status",
        "start_pkce_oauth",
        "complete_pkce_oauth",
        "start_device_oauth",
        "complete_device_oauth",
    ] = "status",
    provider: ProviderName = "xai",
    client_id: str | None = None,
    device_code: str | None = None,
    code: str | None = None,
    code_verifier: str | None = None,
    redirect_uri: str = "http://127.0.0.1:54621/callback",
    scope: str | None = None,
    poll_interval_seconds: float = 5.0,
    timeout_seconds: float = 300.0,
    token_output_file: str | None = None,
) -> dict[str, object]:
    """Check status, reuse local Harness OAuth, or run fresh PKCE / Device OAuth login."""
    if action == "status":
        return {
            "xai": inspect_auth_status("xai").model_dump(),
            "openai": inspect_auth_status("openai").model_dump(),
        }
    if action == "start_pkce_oauth":
        return start_pkce_oauth_flow(
            provider=provider,
            client_id=client_id,
            redirect_uri=redirect_uri,
            scope=scope,
        ).model_dump()
    if action == "complete_pkce_oauth":
        if not code or not code_verifier:
            raise ValueError("code and code_verifier are required for complete_pkce_oauth.")
        out = Path(token_output_file).expanduser().resolve() if token_output_file else None
        saved = await exchange_pkce_authorization_code(
            provider=provider,
            client_id=client_id,
            code=code,
            code_verifier=code_verifier,
            redirect_uri=redirect_uri,
            token_output_file=out,
        )
        return {"provider": provider, "saved_token_file": str(saved)}
    if action == "start_device_oauth":
        started = await start_oauth_device_flow(provider=provider, client_id=client_id)
        return started.model_dump()
    if not device_code:
        raise ValueError("device_code is required for complete_device_oauth.")
    out = Path(token_output_file).expanduser().resolve() if token_output_file else None
    saved = await poll_oauth_device_token(
        provider=provider,
        client_id=client_id,
        device_code=device_code,
        poll_interval_seconds=poll_interval_seconds,
        timeout_seconds=timeout_seconds,
        token_output_file=out,
    )
    return {"provider": provider, "saved_token_file": str(saved)}


@mcp.tool()
def compile_director_brief(
    subject: str,
    modality: Literal["image", "video"] = "image",
    style: StyleBranch = "cinematic",
    emotion: str = "warmth",
    emotion_intensity: int = 6,
    camera_arc: Literal[
        "breath_in",
        "breath_out",
        "ascending",
        "descending",
        "orbit_survey",
        "locked_tension",
    ] = "breath_in",
    pose_mode: PoseMode = "auto",
    focal_length_mm: int | None = None,
    visual_proxy: str | None = None,
    watercolor_anti_muddy: bool = False,
    reference_roles: list[str] | None = None,
    timeline_phases: list[str] | None = None,
    duration_seconds: int = 5,
) -> dict[str, object]:
    """Compile a vague creative idea into an 8-axis / 4-layer director brief at zero API cost."""
    compiled = _compile_brief(
        DirectorBriefInput(
            subject=subject,
            modality=modality,
            style=style,
            emotion=emotion,
            emotion_intensity=emotion_intensity,
            camera_arc=camera_arc,
            pose_mode=pose_mode,
            focal_length_mm=focal_length_mm,
            visual_proxy=visual_proxy,
            watercolor_anti_muddy=watercolor_anti_muddy,
            reference_roles=reference_roles,
            timeline_phases=timeline_phases,
            duration_seconds=duration_seconds,
        )
    )
    return compiled.model_dump()


@mcp.tool()
async def generate_image(
    prompt: str,
    provider: ProviderName = "xai",
    subject: str = "image",
    model: str | None = None,
    aspect_ratio: str = "1:1",
    n: int = 1,
    reference_image_paths: list[str] | None = None,
    high_reference_fidelity: bool = True,
    output_dir: str | None = None,
) -> dict[str, object]:
    """Generate or edit images via Grok Imagine 2.0 (<=5 refs) or GPT Image 2 (<=16 refs)."""
    refs = (
        [Path(p).expanduser().resolve() for p in reference_image_paths]
        if reference_image_paths
        else None
    )
    out = Path(output_dir).expanduser().resolve() if output_dir else None
    result = await generate_image_media(
        provider=provider,
        prompt=prompt,
        subject=subject,
        model=model,
        aspect_ratio=aspect_ratio,
        n=n,
        reference_image_paths=refs,
        high_reference_fidelity=high_reference_fidelity,
        output_dir=out,
    )
    return result.model_dump()


@mcp.tool()
async def generate_video(
    prompt: str,
    subject: str = "video",
    provider: ProviderName = "xai",
    model: str | None = None,
    source_image_path: str | None = None,
    last_frame_path: str | None = None,
    reference_image_paths: list[str] | None = None,
    resume_request_id: str | None = None,
    duration_seconds: int = 5,
    aspect_ratio: str = "16:9",
    resolution: str = "720p",
    output_dir: str | None = None,
) -> dict[str, object]:
    """Generate T2V, I2V, or <=14-ref R2V clips via Grok Imagine Video 1.5."""
    src_img = Path(source_image_path).expanduser().resolve() if source_image_path else None
    end_img = Path(last_frame_path).expanduser().resolve() if last_frame_path else None
    v_refs = (
        [Path(p).expanduser().resolve() for p in reference_image_paths]
        if reference_image_paths
        else None
    )
    out = Path(output_dir).expanduser().resolve() if output_dir else None
    result = await generate_video_media(
        provider=provider,
        prompt=prompt,
        subject=subject,
        model=model,
        source_image_path=src_img,
        last_frame_path=end_img,
        reference_image_paths=v_refs,
        resume_request_id=resume_request_id,
        duration_seconds=duration_seconds,
        aspect_ratio=aspect_ratio,
        resolution=resolution,
        output_dir=out,
    )
    return result.model_dump()


@mcp.tool()
async def inspect_media_qc(
    media_path: str,
    require_audio: bool = False,
    vision_provider: ProviderName | None = None,
    vision_focus: str = "portrait likeness, natural hands, clean composition",
) -> dict[str, object]:
    """Run real PyAV dBFS audio & frame QC plus optional Vision director inspection."""
    report = await inspect_media_file(
        Path(media_path).expanduser().resolve(),
        require_audio=require_audio,
        vision_provider=vision_provider,
        vision_focus=vision_focus,
    )
    return report.model_dump()


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
