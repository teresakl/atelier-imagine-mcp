from dataclasses import dataclass
from typing import Literal, NewType

from pydantic import BaseModel, ConfigDict, Field

__all__ = [
    "AuthError",
    "AuthStatusReport",
    "CODEX_OAUTH_BASE_URL",
    "CompiledBrief",
    "DirectorBriefInput",
    "ImageGenerationResult",
    "MediaQCReport",
    "OAuthDeviceStartResult",
    "OAuthPKCEStartResult",
    "OpenAIBearerToken",
    "PROVIDER_SPECS",
    "PoseMode",
    "ProviderName",
    "ProviderSpec",
    "ResolvedProviderAuth",
    "StyleBranch",
    "VideoGenerationResult",
    "XaiBearerToken",
]

CODEX_OAUTH_BASE_URL = "https://chatgpt.com/backend-api/codex"

ProviderName = Literal["xai", "openai"]
StyleBranch = Literal[
    "cinematic",
    "photoreal_candid",
    "editorial_portrait",
    "stylized_illustration",
    "poster_typography",
    "product_flat_texture",
    "literati_ink",
    "playful_ink",
    "mineral_heavy_color",
    "digital_oriental",
]
PoseMode = Literal[
    "auto",
    "supine",
    "prone",
    "two_subject_interaction",
    "group_hierarchy",
]

XaiBearerToken = NewType("XaiBearerToken", str)
OpenAIBearerToken = NewType("OpenAIBearerToken", str)


class AuthError(RuntimeError):
    """Raised when provider credentials are missing, expired, or invalid."""


@dataclass(frozen=True)
class ResolvedProviderAuth:
    provider: ProviderName
    base_url: str
    source: str
    headers: dict[str, str]


@dataclass(frozen=True)
class ProviderSpec:
    name: ProviderName
    base_url: str
    api_key_env: str
    oauth_file_env: str
    token_cmd_env: str
    oauth_client_id_env: str | None
    oauth_authorize_url: str | None
    oauth_device_url: str | None
    oauth_token_url: str | None
    harness_aliases: tuple[str, ...]
    default_image_model: str
    default_video_model: str | None
    default_text_video_model: str | None
    default_vision_model: str
    max_image_references: int
    max_video_references: int = 0
    oauth_default_scope: str = "openid profile email offline_access"
    image_gen_path: str = "/images/generations"
    image_edit_path: str = "/images/edits"
    video_gen_path: str | None = None
    video_status_path_template: str | None = None
    chat_vision_path: str = "/chat/completions"


PROVIDER_SPECS: dict[ProviderName, ProviderSpec] = {
    "xai": ProviderSpec(
        name="xai",
        base_url="https://api.x.ai/v1",
        api_key_env="XAI_API_KEY",
        oauth_file_env="XAI_OAUTH_TOKEN_FILE",
        token_cmd_env="XAI_TOKEN_COMMAND",
        oauth_client_id_env="XAI_OAUTH_CLIENT_ID",
        oauth_authorize_url="https://auth.x.ai/oauth2/authorize",
        oauth_device_url="https://accounts.x.ai/oauth2/device",
        oauth_token_url="https://accounts.x.ai/oauth2/token",
        harness_aliases=("xai", "xai-oauth", "x-ai-oauth", "grok-oauth", "grok"),
        default_image_model="grok-imagine-image-2.0",
        default_video_model="grok-imagine-video-1.5",
        default_text_video_model="grok-imagine-video",
        default_vision_model="grok-4",
        max_image_references=5,
        max_video_references=7,
        video_gen_path="/videos/generations",
        video_status_path_template="/videos/{request_id}",
    ),
    "openai": ProviderSpec(
        name="openai",
        base_url="https://api.openai.com/v1",
        api_key_env="OPENAI_API_KEY",
        oauth_file_env="OPENAI_OAUTH_TOKEN_FILE",
        token_cmd_env="OPENAI_TOKEN_COMMAND",
        oauth_client_id_env="OPENAI_OAUTH_CLIENT_ID",
        oauth_authorize_url="https://auth.openai.com/api/accounts/authorize",
        oauth_device_url=None,
        oauth_token_url="https://auth.openai.com/api/accounts/oauth/token",
        harness_aliases=("openai", "openai-codex", "codex"),
        default_image_model="gpt-image-2",
        default_video_model=None,
        default_text_video_model=None,
        default_vision_model="gpt-4.1-mini",
        max_image_references=16,
        max_video_references=0,
        oauth_default_scope="openid profile email offline_access chatgpt.tokens.use.direct",
        video_gen_path=None,
        video_status_path_template=None,
    ),
}


class StrictModel(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class DirectorBriefInput(StrictModel):
    subject: str = Field(min_length=1)
    modality: Literal["image", "video"] = "image"
    style: StyleBranch = "cinematic"
    emotion: str = "warmth"
    emotion_intensity: int = Field(default=6, ge=1, le=10)
    camera_arc: Literal[
        "breath_in",
        "breath_out",
        "ascending",
        "descending",
        "orbit_survey",
        "locked_tension",
    ] = "breath_in"
    pose_mode: PoseMode = "auto"
    focal_length_mm: int | None = Field(default=None, ge=12, le=400)
    visual_proxy: str | None = None
    watercolor_anti_muddy: bool = False
    reference_roles: list[str] | None = None
    timeline_phases: list[str] | None = None
    duration_seconds: int = Field(default=5, ge=3, le=15)


class CompiledBrief(StrictModel):
    prompt: str
    negative_guards: str
    recommended_aspect_ratio: str
    recommended_duration_seconds: int | None
    applied_rules: list[str]


class AuthStatusReport(StrictModel):
    provider: ProviderName
    configured: bool
    source: str
    base_url: str
    detail: str


class OAuthDeviceStartResult(StrictModel):
    provider: ProviderName
    verification_uri: str
    user_code: str
    device_code: str
    expires_in: int
    interval: int


class OAuthPKCEStartResult(StrictModel):
    provider: ProviderName
    authorize_url: str
    redirect_uri: str
    state: str
    code_verifier: str


class ImageGenerationResult(StrictModel):
    provider: ProviderName
    model: str
    saved_paths: list[str]
    revised_prompt: str | None = None


class VideoGenerationResult(StrictModel):
    provider: ProviderName
    model: str
    request_id: str
    saved_path: str
    video_url: str | None = None
    polls: int


class MediaQCReport(StrictModel):
    media_path: str
    media_type: Literal["image", "video"]
    backend_used: Literal["pyav", "pillow", "mp4_atom_fallback"]
    passed: bool
    width: int | None = None
    height: int | None = None
    duration_seconds: float | None = None
    has_audio: bool | None = None
    mean_dbfs: float | None = None
    peak_dbfs: float | None = None
    issues: list[str]
    repair_hints: list[str]
    vision_verdict: str | None = None
