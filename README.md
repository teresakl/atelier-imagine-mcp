# atelier-imagine-mcp

**Director-grade multimodal MCP server and Agent Skills built for Antigravity (and Codex, Grok Build, Pi, OpenCode, Claude Code, Cursor) — connecting OpenAI GPT Image (`gpt-image-2`) and xAI Grok Imagine (`grok-imagine-image-2.0` & `grok-imagine-video-1.5`).**

Antigravity already ships with native **Nano Banana (`image-generator`)**, which excels at crisp, clean surfaces, while **GPT Image 2** excels at dense narrative composition / 16-reference staging (yet often leaves mottled painterly speckling) and **Grok Imagine Video 1.5** brings keyframes to life with native stereo audio. `atelier-imagine-mcp` plugs GPT Image 2 and Grok Imagine directly into Antigravity so your agent runs a seamless **3-Stage Hybrid Studio Pipeline**:

```text
[1] atelier-imagine-mcp (GPT Image 2)     -> Dense composition, staging & <=16-ref keyframe
[2] Antigravity Native Nano Banana        -> De-mottling pass (strips GPT speckling/muddy grain while locking pose & layout)
[3] atelier-imagine-mcp (Grok Video 1.5)  -> Image-to-video with 3-phase motion, native audio & PyAV dBFS QC
```

Most image/video MCP wrappers pass raw one-line prompts straight to an API and drop temporary URLs on the floor. `atelier-imagine-mcp` turns Antigravity and other MCP-capable agents into a disciplined visual studio:

1. **Zero-Cost Director Brief Compiler (`compile_director_brief`)**: Deterministically compiles rough ideas into structured 8-axis cinematography prompts, 4-layer quantified body kinematics, 3-phase timeline audio-sync markers, training-dense **Visual Proxy** anchors, and authentic East Asian ink brushwork (with optional `watercolor_anti_muddy=True` substitution for weaker diffusion backends).
2. **First-Class Multimodal Generation & Antigravity 3-Stage Hybrid Pipeline (`generate_image` & `generate_video`)**:
   - **Flagship Antigravity Workflow**: Draft high-density narrative compositions or 16-reference boards with **OpenAI GPT Image 2** -> run a **Nano Banana de-mottling refinement pass** inside Antigravity (`image-generator`) to clear mottled surface grain while locking composition -> hand the crisp keyframe to **xAI Grok Imagine Video 1.5** (`source_image_path`) for synchronized 3-phase motion and native stereo soundscape.
   - **xAI Grok Imagine 2.0**: Text-to-image, single-image edits (`image`), and multi-reference consistency merges (`images`, **up to 5 references**, auto-pinning `resolution="2k", quality="medium"` for high reference fidelity) with strict aspect-ratio locking.
   - **xAI Grok Imagine Video (`grok-imagine-video-1.5` & `grok-imagine-video`)**: Automatic modality routing (`grok-imagine-video-1.5` for image-to-video I2V, `grok-imagine-video` for T2V and **up to 7 `reference_images`**), `last_frame` locking, `resume_request_id` zero-cost recovery, and **1 MB HTTP `Range` chunked resumable downloads** against mid-stream CDN drops.
   - **OpenAI GPT Image 2**: High-fidelity generation and multi-reference `images/edits` (**up to 16 references**, leveraging native high fidelity + `quality="high"` while omitting deprecated `gpt-image-1` `input_fidelity` flags that trigger errors on v2).
3. **Copy-on-Iterate Persistence**: Atomically saves media sequentially (`{subject}_v1.png` -> `{subject}_v2.png`), never overwriting earlier takes.
4. **Automated Audio/Frame & Vision QC (`inspect_media_qc`)**: Decodes real audio streams via PyAV (`av`) to measure true RMS/Peak dBFS loudness and frame geometry, with optional Grok/OpenAI Vision keyframe inspection (`PASS` / `FIX`).
5. **Standards-Compliant Authentication & Local Multi-Harness Support**:
   - **Standard Official API Keys**: First-class `XAI_API_KEY` and `OPENAI_API_KEY` support against official endpoints with zero hardcoded credentials.
   - **OpenAI Sign in with ChatGPT (OIDC / PKCE S256)**: Official `auth.openai.com` authorization flow using your registered public `OPENAI_OAUTH_CLIENT_ID` (`oaiapp_...`) and `chatgpt.tokens.use.direct` scope.
   - **xAI Standard PKCE & Device Code Flows (RFC 7636 / RFC 8628)**: Provide your registered `XAI_OAUTH_CLIENT_ID` and run `auth_manage(action="start_device_oauth")` — the user verifies the code on the official provider page while `complete_device_oauth` handles `authorization_pending` / `slow_down` polling and saves owner-only (`0600`) tokens under `~/.config/atelier-imagine-mcp/` with automatic refresh.
   - **Opt-In Read-Only Local CLI Reuse**: For users already signed into Grok CLI, Codex CLI, **Pi**, **DeepSeek Harness (`dsh`)**, **OpenCode**, or **Hermes**, set `ATELIER_OAUTH_SOURCE=auto` to reuse existing local credentials read-only without spawning duplicate sessions or modifying the host CLI's `refresh_token`.
   - **Single-Lane Local Execution**: Guarded by cross-process file locks (`concurrency=1` per provider) for predictable, rate-friendly local studio usage.

---

## Bundled Agent Skills (`skills/` + MCP `skill://` Resources)

Available both as standalone `SKILL.md` directories in [`skills/`](skills/) and natively over MCP via `skill://<name>` resources:

- [`skills/general-image-brief-and-qa/SKILL.md`](skills/general-image-brief-and-qa/SKILL.md) (`skill://general-image-brief-and-qa`) — **Universal foundation**: provider routing calibration (`grok-imagine-image-2.0` vs `gpt-image-2`), mechanical pose disambiguation (supine vs prone), two-subject interaction staging, flat-texture vs product-mockup guards, magic-byte format hygiene, and honest mismatch QA.
- [`skills/cinematic-director-brief/SKILL.md`](skills/cinematic-director-brief/SKILL.md) (`skill://cinematic-director-brief`) — 8-axis shot mental model, 14 shot types, focal-length & bokeh optics, 12 composition grammars, lighting setups, and platform safe-zone ratios.
- [`skills/video-motion-timeline-sync/SKILL.md`](skills/video-motion-timeline-sync/SKILL.md) (`skill://video-motion-timeline-sync`) — 4-layer quantified kinematics (amplitude/speed/frequency), 1–10 emotion gradient, 3-phase timeline audio sync, and bounded object turntable I2V inspection.
- [`skills/oriental-ink-and-mineral-art/SKILL.md`](skills/oriental-ink-and-mineral-art/SKILL.md) (`skill://oriental-ink-and-mineral-art`) — **Deep domain specialization**: 8-layer East Asian brushwork stack, Eighteen Brushstrokes & Seven-Ink lexicon, watercolor-fusion anti-muddy substitutions, negative-space white subjects, and visual proxy anchoring.

---

## Quick Start

### Installation

```bash
pip install -e ".[qc]"
```

### Option A: Antigravity Setup (`~/.gemini/config/mcp_config.json`) — Reuse Existing Local OAuth (Codex CLI / Grok CLI / Pi / DeepSeek Harness / OpenCode / Hermes)

Drop this block into Antigravity's `~/.gemini/config/mcp_config.json` (or any MCP host config) to immediately bring GPT Image 2 and Grok Imagine alongside Antigravity's native Nano Banana:

```json
{
  "mcpServers": {
    "atelier-imagine": {
      "command": "atelier-imagine-mcp",
      "env": {
        "ATELIER_OAUTH_SOURCE": "auto",
        "ATELIER_OUTPUT_DIR": "./atelier_outputs"
      }
    }
  }
}
```

### Option B: Standard API Keys or Fresh Standalone OAuth

```json
{
  "mcpServers": {
    "atelier-imagine": {
      "command": "atelier-imagine-mcp",
      "env": {
        "XAI_API_KEY": "xai-...",
        "OPENAI_API_KEY": "sk-...",
        "ATELIER_OUTPUT_DIR": "./atelier_outputs"
      }
    }
  }
}
```

*(Or omit API keys, set your registered `OPENAI_OAUTH_CLIENT_ID` (`oaiapp_...`) / `XAI_OAUTH_CLIENT_ID`, and let the agent run `auth_manage(action="start_pkce_oauth")` or `start_device_oauth` -> `complete_device_oauth` to authenticate directly into `~/.config/atelier-imagine-mcp/` — tokens stored there are picked up automatically on subsequent calls.)*

### Authentication Evaluation Order (Per Provider)

| Priority | Variable / Mechanism | Behavior |
| :--- | :--- | :--- |
| **1. API Key** | `XAI_API_KEY` / `OPENAI_API_KEY` | Direct bearer authentication against official `/v1` endpoints. |
| **2. Explicit OAuth File** | `XAI_OAUTH_TOKEN_FILE` / `OPENAI_OAUTH_TOKEN_FILE` | Auto-detects flat OAuth JSON, Pi (`access`), OpenCode, DeepSeek Harness, Codex CLI (`tokens.access_token`), or `credential_pool` schemas. |
| **3. Token Helper Command** | `XAI_TOKEN_COMMAND` / `OPENAI_TOKEN_COMMAND` | Runs a local command printing a single bearer token to `stdout`. |
| **4. Multi-Harness Discovery** | `ATELIER_OAUTH_SOURCE=auto` (or specific name) | Read-only discovery across Atelier owned cache (`~/.config/atelier-imagine-mcp/`), DeepSeek Harness (`$DSH_HOME`), Grok/Codex CLI, Pi (`~/.pi/agent/auth.json`), OpenCode, and `credential_pool` stores. |

---

## Exposed MCP Tools

| Tool | Purpose |
| :--- | :--- |
| `auth_manage` | Inspect `xai` / `openai` readiness, or run standalone S256 PKCE (`start_pkce_oauth` / `complete_pkce_oauth`) or headless Device OAuth (`start_device_oauth` / `complete_device_oauth`). |
| `compile_director_brief` | Compile rough subject + mood + style into a structured image or 3-phase video prompt locally at zero token cost. |
| `generate_image` | Generate or edit images with `grok-imagine-image-2.0` (<=5 refs) or `gpt-image-2` (<=16 refs) with high-fidelity tuning and versioned saving. |
| `generate_video` | Generate T2V, I2V, or <=7-ref R2V clips on xAI, or resume a completed `request_id` via 1 MB HTTP `Range` chunked downloads. |
| `inspect_media_qc` | Verify video/image dimensions, real audio RMS/Peak dBFS via PyAV, and optional Vision director review. |

---

## Verification & Development

```bash
python -m unittest discover -s tests -v
ruff check .
basedpyright src
```

## License

MIT © 2026 teresakl
