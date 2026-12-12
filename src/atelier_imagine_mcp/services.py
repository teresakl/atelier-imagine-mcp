import asyncio
import base64
import hashlib
import json
import math
import mimetypes
import os
import secrets
import struct
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode

import httpx

from atelier_imagine_mcp.contracts import (
    PROVIDER_SPECS,
    AuthError,
    ImageGenerationResult,
    MediaQCReport,
    OAuthDeviceStartResult,
    OAuthPKCEStartResult,
    ProviderName,
    VideoGenerationResult,
)
from atelier_imagine_mcp.storage import (
    OWNED_MARKER,
    default_output_dir,
    detect_image_extension,
    owned_oauth_token_path,
    provider_serial_lock,
    resolve_provider_auth,
    save_oauth_token_payload,
    save_versioned_media,
)

__all__ = [
    "download_media_resumable",
    "exchange_pkce_authorization_code",
    "generate_image_media",
    "generate_video_media",
    "inspect_media_file",
    "poll_oauth_device_token",
    "refresh_owned_oauth_if_needed",
    "start_oauth_device_flow",
    "start_pkce_oauth_flow",
]

_OPENAI_SIZE_MAP: dict[str, str] = {
    "1:1": "1024x1024",
    "16:9": "1536x1024",
    "3:2": "1536x1024",
    "4:3": "1536x1024",
    "9:16": "1024x1536",
    "2:3": "1024x1536",
    "3:4": "1024x1536",
}
_CONTAINER_BOXES = {b"moov", b"trak", b"mdia", b"minf", b"stbl"}


@asynccontextmanager
async def _http_session(
    http_client: httpx.AsyncClient | None,
    *,
    timeout: float,
) -> AsyncIterator[httpx.AsyncClient]:
    if http_client is not None:
        yield http_client
        return
    req_timeout = httpx.Timeout(timeout, connect=30.0, read=timeout)
    async with httpx.AsyncClient(timeout=req_timeout, follow_redirects=True) as owned:
        yield owned


async def download_media_resumable(
    client: httpx.AsyncClient,
    url: str,
    *,
    chunk_window: int = 1024 * 1024,
    max_attempts: int = 12,
    retry_delay: float = 0.5,
) -> bytes:
    """Download media in bounded HTTP Range windows with raw-packet buffering against drops."""
    buf = bytearray()
    expected_total: int | None = None
    stalls = 0
    while stalls < max_attempts:
        start_pos = len(buf)
        end_pos = start_pos + chunk_window - 1
        req_headers = {
            "User-Agent": "AtelierImagineMCP/0.1.0",
            "Range": f"bytes={start_pos}-{end_pos}",
        }
        dl_timeout = httpx.Timeout(60.0, connect=20.0, read=25.0)
        try:
            async with client.stream(
                "GET", url, headers=req_headers, timeout=dl_timeout
            ) as resp:
                if resp.status_code == 200:
                    # Server ignored Range header; stream entire body once
                    buf.clear()
                    cl = resp.headers.get("Content-Length")
                    if cl and cl.isdigit():
                        expected_total = int(cl)
                    async for raw_chunk in resp.aiter_bytes():
                        buf.extend(raw_chunk)
                    if expected_total is None or len(buf) >= expected_total:
                        return bytes(buf)
                elif resp.status_code == 206:
                    cr = resp.headers.get("Content-Range", "")
                    if "/" in cr and cr.rsplit("/", 1)[-1].isdigit():
                        expected_total = int(cr.rsplit("/", 1)[-1])
                    async for raw_chunk in resp.aiter_bytes():
                        buf.extend(raw_chunk)
                    if expected_total is not None and len(buf) >= expected_total:
                        return bytes(buf)
                    if len(buf) == start_pos:
                        return bytes(buf)
                    stalls = 0
                    continue
                elif resp.status_code == 416 and len(buf) > 0:
                    return bytes(buf)
                else:
                    resp.raise_for_status()
        except (httpx.TransportError, httpx.TimeoutException) as exc:
            if len(buf) > start_pos:
                stalls = 0
                continue
            stalls += 1
            if stalls >= max_attempts:
                raise RuntimeError(
                    f"Media download from {url} stalled after {max_attempts} retries "
                    f"(buffered {len(buf)} bytes): {type(exc).__name__}: {exc}"
                ) from exc
            await asyncio.sleep(retry_delay)
    return bytes(buf)


def _file_to_data_uri(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Media reference file not found: {path}")
    mime, _ = mimetypes.guess_type(str(path))
    media_mime = mime or "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{media_mime};base64,{encoded}"


def _resolve_oauth_client_id(provider: ProviderName, explicit_id: str | None) -> str:
    spec = PROVIDER_SPECS[provider]
    if explicit_id and explicit_id.strip():
        return explicit_id.strip()
    if spec.oauth_client_id_env:
        env_val = os.environ.get(spec.oauth_client_id_env, "").strip()
        if env_val:
            return env_val
    hint = f" or set {spec.oauth_client_id_env}" if spec.oauth_client_id_env else ""
    raise AuthError(f"Explicit OAuth client_id is required (pass client_id{hint}).")


def start_pkce_oauth_flow(
    *,
    provider: ProviderName = "xai",
    client_id: str | None = None,
    redirect_uri: str = "http://127.0.0.1:54621/callback",
    scope: str | None = None,
) -> OAuthPKCEStartResult:
    """Build RFC 7636 S256 PKCE authorization URL for users without existing local OAuth."""
    spec = PROVIDER_SPECS[provider]
    if spec.oauth_authorize_url is None:
        raise AuthError(f"Provider '{provider}' does not expose a public OAuth authorize URL.")
    resolved_client_id = _resolve_oauth_client_id(provider, client_id)
    resolved_scope = scope.strip() if scope and scope.strip() else spec.oauth_default_scope

    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    state = secrets.token_urlsafe(24)

    query = urlencode(
        {
            "response_type": "code",
            "client_id": resolved_client_id,
            "redirect_uri": redirect_uri,
            "scope": resolved_scope,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
    )
    return OAuthPKCEStartResult(
        provider=provider,
        authorize_url=f"{spec.oauth_authorize_url}?{query}",
        redirect_uri=redirect_uri,
        state=state,
        code_verifier=verifier,
    )


async def exchange_pkce_authorization_code(
    *,
    provider: ProviderName = "xai",
    client_id: str | None = None,
    code: str,
    code_verifier: str,
    redirect_uri: str = "http://127.0.0.1:54621/callback",
    token_output_file: Path | None = None,
    home_dir: Path | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> Path:
    spec = PROVIDER_SPECS[provider]
    if spec.oauth_token_url is None:
        raise AuthError(f"Provider '{provider}' does not expose a public OAuth token endpoint.")
    resolved_client_id = _resolve_oauth_client_id(provider, client_id)
    dest = token_output_file or owned_oauth_token_path(provider, home_dir=home_dir)

    async with _http_session(http_client, timeout=30.0) as client:
        with provider_serial_lock(provider):
            resp = await client.post(
                spec.oauth_token_url,
                data={
                    "grant_type": "authorization_code",
                    "code": code.strip(),
                    "redirect_uri": redirect_uri,
                    "client_id": resolved_client_id,
                    "code_verifier": code_verifier.strip(),
                },
            )
            resp.raise_for_status()
            payload = resp.json()
            if not isinstance(payload, dict) or not isinstance(payload.get("access_token"), str):
                keys = (
                    sorted(payload.keys()) if isinstance(payload, dict) else type(payload).__name__
                )
                raise AuthError(f"PKCE token response missing string access_token (keys={keys}).")
            expires_in = payload.get("expires_in")
            if isinstance(expires_in, (int, float)):
                payload["expires_at"] = time.time() + float(expires_in) - 60.0
            payload["owned_by"] = OWNED_MARKER
            payload["provider"] = provider
            payload["client_id"] = resolved_client_id
            return save_oauth_token_payload(dest, payload)


async def refresh_owned_oauth_if_needed(
    provider: ProviderName,
    *,
    home_dir: Path | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> str | None:
    """Refresh ONLY Atelier-owned OAuth files; never mutates external CLI/Harness auth files."""
    spec = PROVIDER_SPECS[provider]
    if spec.oauth_token_url is None:
        return None
    if home_dir is None and any(
        os.environ.get(k, "").strip()
        for k in (spec.api_key_env, spec.oauth_file_env, spec.token_cmd_env)
    ):
        return None
    try:
        owned_file = owned_oauth_token_path(provider, home_dir=home_dir)
    except RuntimeError:
        return None
    if not owned_file.is_file():
        return None

    async with _http_session(http_client, timeout=30.0) as client:
        with provider_serial_lock(provider):
            try:
                payload = json.loads(owned_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return None
            if not isinstance(payload, dict) or payload.get("owned_by") != OWNED_MARKER:
                return None
            exp = payload.get("expires_at")
            if isinstance(exp, (int, float)) and float(exp) > time.time() + 30.0:
                tok = payload.get("access_token")
                return tok if isinstance(tok, str) else None

            refresh_tok = payload.get("refresh_token")
            saved_cid = payload.get("client_id")
            if not isinstance(refresh_tok, str) or not refresh_tok.strip():
                return None
            resolved_cid = _resolve_oauth_client_id(
                provider, saved_cid if isinstance(saved_cid, str) else None
            )
            resp = await client.post(
                spec.oauth_token_url,
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": refresh_tok.strip(),
                    "client_id": resolved_cid,
                },
            )
            resp.raise_for_status()
            fresh = resp.json()
            if not isinstance(fresh, dict) or not isinstance(fresh.get("access_token"), str):
                raise AuthError("Owned OAuth refresh response lacked string access_token.")
            payload["access_token"] = fresh["access_token"]
            if isinstance(fresh.get("refresh_token"), str):
                payload["refresh_token"] = fresh["refresh_token"]
            expires_in = fresh.get("expires_in")
            if isinstance(expires_in, (int, float)):
                payload["expires_at"] = time.time() + float(expires_in) - 60.0
            save_oauth_token_payload(owned_file, payload)
            return str(fresh["access_token"])


async def start_oauth_device_flow(
    *,
    provider: ProviderName = "xai",
    client_id: str | None = None,
    scope: str = "openid profile email offline_access",
    http_client: httpx.AsyncClient | None = None,
) -> OAuthDeviceStartResult:
    spec = PROVIDER_SPECS[provider]
    if spec.oauth_device_url is None:
        raise AuthError(f"Provider '{provider}' does not expose a public OAuth device endpoint.")
    resolved_client_id = _resolve_oauth_client_id(provider, client_id)

    async with _http_session(http_client, timeout=30.0) as client:
        with provider_serial_lock(provider):
            resp = await client.post(
                spec.oauth_device_url,
                data={"client_id": resolved_client_id, "scope": scope},
            )
            resp.raise_for_status()
            data = resp.json()
            return OAuthDeviceStartResult(
                provider=provider,
                verification_uri=str(data["verification_uri"]),
                user_code=str(data["user_code"]),
                device_code=str(data["device_code"]),
                expires_in=int(data.get("expires_in", 600)),
                interval=int(data.get("interval", 5)),
            )


async def poll_oauth_device_token(
    *,
    provider: ProviderName = "xai",
    client_id: str | None = None,
    device_code: str,
    poll_interval_seconds: float = 5.0,
    timeout_seconds: float = 300.0,
    token_output_file: Path | None = None,
    home_dir: Path | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> Path:
    """Poll RFC 8628 device token endpoint until user completes verification or timeout."""
    spec = PROVIDER_SPECS[provider]
    if spec.oauth_token_url is None:
        raise AuthError(f"Provider '{provider}' does not expose a public OAuth token endpoint.")
    resolved_client_id = _resolve_oauth_client_id(provider, client_id)
    dest = token_output_file or owned_oauth_token_path(provider, home_dir=home_dir)
    interval = max(0.01, float(poll_interval_seconds))
    slow_down_step = 5.0 if interval >= 1.0 else interval
    deadline = time.monotonic() + max(0.1, float(timeout_seconds))

    async with _http_session(http_client, timeout=30.0) as client:
        while True:
            with provider_serial_lock(provider):
                resp = await client.post(
                    spec.oauth_token_url,
                    data={
                        "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                        "device_code": device_code,
                        "client_id": resolved_client_id,
                    },
                )
            if resp.status_code == 400:
                err_payload = resp.json() if resp.content else {}
                err_code = err_payload.get("error") if isinstance(err_payload, dict) else None
                if err_code in {"authorization_pending", "slow_down"}:
                    if err_code == "slow_down":
                        interval = min(interval + slow_down_step, 30.0)
                    if time.monotonic() >= deadline:
                        raise AuthError(
                            f"Device OAuth authorization timed out after {timeout_seconds:.0f}s."
                        )
                    await asyncio.sleep(interval)
                    continue
                if isinstance(err_code, str) and err_code:
                    raise AuthError(f"Device OAuth authorization rejected: {err_code}.")
            resp.raise_for_status()
            payload = resp.json()
            if not isinstance(payload, dict) or not isinstance(payload.get("access_token"), str):
                keys = (
                    sorted(payload.keys()) if isinstance(payload, dict) else type(payload).__name__
                )
                raise AuthError(f"Token response missing string access_token (keys={keys}).")
            expires_in = payload.get("expires_in")
            if isinstance(expires_in, (int, float)):
                payload["expires_at"] = time.time() + float(expires_in) - 60.0
            payload["owned_by"] = OWNED_MARKER
            payload["provider"] = provider
            payload["client_id"] = resolved_client_id
            with provider_serial_lock(provider):
                return save_oauth_token_payload(dest, payload)


async def generate_image_media(
    *,
    provider: ProviderName,
    prompt: str,
    subject: str = "image",
    model: str | None = None,
    aspect_ratio: str = "1:1",
    n: int = 1,
    reference_image_paths: list[Path] | None = None,
    high_reference_fidelity: bool = False,
    output_dir: Path | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> ImageGenerationResult:
    spec = PROVIDER_SPECS[provider]
    active_model = model or spec.default_image_model
    target_dir = output_dir if output_dir is not None else default_output_dir()

    refs = reference_image_paths or []
    if len(refs) > spec.max_image_references:
        raise ValueError(
            f"Provider '{provider}' ({active_model}) supports up to "
            f"{spec.max_image_references} reference images; got {len(refs)}."
        )

    endpoint_path = spec.image_edit_path if refs else spec.image_gen_path

    if provider == "xai":
        body: dict[str, object] = {
            "model": active_model,
            "prompt": prompt,
            "n": n,
            "aspect_ratio": aspect_ratio,
            "response_format": "b64_json",
        }
        if refs and high_reference_fidelity:
            body["resolution"] = "2k"
            body["quality"] = "medium"
        if len(refs) == 1:
            body["image"] = {"type": "image_url", "url": _file_to_data_uri(refs[0])}
        elif len(refs) > 1:
            body["images"] = [{"type": "image_url", "url": _file_to_data_uri(p)} for p in refs]
    else:
        quality_tier = "high" if high_reference_fidelity else "medium"
        body = {
            "model": active_model,
            "prompt": prompt,
            "n": n,
            "quality": quality_tier,
            "size": _OPENAI_SIZE_MAP.get(aspect_ratio, "1024x1024"),
            "background": "opaque",
        }
        if refs:
            body["images"] = [{"image_url": _file_to_data_uri(p)} for p in refs]
            if high_reference_fidelity and active_model.startswith("gpt-image-1"):
                body["input_fidelity"] = "high"

    async with _http_session(http_client, timeout=180.0) as client:
        await refresh_owned_oauth_if_needed(provider, http_client=client)
        with provider_serial_lock(provider):
            auth = resolve_provider_auth(provider)
            req_headers = dict(auth.headers)
            if "chatgpt.com/backend-api/codex" in auth.base_url:
                req_headers["x-codex-image-turn-id"] = str(uuid.uuid4())
            url = f"{auth.base_url}{endpoint_path}"
            resp = await client.post(url, headers=req_headers, json=body)
            resp.raise_for_status()
            payload = resp.json()

            items = payload.get("data")
            if not isinstance(items, list) or not items:
                raise RuntimeError(f"Unexpected empty image response from {provider}.")

            saved_paths: list[str] = []
            revised_prompt: str | None = None
            for item in items:
                if not isinstance(item, dict):
                    raise RuntimeError("Malformed image item in provider response.")
                if isinstance(item.get("revised_prompt"), str) and revised_prompt is None:
                    revised_prompt = item["revised_prompt"]
                b64_val = item.get("b64_json")
                if isinstance(b64_val, str) and b64_val:
                    img_bytes = base64.b64decode(b64_val)
                elif isinstance(item.get("url"), str) and item["url"]:
                    img_bytes = await download_media_resumable(client, item["url"])
                else:
                    raise RuntimeError("Image item has neither b64_json nor url.")

                true_ext = detect_image_extension(img_bytes)
                saved = save_versioned_media(
                    target_dir, subject=subject, data=img_bytes, ext=true_ext
                )
                saved_paths.append(str(saved))

            return ImageGenerationResult(
                provider=provider,
                model=active_model,
                saved_paths=saved_paths,
                revised_prompt=revised_prompt,
            )


async def generate_video_media(
    *,
    provider: ProviderName = "xai",
    prompt: str,
    subject: str = "video",
    model: str | None = None,
    source_image_path: Path | None = None,
    last_frame_path: Path | None = None,
    reference_image_paths: list[Path] | None = None,
    resume_request_id: str | None = None,
    duration_seconds: int = 5,
    aspect_ratio: str = "16:9",
    resolution: str = "720p",
    poll_interval_seconds: float = 3.0,
    max_polls: int = 80,
    output_dir: Path | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> VideoGenerationResult:
    spec = PROVIDER_SPECS[provider]
    if (
        spec.default_video_model is None
        or spec.video_gen_path is None
        or spec.video_status_path_template is None
    ):
        raise ValueError(
            f"Provider '{provider}' does not support video generation "
            "(OpenAI Sora API was retired in September 2026; use provider='xai')."
        )

    v_refs = reference_image_paths or []
    if len(v_refs) > spec.max_video_references:
        raise ValueError(
            f"Provider '{provider}' video generation supports up to "
            f"{spec.max_video_references} reference images; got {len(v_refs)}."
        )
    if source_image_path is not None and v_refs:
        raise ValueError("source_image_path and reference_image_paths cannot be combined on xAI.")

    # grok-imagine-video-1.5 is I2V-only; T2V and R2V require grok-imagine-video
    if model:
        active_model = model
    elif source_image_path is not None:
        active_model = spec.default_video_model
    else:
        active_model = spec.default_text_video_model or spec.default_video_model

    effective_duration = min(duration_seconds, 10) if v_refs else duration_seconds
    target_dir = output_dir if output_dir is not None else default_output_dir()

    body: dict[str, object] = {
        "model": active_model,
        "prompt": prompt,
        "duration": effective_duration,
        "aspect_ratio": aspect_ratio,
        "resolution": resolution,
    }
    if source_image_path is not None:
        body["image"] = {"url": _file_to_data_uri(source_image_path)}
    if last_frame_path is not None:
        body["last_frame"] = {"url": _file_to_data_uri(last_frame_path)}
    if v_refs:
        body["reference_images"] = [{"url": _file_to_data_uri(p)} for p in v_refs]

    async with _http_session(http_client, timeout=180.0) as client:
        await refresh_owned_oauth_if_needed(provider, http_client=client)
        with provider_serial_lock(provider):
            auth = resolve_provider_auth(provider)
            if resume_request_id and resume_request_id.strip():
                request_id = resume_request_id.strip()
            else:
                post_url = f"{auth.base_url}{spec.video_gen_path}"
                resp = await client.post(
                    post_url,
                    headers={**auth.headers, "x-idempotency-key": str(uuid.uuid4())},
                    json=body,
                )
                resp.raise_for_status()
                init_data = resp.json()
                raw_id = init_data.get("request_id") or init_data.get("id")
                if not isinstance(raw_id, str) or not raw_id:
                    raise RuntimeError("Video generation response missing request_id.")
                request_id = raw_id

            status_path = spec.video_status_path_template.format(request_id=request_id)
            status_url = f"{auth.base_url}{status_path}"
            consecutive_net_errors = 0
            for poll_idx in range(1, max_polls + 1):
                try:
                    poll_resp = await client.get(status_url, headers=auth.headers)
                    if poll_resp.status_code in {502, 503, 504}:
                        raise httpx.RemoteProtocolError(
                            f"Transient HTTP {poll_resp.status_code} during status poll"
                        )
                    poll_resp.raise_for_status()
                except httpx.TransportError as exc:
                    consecutive_net_errors += 1
                    if consecutive_net_errors >= 5:
                        raise RuntimeError(
                            f"Video request {request_id} lost connection while polling "
                            f"(retry via resume_request_id='{request_id}'): {exc}"
                        ) from exc
                    await asyncio.sleep(poll_interval_seconds)
                    continue
                consecutive_net_errors = 0
                state_data = poll_resp.json()
                status = str(state_data.get("status", "")).lower()
                if status in {"done", "completed", "succeeded"}:
                    video_obj = state_data.get("video")
                    video_url = (
                        video_obj.get("url")
                        if isinstance(video_obj, dict)
                        else state_data.get("url")
                    )
                    if not isinstance(video_url, str) or not video_url:
                        raise RuntimeError(
                            f"Completed video {request_id} response lacks download url."
                        )
                    try:
                        vid_bytes = await download_media_resumable(client, video_url)
                    except (httpx.HTTPError, RuntimeError) as exc:
                        raise RuntimeError(
                            f"Video {request_id} download failed "
                            f"(retry via resume_request_id='{request_id}'): {exc}"
                        ) from exc
                    saved = save_versioned_media(
                        target_dir,
                        subject=subject,
                        data=vid_bytes,
                        ext="mp4",
                    )
                    return VideoGenerationResult(
                        provider=provider,
                        model=active_model,
                        request_id=request_id,
                        saved_path=str(saved),
                        video_url=video_url,
                        polls=poll_idx,
                    )
                if status in {"failed", "error", "cancelled", "rejected"}:
                    raise RuntimeError(f"Video generation {request_id} failed ({status}).")
                await asyncio.sleep(poll_interval_seconds)

            raise TimeoutError(
                f"Video request {request_id} timed out after {max_polls} polls "
                f"(retry via resume_request_id='{request_id}')."
            )


async def _run_vision_check(
    *,
    provider: ProviderName,
    data_uri: str,
    qc_focus: str,
    http_client: httpx.AsyncClient | None = None,
) -> str:
    spec = PROVIDER_SPECS[provider]
    body = {
        "model": spec.default_vision_model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Inspect this generated frame as a strict film & art director. "
                            "Check border cropping, hand/facial anatomy, lighting coherence, "
                            f"and focus: {qc_focus}. Reply concisely starting with PASS or FIX."
                        ),
                    },
                    {"type": "image_url", "image_url": {"url": data_uri}},
                ],
            }
        ],
        "temperature": 0.1,
    }
    async with _http_session(http_client, timeout=60.0) as client:
        await refresh_owned_oauth_if_needed(provider, http_client=client)
        with provider_serial_lock(provider):
            auth = resolve_provider_auth(provider)
            chat_url = f"{auth.base_url}{spec.chat_vision_path}"
            resp = await client.post(chat_url, headers=auth.headers, json=body)
            resp.raise_for_status()
            payload = resp.json()
            return str(payload["choices"][0]["message"]["content"]).strip()


def _parse_mp4_handlers(raw: bytes) -> tuple[bool, set[bytes]]:
    """Parse ISO BMFF / MP4 box tree to verify container headers and handler track types."""
    has_ftyp = False
    has_moov = False
    handlers: set[bytes] = set()

    def walk(buf: bytes, start: int, end: int, depth: int) -> bool:
        nonlocal has_ftyp, has_moov
        pos = start
        while pos + 8 <= end:
            size, btype = struct.unpack(">I4s", buf[pos : pos + 8])
            header_len = 8
            if size == 1:
                if pos + 16 > end:
                    return False
                size = struct.unpack(">Q", buf[pos + 8 : pos + 16])[0]
                header_len = 16
            elif size == 0:
                size = end - pos
            if size < header_len or pos + size > end:
                return False
            if depth == 0 and btype == b"ftyp":
                has_ftyp = True
            elif depth == 0 and btype == b"moov":
                has_moov = True
            if btype == b"hdlr" and size >= header_len + 12:
                handlers.add(buf[pos + header_len + 8 : pos + header_len + 12])
            elif btype in _CONTAINER_BOXES:
                if not walk(buf, pos + header_len, pos + size, depth + 1):
                    return False
            pos += size
        return pos == end

    ok = len(raw) >= 16 and walk(raw, 0, len(raw), 0)
    return (ok and has_ftyp and has_moov), handlers


def _inspect_video_sync(path: Path, *, require_audio: bool) -> tuple[MediaQCReport, bytes | None]:
    issues: list[str] = []
    hints: list[str] = []
    try:
        import av  # type: ignore[import-not-found]
        import numpy as np  # type: ignore[import-not-found]
        from PIL import Image
    except ImportError:
        raw = path.read_bytes()
        valid_mp4, handlers = _parse_mp4_handlers(raw)
        has_video = b"vide" in handlers
        has_soun = b"soun" in handlers
        if not valid_mp4 or not has_video:
            issues.append("Invalid or corrupt MP4 container (missing ftyp/moov/vide track atoms).")
        if require_audio and not has_soun:
            issues.append("No audio track ('soun' handler) detected in MP4 container.")
            hints.append("Describe 3 distinct timeline phases so audio synthesis triggers.")
        return (
            MediaQCReport(
                media_path=str(path),
                media_type="video",
                backend_used="mp4_atom_fallback",
                passed=(len(issues) == 0),
                has_audio=has_soun,
                issues=issues,
                repair_hints=hints,
            ),
            None,
        )

    container = av.open(str(path))
    try:
        v_streams = list(container.streams.video)
        a_streams = list(container.streams.audio)
        if not v_streams:
            raise RuntimeError(f"File contains no decodable video stream: {path}")

        vs = v_streams[0]
        width, height = int(vs.width), int(vs.height)
        duration = (
            float(vs.duration * vs.time_base)
            if vs.duration is not None and vs.time_base is not None
            else (float(container.duration) / 1_000_000.0 if container.duration else None)
        )

        mid_png: bytes | None = None
        for idx, frame in enumerate(container.decode(video=0)):
            if idx == 0 or idx == 10:
                img = Image.fromarray(frame.to_ndarray(format="rgb24"))
                buf = BytesIO()
                img.save(buf, format="PNG")
                mid_png = buf.getvalue()
            if idx >= 10:
                break

        has_audio = len(a_streams) > 0
        mean_dbfs: float | None = None
        peak_dbfs: float | None = None

        if has_audio:
            container.seek(0)
            sum_sq = 0.0
            total_count = 0
            peak = 0.0
            for a_frame in container.decode(audio=0):
                raw_arr = a_frame.to_ndarray()
                arr = raw_arr.astype(np.float64)
                if np.issubdtype(raw_arr.dtype, np.integer):
                    info = np.iinfo(str(raw_arr.dtype))
                    arr = arr / float(max(abs(info.min), info.max))
                sum_sq += float(np.sum(arr * arr))
                total_count += arr.size
                frame_peak = float(np.max(np.abs(arr))) if arr.size else 0.0
                if frame_peak > peak:
                    peak = frame_peak

            if total_count > 0 and sum_sq > 0.0:
                rms = math.sqrt(sum_sq / total_count)
                mean_dbfs = round(20.0 * math.log10(max(rms, 1e-9)), 2)
                peak_dbfs = round(20.0 * math.log10(max(peak, 1e-9)), 2)
            else:
                mean_dbfs = -99.0
                peak_dbfs = -99.0

        if require_audio and not has_audio:
            issues.append("Audio stream missing from video container.")
            hints.append(
                "Ensure 3 distinct visible action phases "
                "('begins with', 'around the middle', 'then settles into')."
            )
        elif has_audio and mean_dbfs is not None and mean_dbfs < -45.0:
            issues.append(f"Audio silent or too quiet ({mean_dbfs} dBFS; target >= -45 dBFS).")
            hints.append("Normalize loudness in post-processing instead of adding volume words.")

        return (
            MediaQCReport(
                media_path=str(path),
                media_type="video",
                backend_used="pyav",
                passed=(len(issues) == 0),
                width=width,
                height=height,
                duration_seconds=round(duration, 2) if duration is not None else None,
                has_audio=has_audio,
                mean_dbfs=mean_dbfs,
                peak_dbfs=peak_dbfs,
                issues=issues,
                repair_hints=hints,
            ),
            mid_png,
        )
    finally:
        container.close()


async def inspect_media_file(
    media_path: Path,
    *,
    require_audio: bool = False,
    vision_provider: ProviderName | None = None,
    vision_focus: str = "portrait likeness, natural hands, clean composition",
    http_client: httpx.AsyncClient | None = None,
) -> MediaQCReport:
    if not media_path.is_file():
        raise FileNotFoundError(f"Media file not found: {media_path}")

    suffix = media_path.suffix.lower()
    if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
        from PIL import Image

        with Image.open(media_path) as img:
            width, height = img.size
        issues: list[str] = []
        hints: list[str] = []
        if width < 64 or height < 64:
            issues.append(f"Image resolution unexpectedly tiny ({width}x{height}).")
            hints.append("Request 1K/2K or >=1024px output resolution.")

        verdict: str | None = None
        if vision_provider is not None:
            verdict = await _run_vision_check(
                provider=vision_provider,
                data_uri=_file_to_data_uri(media_path),
                qc_focus=vision_focus,
                http_client=http_client,
            )
            if verdict.upper().startswith("FIX"):
                issues.append(f"Vision director flagged frame: {verdict}")

        return MediaQCReport(
            media_path=str(media_path),
            media_type="image",
            backend_used="pillow",
            passed=(len(issues) == 0),
            width=width,
            height=height,
            issues=issues,
            repair_hints=hints,
            vision_verdict=verdict,
        )

    report, mid_png = await asyncio.to_thread(
        _inspect_video_sync,
        media_path,
        require_audio=require_audio,
    )
    if vision_provider is not None:
        updated_issues = list(report.issues)
        video_verdict: str | None = None
        if mid_png is None:
            updated_issues.append(
                "Cannot execute requested Vision QC: no decodable video frame extracted "
                "(install 'av' extra for frame decoding)."
            )
        else:
            b64_frame = base64.b64encode(mid_png).decode("ascii")
            video_verdict = await _run_vision_check(
                provider=vision_provider,
                data_uri=f"data:image/png;base64,{b64_frame}",
                qc_focus=vision_focus,
                http_client=http_client,
            )
            if video_verdict.upper().startswith("FIX"):
                updated_issues.append(f"Vision director flagged keyframe: {video_verdict}")
        report = report.model_copy(
            update={
                "vision_verdict": video_verdict,
                "issues": updated_issues,
                "passed": len(updated_issues) == 0,
            }
        )
    return report
