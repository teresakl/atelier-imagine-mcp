import base64
import json
import os
import re
import shlex
import subprocess
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from filelock import FileLock

from atelier_imagine_mcp.contracts import (
    CODEX_OAUTH_BASE_URL,
    PROVIDER_SPECS,
    AuthError,
    AuthStatusReport,
    OpenAIBearerToken,
    ProviderName,
    ResolvedProviderAuth,
    XaiBearerToken,
)

__all__ = [
    "OWNED_MARKER",
    "default_output_dir",
    "detect_image_extension",
    "discover_and_resolve_token",
    "extract_token_from_auth_payload",
    "inspect_auth_status",
    "owned_oauth_token_path",
    "provider_serial_lock",
    "resolve_bearer_headers",
    "resolve_provider_auth",
    "save_oauth_token_payload",
    "save_versioned_media",
]

OWNED_MARKER = "atelier-imagine-mcp"
_USER_AGENT = "AtelierImagineMCP/0.1.0"
_SLUG_RE = re.compile(r"[^a-zA-Z0-9_-]+")


def default_output_dir() -> Path:
    configured = os.environ.get("ATELIER_OUTPUT_DIR", "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    return (Path.cwd() / "atelier_outputs").resolve()


def _default_lock_dir() -> Path:
    configured = os.environ.get("ATELIER_LOCK_DIR", "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    return Path(tempfile.gettempdir()) / "atelier-imagine-mcp-locks"


def _resolve_home(home_dir: Path | None) -> Path:
    if home_dir is not None:
        return home_dir
    try:
        return Path.home()
    except RuntimeError as exc:
        raise AuthError(f"Cannot resolve home directory for OAuth discovery: {exc}") from exc


def owned_oauth_token_path(provider: ProviderName, *, home_dir: Path | None = None) -> Path:
    cfg_override = os.environ.get("ATELIER_CONFIG_DIR", "").strip()
    if cfg_override and home_dir is None:
        base = Path(cfg_override).expanduser().resolve()
    else:
        base = _resolve_home(home_dir) / ".config" / "atelier-imagine-mcp"
    return base / f"{provider}_oauth.json"


@contextmanager
def provider_serial_lock(
    provider: ProviderName,
    *,
    lock_dir: Path | None = None,
    timeout_seconds: float = 120.0,
) -> Iterator[None]:
    """Enforce single-lane (concurrency=1) per-provider execution across local processes."""
    spec = PROVIDER_SPECS[provider]
    base_dir = lock_dir if lock_dir is not None else _default_lock_dir()
    base_dir.mkdir(parents=True, exist_ok=True)
    lock_file = base_dir / f"{spec.name}.serial.lock"
    with FileLock(str(lock_file), timeout=timeout_seconds):
        yield


def _split_command_line(cmd: str) -> list[str]:
    try:
        parts = shlex.split(cmd, posix=(os.name != "nt"))
    except ValueError as exc:
        raise AuthError(f"Malformed token command syntax: {exc}") from exc
    if os.name == "nt":
        parts = [
            p[1:-1] if len(p) >= 2 and p[0] == p[-1] and p[0] in {'"', "'"} else p for p in parts
        ]
    if not parts:
        raise AuthError("Token command resolved to empty argv.")
    return parts


def _normalize_epoch_seconds(raw_exp: object) -> float | None:
    if isinstance(raw_exp, (int, float)) and not isinstance(raw_exp, bool):
        val = float(raw_exp)
        return val / 1000.0 if val > 1e11 else val
    return None


def _decode_jwt_claims(token: str) -> dict[str, object]:
    parts = token.split(".")
    if len(parts) < 2:
        return {}
    try:
        padded = parts[1] + "=" * (-len(parts[1]) % 4)
        decoded = json.loads(base64.urlsafe_b64decode(padded))
        return decoded if isinstance(decoded, dict) else {}
    except (ValueError, TypeError):
        return {}


def _extract_from_entry_dict(
    entry: dict[str, object],
) -> tuple[str, float | None, str | None] | None:
    for key in ("access_token", "access", "key"):
        val = entry.get(key)
        if isinstance(val, str) and val.strip():
            tok = val.strip()
            exp = (
                _normalize_epoch_seconds(entry.get("expires_at"))
                or _normalize_epoch_seconds(entry.get("expires_at_ms"))
                or _normalize_epoch_seconds(entry.get("expires"))
            )
            if exp is None:
                exp = _normalize_epoch_seconds(_decode_jwt_claims(tok).get("exp"))
            raw_base = entry.get("base_url")
            base_url = (
                raw_base.strip().rstrip("/")
                if isinstance(raw_base, str) and raw_base.strip()
                else None
            )
            return tok, exp, base_url
    return None


def extract_token_from_auth_payload(
    provider: ProviderName,
    payload: object,
) -> tuple[str, float | None, str | None] | None:
    """Parse OAuth/API tokens across Atelier, Pi, OpenCode, DSH, Codex/Grok CLI, and pools."""
    if not isinstance(payload, dict):
        return None
    spec = PROVIDER_SPECS[provider]

    # 1. Credential pool format: {"credential_pool": {"xai-oauth": [{"access_token": ...}]}}
    pool = payload.get("credential_pool")
    if isinstance(pool, dict):
        for alias in spec.harness_aliases:
            items = pool.get(alias)
            if isinstance(items, list):
                for item in items:
                    if isinstance(item, dict):
                        extracted = _extract_from_entry_dict(item)
                        if extracted is not None:
                            return extracted

    # 1b. Providers singleton map: {"providers": {"xai-oauth": {"tokens": {"access_token": ...}}}}
    provs = payload.get("providers")
    if isinstance(provs, dict):
        for alias in spec.harness_aliases:
            prov_entry = provs.get(alias)
            if isinstance(prov_entry, dict):
                toks = prov_entry.get("tokens")
                if isinstance(toks, dict):
                    extracted = _extract_from_entry_dict(toks)
                    if extracted is not None:
                        return extracted
        if isinstance(pool, dict):
            return None

    # 2. Codex CLI nested format: {"auth_mode": "chatgpt", "tokens": {"access_token": ...}}
    if provider == "openai":
        tokens_obj = payload.get("tokens")
        if isinstance(tokens_obj, dict):
            extracted = _extract_from_entry_dict(tokens_obj)
            if extracted is not None:
                return extracted
        raw_oai_key = payload.get("OPENAI_API_KEY")
        if isinstance(raw_oai_key, str) and raw_oai_key.strip():
            return raw_oai_key.strip(), None, None

    # 3. Multi-provider map (Pi ~/.pi/agent/auth.json, OpenCode, DSH multi-auth)
    has_provider_map_shape = any(
        isinstance(v, dict) and any(k in v for k in ("access_token", "access", "key", "type"))
        for k, v in payload.items()
        if k not in {"tokens", "providers", "credential_pool"}
    )
    if has_provider_map_shape:
        for alias in spec.harness_aliases:
            block = payload.get(alias)
            if isinstance(block, dict):
                return _extract_from_entry_dict(block)
            if isinstance(block, str) and block.strip():
                return block.strip(), None, None
        return None

    # 4. Flat single-provider file (Atelier owned, ~/.grok/auth.json, $DSH_HOME/.grok-build-auth)
    declared_provider = payload.get("provider")
    if isinstance(declared_provider, str) and declared_provider not in spec.harness_aliases:
        return None
    return _extract_from_entry_dict(payload)


def _load_and_validate_token_file(
    provider: ProviderName,
    token_path: Path,
    *,
    label: str,
) -> tuple[str, str, str | None]:
    try:
        payload = json.loads(token_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AuthError(f"Invalid OAuth file ({label}) for {provider}: {exc}") from exc

    extracted = extract_token_from_auth_payload(provider, payload)
    if extracted is None:
        raise AuthError(
            f"No credentials for '{provider}' found inside {label} ({token_path.name})."
        )
    token, expires_at, base_url = extracted
    if expires_at is not None and expires_at <= time.time():
        raise AuthError(
            f"OAuth access_token for '{provider}' in {label} has expired; "
            "refresh it in its host CLI/harness or run Atelier OAuth login."
        )
    return token, label, base_url


def _discover_token_and_base(
    provider: ProviderName,
    *,
    home_dir: Path | None = None,
    dsh_home: Path | None = None,
    source_filter: str = "auto",
) -> tuple[str, str, str | None]:
    root = _resolve_home(home_dir)
    env_dsh = os.environ.get("DSH_HOME", "").strip()
    resolved_dsh = (
        dsh_home if dsh_home is not None else (Path(env_dsh) if env_dsh else root / ".dsh")
    )
    local_app_raw = os.environ.get("LOCALAPPDATA", "").strip()
    local_app = (
        Path(local_app_raw) if local_app_raw and home_dir is None else (root / "AppData" / "Local")
    )

    candidates: list[tuple[str, Path]] = [
        ("owned_oauth", owned_oauth_token_path(provider, home_dir=root)),
    ]
    if provider == "xai":
        candidates.append(("dsh", resolved_dsh / ".grok-build-auth.json"))
        candidates.append(("dsh", resolved_dsh / "auth.json"))
        candidates.append(("grok-cli", root / ".grok" / "auth.json"))
    else:
        candidates.append(("dsh", resolved_dsh / "auth.json"))
        candidates.append(("codex-cli", root / ".codex" / "auth.json"))

    candidates.extend(
        [
            ("pi", root / ".pi" / "agent" / "auth.json"),
            ("opencode", root / ".local" / "share" / "opencode" / "auth.json"),
            ("opencode", local_app / "opencode" / "auth.json"),
            ("hermes", local_app / "hermes" / "auth.json"),
            ("hermes", root / ".hermes" / "auth.json"),
        ]
    )

    normalized_filter = source_filter.strip().lower()
    if normalized_filter not in {"", "auto"}:
        candidates = [(name, p) for name, p in candidates if name == normalized_filter]

    last_expired_err: AuthError | None = None
    for label, path in candidates:
        if not path.is_file():
            continue
        try:
            return _load_and_validate_token_file(provider, path, label=label)
        except AuthError as exc:
            if "expired" in str(exc):
                last_expired_err = exc
            continue

    if last_expired_err is not None:
        raise last_expired_err
    raise AuthError(f"No valid local OAuth store discovered for '{provider}'.")


def discover_and_resolve_token(
    provider: ProviderName,
    *,
    home_dir: Path | None = None,
    dsh_home: Path | None = None,
    source_filter: str = "auto",
) -> tuple[str, str]:
    tok, src, _ = _discover_token_and_base(
        provider, home_dir=home_dir, dsh_home=dsh_home, source_filter=source_filter
    )
    return tok, src


def _read_raw_token_and_base(provider: ProviderName) -> tuple[str, str, str | None]:
    spec = PROVIDER_SPECS[provider]

    api_key = os.environ.get(spec.api_key_env, "").strip()
    if api_key:
        return api_key, "api_key", None

    oauth_file_raw = os.environ.get(spec.oauth_file_env, "").strip()
    if oauth_file_raw:
        token_path = Path(oauth_file_raw).expanduser()
        if not token_path.is_file():
            raise AuthError(f"{spec.oauth_file_env} points to missing file: {token_path}")
        return _load_and_validate_token_file(provider, token_path, label="oauth_token_file")

    token_cmd = os.environ.get(spec.token_cmd_env, "").strip()
    if token_cmd:
        args = _split_command_line(token_cmd)
        try:
            proc = subprocess.run(
                args,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise AuthError(f"{spec.token_cmd_env} execution failed: {exc}") from exc
        if proc.returncode != 0:
            raise AuthError(f"{spec.token_cmd_env} exited with code {proc.returncode}.")
        token = proc.stdout.strip()
        if not token:
            raise AuthError(f"{spec.token_cmd_env} produced empty token output.")
        return token, "token_command", None

    # Opt-in external harness discovery ('auto', 'pi', 'dsh', 'hermes', 'opencode', etc.)
    oauth_source = os.environ.get("ATELIER_OAUTH_SOURCE", "").strip().lower()
    if oauth_source and oauth_source not in {"0", "off", "none"}:
        return _discover_token_and_base(provider, source_filter=oauth_source)
    if oauth_source not in {"0", "off", "none"}:
        try:
            owned_path = owned_oauth_token_path(provider)
        except AuthError:
            owned_path = None
        if owned_path is not None and owned_path.is_file():
            return _load_and_validate_token_file(provider, owned_path, label="owned_oauth")

    raise AuthError(
        f"No credentials configured for '{provider}'. Set {spec.api_key_env}, "
        f"{spec.oauth_file_env}, {spec.token_cmd_env}, or ATELIER_OAUTH_SOURCE=auto."
    )


def _codex_jwt_headers_and_base(
    token: str, explicit_base: str | None, default_base: str
) -> tuple[str, dict[str, str]]:
    claims = _decode_jwt_claims(token)
    auth_block = claims.get("https://api.openai.com/auth")
    extra_headers: dict[str, str] = {}
    is_codex_jwt = isinstance(auth_block, dict)
    if is_codex_jwt:
        acct = auth_block.get("chatgpt_account_id")
        if isinstance(acct, str) and acct.strip():
            extra_headers["ChatGPT-Account-ID"] = acct.strip()
        residency = auth_block.get("chatgpt_data_residency") or auth_block.get(
            "chatgpt_compute_residency"
        )
        if isinstance(residency, str) and residency.strip():
            extra_headers["x-openai-internal-codex-residency"] = residency.strip()
        extra_headers["originator"] = "codex_cli_rs"

    resolved_base = explicit_base or (CODEX_OAUTH_BASE_URL if is_codex_jwt else default_base)
    return resolved_base, extra_headers


def resolve_provider_auth(provider: ProviderName) -> ResolvedProviderAuth:
    spec = PROVIDER_SPECS[provider]
    raw_token, source, custom_base = _read_raw_token_and_base(provider)
    typed_token = XaiBearerToken(raw_token) if provider == "xai" else OpenAIBearerToken(raw_token)
    headers: dict[str, str] = {
        "Authorization": f"Bearer {typed_token}",
        "Content-Type": "application/json",
        "User-Agent": _USER_AGENT,
    }
    if provider == "openai":
        base_url, codex_extra = _codex_jwt_headers_and_base(raw_token, custom_base, spec.base_url)
        headers.update(codex_extra)
    else:
        base_url = custom_base or spec.base_url

    return ResolvedProviderAuth(
        provider=provider,
        base_url=base_url.rstrip("/"),
        source=source,
        headers=headers,
    )


def resolve_bearer_headers(provider: ProviderName) -> dict[str, str]:
    return resolve_provider_auth(provider).headers


def inspect_auth_status(provider: ProviderName) -> AuthStatusReport:
    spec = PROVIDER_SPECS[provider]
    try:
        with provider_serial_lock(provider):
            auth = resolve_provider_auth(provider)
    except AuthError as exc:
        return AuthStatusReport(
            provider=provider,
            configured=False,
            source="none",
            base_url=spec.base_url,
            detail=str(exc),
        )
    return AuthStatusReport(
        provider=provider,
        configured=True,
        source=auth.source,
        base_url=auth.base_url,
        detail=f"Ready via {auth.source} -> {auth.base_url} (serialized execution).",
    )


def save_oauth_token_payload(token_file: Path, payload: dict[str, object]) -> Path:
    token_file.parent.mkdir(parents=True, exist_ok=True)
    token_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if os.name != "nt":
        token_file.chmod(0o600)
    return token_file


def detect_image_extension(data: bytes) -> str:
    """Detect real image container format from magic bytes rather than trusting CDN URLs."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    return "png"


def save_versioned_media(
    output_dir: Path,
    *,
    subject: str,
    data: bytes,
    ext: str,
) -> Path:
    """Atomic copy-on-iterate persistence ('xb' exclusive open) — never overwrites."""
    output_dir.mkdir(parents=True, exist_ok=True)
    clean_slug = _SLUG_RE.sub("_", subject.strip().lower()).strip("_") or "media"
    clean_ext = ext.lstrip(".").lower() or "bin"
    version = 1
    while True:
        candidate = output_dir / f"{clean_slug}_v{version}.{clean_ext}"
        try:
            with candidate.open("xb") as fh:
                fh.write(data)
            return candidate
        except FileExistsError:
            version += 1
