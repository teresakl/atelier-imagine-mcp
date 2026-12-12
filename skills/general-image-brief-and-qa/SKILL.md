---
name: general-image-brief-and-qa
description: "Universal story-driven image generation workflow, provider routing calibration, mechanical pose disambiguation, multi-subject interaction staging, flat-texture vs mockup guards, and rigorous post-generation visual QA."
version: 1.1.0
license: MIT
---

# General Image Brief Construction & Visual QA

Use this skill as the **universal foundation** whenever planning, generating, editing, or auditing still images across any style (photorealistic, editorial, illustration, UI/stationery assets, posters, or specialized art branches). Aesthetic beauty never excuses a broken pose, drifted character anchor, invented stranger face, or mislabeled file format.

---

## 1. Provider & Resolution Routing Calibration

Choose backends by observed structural behavior rather than assuming higher sharpness equals better anatomy:

| Backend | Max Reference Images | Fidelity / Precision Controls | Best Default Use Cases |
| :--- | :--- | :--- | :--- |
| **xAI Grok Imagine (`grok-imagine-image-2.0`)** | **Up to 5** (`image` for 1, `images` for 2–5) | Pin **`resolution="2k"` + `quality="medium"`** (`auto` falls back to `low` on generations); strong limb/paw contact geometry | Character continuity, multi-subject physical interaction, reference-anchored edits |
| **OpenAI GPT Image (`gpt-image-2`)** | **Up to 16** (`images` array) | High reference fidelity is **always-on natively** in `gpt-image-2` (**omit** legacy `input_fidelity` or API rejects/ignores; use **`quality="high"`** for multi-ref scenes; only legacy `gpt-image-1.x` uses `input_fidelity="high"`) | Multi-sheet character/prop boards (6–16 refs), high-detail portraits, typography posters |
| **Antigravity Native Nano Banana (`image-generator`)** | Native host reference edit | Clean surface refinement pass without API setup inside Antigravity | **De-mottling / clean-finish pass** after GPT Image 2 to strip painterly speckling & warm muddy grain while preserving GPT's superior staging |

### Three-Stage Antigravity Hybrid Pipeline (GPT Draft -> Banana De-Mottling -> Grok I2V)
`gpt-image-2` delivers best-in-class narrative staging, multi-subject composition, and 16-reference layout control, **but** frequently leaves mottled painterly speckling, warm yellowish haze, or noisy surface grain on illustrations and clean editorial renders. When running inside **Antigravity**, chain `atelier-imagine-mcp` with Antigravity's built-in **Nano Banana (`image-generator`)**:

1. **Stage 1 — Structural Composition (`atelier-imagine-mcp` -> `gpt-image-2`)**:
   Compile the brief via `compile_director_brief` and generate the dense narrative keyframe or multi-reference composition via `generate_image(provider="openai")`.
2. **Stage 2 — Surface De-Mottling Refinement (Antigravity Native Nano Banana / `image-generator`)**:
   Feed the saved GPT Image 2 keyframe into Antigravity's native `image-generator` (Nano Banana) as the sole locked reference with an explicit preservation + de-mottling brief:
   `Use the attached image as a strict composition, pose, expression, and lighting lock. Eliminate mottled painterly speckling, muddy warm-yellow color cast, and noisy canvas grain; re-render clean translucent gradients, crisp edge clarity, balanced neutral-luminous color separation, and refined surface finish. Do NOT alter anatomy, hand/paw geometry, framing, or background layout.`
3. **Stage 3 — Motion & Native Audio (`atelier-imagine-mcp` -> `grok-imagine-video-1.5`)**:
   Pass the Banana-cleaned keyframe straight to `generate_video(provider="xai", source_image_path=...)` with a 3-phase timeline brief, then verify dimensions and dBFS loudness with `inspect_media_qc`.

### Maximizing Reference Precision (Anti-Cross-Bleed Protocol)
1. **Explicit Per-Index Role Binding**: Adding more reference images degrades likeness if roles are left implicit (the model averages faces across all uploaded photos). Bind every index explicitly:
   `Reference Image 1 strictly governs facial bone structure, hair color, and eye color ONLY; Reference Image 2 governs coat silhouette and fabric texture ONLY; Reference Image 3 governs lighting palette ONLY — do NOT blend facial features from Reference 2 or 3.`
2. **Pre-Crop Non-Identity References**: When Reference 2 is a garment worn by another model, crop out the model's head before uploading whenever possible so only Reference 1 supplies facial identity.
3. **Clean Anchor Selection**: Use an unoccluded, neutral-to-softly-lit `MCU`/`CU` (50mm–85mm) as Reference Image 1 rather than extreme wide-angle or heavy-filter shots.

### Fair Comparison & Backend Honesty Rules
1. **Disclose the actual generator**: Never imply Backend A produced an output if the active tool routed to Backend B.
2. **Controlled A/B comparisons**: Hold prompt, reference image, pose constraints, and approximate resolution tier constant before drawing conclusions. Intentional mobile-viewing resolution is not evidence that a model lacks a 2K high-fidelity mode.
3. **Respect requested batch counts**: When asked for 1 image, generate 1 image first. Do not burn quota on unrequested variations before verifying alignment.

---

## 2. Six-Slot Universal Prompt Architecture

Always think **story and emotional connection first**, then assemble the prompt in deterministic order:

```text
1. [Stable Subject & Continuity Anchors] — confirmed hair, eye color, complexion, build, attire; treat approved reference images as strict anchors, not redesign suggestions.
2. [Explicit Mechanical Pose & Orientation] — spine, torso, limb vectors relative to support surfaces.
3. [Interaction & Partial-Presence Constraints] — gaze vectors, contact points, and strict rules for unreferenced secondary figures.
4. [Scene Archetype, Camera, Lighting & Mood] — focal length, framing, motivated light direction, color harmony.
5. [Materiality & Medium Discipline] — film grain, editorial studio optic, flat orthographic pigment, or brushwork.
6. [Targeted Negative Constraints] — opposite pose orientation, card-collage stiffness, unwanted text/watermarks, anatomical defects.
```

---

## 3. Story-Driven Scene Archetypes (Anti-Stiffness Rules)

| Archetype | Primary Visual Goal | Mandatory Construction Rules | Anti-Pattern to Suppress |
| :--- | :--- | :--- | :--- |
| **Single Portrait** | Micro-expression & gaze echoing the environment | Specify catchlights, brow/lip tension, 50mm–85mm perspective, and environmental light wrap | Blank passport stare, plastic airbrushed skin |
| **Two-Subject / Couple Scene** | Tangible emotional connection | Shared directional lighting enveloping both figures; explicit mutual gaze, slight torso turn toward partner, or concrete touch (hand on waist, foreheads close) | Two independent figures standing side-by-side staring at camera like separate trading cards |
| **Group Ensemble (3+)** | Clear visual hierarchy | Establish a primary focal subject, triangular head-height arrangement, and sightlines leading toward the narrative center | Flat horizontal lineup with equal spacing and zero interaction |
| **Poster / Title Card** | Readable hierarchy + safe text zone | Plan diagonal or golden-ratio flow *before* adding text; reserve uncluttered negative space at the exact title zone; spell exact short title strings in quotes | Gibberish pseudo-letters, decorative clutter colliding with faces |

### Verified Universal Prompt Templates

```text
[Single Portrait]
85mm f/1.4 portrait photograph of [confirmed identity & wardrobe anchors], subtle warm eye crinkles and steady gaze toward lens, seated beside rain-washed café window, soft 3400K practical key light with golden rim separation, natural skin micro-texture, Avoid: plastic airbrushing, extra fingers, watermark.

[Two-Subject Intimate Interaction]
50mm candid intimate portrait of [Subject A anchors] and [Subject B anchors], slight torso turn toward each other, lovingly gazing into each other's eyes, foreheads nearly touching, Subject A's hand resting gently at Subject B's waist, shared warm golden lighting with delicate drifting light particles enveloping both figures, deep emotional connection, Avoid: stiff side-by-side card lineup, disconnected gazes, extra faces.

[Group Ensemble Hierarchy]
35mm storytelling frame with [Primary Subject] at the focal center actively interacting with [Secondary Characters], triangular head-height hierarchy, converging sightlines and dynamic gesture flow, unified cinematic lighting, Avoid: three isolated static figures standing in a flat row, card-collage layout.

[Full-Bleed Flat Texture / Stationery]
Orthographic top-down full-bleed flat 2D botanical paper border artwork, uniform shadowless diffuse light, crisp four-corner margin geometry on warm cotton paper grain, Avoid: product mockup, desk surface, perspective tilt, cast shadow, paper edge thickness.
```

---

## 4. Mechanical Pose Disambiguation & Unknown-Subject Rules

### Supine vs. Prone Disambiguation
Phrases like *"on the bed"*, *"pinned down"*, or *"resting on the rug"* are mechanically ambiguous—generators frequently default to prone (belly-down) when the user intended supine (belly-up).

- **When Supine (Belly-Up) is required**, write explicitly:
  `lying supine on back, spine and shoulder blades resting on mattress/surface, chest and belly facing upward toward ceiling, limbs/paws visibly raised or curled upward, NOT prone, NOT belly-down`
- **When Prone (Belly-Down) is required**, write explicitly:
  `lying prone stomach-down, chest and abdomen resting against surface, back facing upward, NOT supine`

### Unknown Secondary Subject Rule
When a prompt involves interaction with a person whose appearance has **no reference or specification** (e.g., a hand petting an animal or passing a cup):
- Depict **only** the requested hands/forearms entering the frame or a softly out-of-focus shoulder silhouette.
- **Never** invent a detailed unrequested face, age, or full persona that hijacks the composition.

---

## 5. Flat Textures, Exact-Proportion Edits & Technical Hygiene

1. **Full-Bleed Flat Texture vs. Product Mockup**:
   When generating stationery paper, fabric patterns, decals, or 3D base-color maps, explicitly require:
   `orthographic top-down flat full-bleed 2D texture, uniform diffuse illumination, edge-to-edge pattern`
   and exclude:
   `product mockup, desk background, perspective tilt, cast shadow, paper edge thickness, directional specular glare`.
2. **Geometric Edits Over Generative Re-Rolling**:
   Treat an approved emblem or ornament as fixed artwork. If only scale, centering, circularity, or margin width needs adjustment, prefer deterministic local 2D image transformation over re-prompting from scratch.
3. **Inspect Returned Pixel Dimensions & RGBA Channels**:
   - Passing an `aspect_ratio` / `size` flag does not always lock output dimensions: `images/edits` pipelines often inherit the input reference's ratio, and ChatGPT Codex OAuth (`gpt-image-2`) dynamically crops to cinematic prompt cues (e.g., `1923x818` 2.35:1 for `"35mm anamorphic"` or `1199x1312` vertical for `"low-angle rising crane"`), whereas `grok-imagine-image-2.0` strictly enforces `16:9` (`1280x720`). Reinforce `"wide 16:9 horizontal frame"` in prompt text when exact framing matters, and always verify actual `width x height` pixels after generation.
   - In Python/Pillow exact comparisons, `ImageChops.difference(rgba_a, rgba_b).getbbox()` can be misled by identical opaque alpha channels; compare `.convert("RGB")` and the alpha channel separately.
4. **Magic-Byte Format Detection & Reference Pre-Staging**:
   - CDN URLs ending in `.png` frequently return raw `JPEG` or `WebP` bytes. Always sniff magic bytes (`\x89PNG`, `\xff\xd8\xff`, `RIFF....WEBP`) before choosing the saved file extension.
   - If a remote reference URL triggers `image_download_interrupted` inside a generator backend, download it locally once, verify file integrity, and pass local bytes/data URI for a 1-image diagnostic test before launching a batch.

---

## 6. Honest Post-Generation QA & Plain-Language Correction

After every generation, inspect the actual saved image against the brief:
- [ ] **Identity & Reference Anchors**: Hair, eye color, skin tone, proportions, and wardrobe match confirmed references.
- [ ] **Pose & Contact Geometry**: Orientation (supine vs. prone), finger count, and hand/paw contact surfaces are physically coherent.
- [ ] **No Uninvited Elements**: Zero invented stranger faces, zero garbled text, zero border amputations.
- [ ] **Plain Mismatch Naming**: If an image looks gorgeous but flips the requested pose, state the mismatch plainly (*"Visual texture is clean, but the model rendered prone belly-down instead of the requested supine belly-up pose"*) and prepare the targeted mechanical fix rather than calling it "close enough."
