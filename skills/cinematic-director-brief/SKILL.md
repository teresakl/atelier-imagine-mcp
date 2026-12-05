---
name: cinematic-director-brief
description: "Compile vague visual concepts into director-grade shot briefs using an 8-axis mental model, 14 shot types, focal-length & bokeh optics, 12 composition grammars, lighting techniques, film color grading, and platform aspect-ratio safe zones."
version: 1.1.0
license: MIT
---

# Cinematic Director Brief & Optical Grammar

Transform open-ended creative prompts into precise, production-ready cinematography specifications for modern image and video models (`grok-imagine-image-2.0`, `grok-imagine-video-1.5`, `gpt-image-2`). Every lens, shadow, and framing choice must serve a concrete narrative beat.

---

## 1. The 8-Axis Director Mental Model

Resolve all eight axes before finalizing any cinematic prompt:

1. **STORY BEAT** — Narrative role (`Establishing`, `Arrival`, `Discovery`, `Confrontation`, `Conflict`, `Climax`, `Reveal`, `Resolution`).
2. **EMOTION** — Target viewer feeling translated into physical staging, posture, and contrast ratio.
3. **SHOT TYPE** — Exact framing coverage and vertical camera angle.
4. **OPTICS & CAMERA** — Focal length (`mm`), aperture (`f/`), bokeh character, and a single coherent movement arc.
5. **LIGHTING** — Motivated key source, shadow hardness, and named lighting geometry.
6. **COLOR** — Kelvin temperature + psychological palette or film stock grade.
7. **PACING** — Action density strictly matched to clip duration (for video) or visual eye-path (for stills).
8. **SOUND SCENE** — Implied or diegetic acoustic cues synchronized with visible motion.

---

## 2. Shot Types & Narrative Progression

| Shot Type | Code | Frame Coverage | Narrative & Emotional Function |
| :--- | :--- | :--- | :--- |
| **Extreme Wide Shot** | `EWS` | Vast environment, miniature subject | Worldbuilding, awe, solitude, epic scale |
| **Wide / Establishing** | `WS` | Full subject + spatial context | Geography, objective relationship to environment |
| **Medium Wide Shot** | `MWS` | Knees/full body + immediate setting | Grounded physical action in context |
| **Medium Shot** | `MS` | Waist up | Natural dialogue, approachable body language |
| **Medium Close-Up** | `MCU` | Chest/shoulders up | Emotional reaction without invading personal space |
| **Close-Up** | `CU` | Face fills frame | Micro-expression, vulnerability, psychological intensity |
| **Extreme Close-Up** | `ECU` | Eyes, fingertips, object detail | Symbolic clue, tactile tension, revelation |
| **Over-the-Shoulder** | `OTS` | Framed past foreground shoulder | Intimate conversation, directional gaze link |
| **Low / High / Dutch** | `LA/HA/DA` | Upward, downward, or canted horizon | Authority (`LA`), vulnerability (`HA`), unease (`DA`) |

### Multi-Shot Progression Patterns
- **Establish -> Focus**: `EWS -> WS -> MS -> CU` (classic world-to-emotion opening).
- **Dramatic Reveal**: `ECU object detail -> smooth pull-back to EWS` (context shock or epic scale).
- **Intimacy Escalation**: `MS -> MCU -> CU -> ECU eye/hand` (rising emotional closeness).
- **Power Shift**: `High Angle -> Eye Level -> Low Angle` (subject regains agency).

---

## 3. Lens Focal Length & Depth-of-Field Semantics

| Focal Length | Optical Perspective | Best Use Cases | Prompt Formulation |
| :--- | :--- | :--- | :--- |
| **14mm–20mm** | Dramatic perspective stretch, cavernous depth | Monumental architecture, surreal tension | `16mm ultra-wide lens, exaggerated spatial depth` |
| **24mm–28mm** | Immersive environmental width | Action, documentary interiors | `24mm wide-angle lens, immersive environmental context` |
| **35mm** | Candid human-presence wide | Street lifestyle, intimate everyday realism | `35mm prime lens, authentic candid perspective` |
| **50mm** | Neutral human-eye proportion | Honest portraiture, natural two-shots | `50mm standard prime, natural zero-distortion proportion` |
| **85mm** | Flattering facial compression | Hero portraits, romantic close-ups | `85mm f/1.4 portrait prime, flattering facial compression, creamy bokeh` |
| **135mm–200mm** | Strong background compression | Isolated subjects, compressed cityscapes | `135mm telephoto compression, stacked background planes` |
| **60–100mm Macro** | 1:1 surface magnification | Craft materials, wax, jewelry, iris texture | `100mm macro lens, razor-thin focal plane, tactile micro-relief` |

---

## 4. Camera Choreography Mini-Arcs (Video & Implied Motion)

Never combine contradictory camera verbs in a single shot. Select **one** coherent arc:

| Arc Name | Movement Sequence | Emotional Effect |
| :--- | :--- | :--- |
| **Breath In** | Static hold -> glacial dolly push-in -> settle on eyes | Gathering intimacy, quiet realization |
| **Breath Out** | Tight close framing -> smooth pull-back to wide context | Emotional release, contextual scale reveal |
| **Ascending** | Low-angle start -> slow tilt up -> rising crane | Emerging power, reverence, triumph |
| **Descending** | Aerial/high overview -> crane down -> eye-level track | Entering a living world |
| **Orbit Survey** | Continuous 90–180° smooth arc maintaining eye/subject lock | Craftsmanship showcase, sculptural presence |
| **Locked Tension** | Tripod-locked static frame while subject shifts inside negative space | Restraint, documentary realism, suspense |

---

## 5. Composition, Lighting Geometry & Color Grading

### Classic Composition Grammars
- **Rule of Thirds**: Natural dynamic balance at 1/3 intersections.
- **Frame Within Frame**: Doorways, windows, arches, or foreground foliage creating voyeuristic depth.
- **Leading Lines & Diagonals**: Roads, staircases, or sweeping arms guiding the eye directly to the focal point.
- **Triangular Grouping**: Three anchor points forming a stable yet dynamic pyramid for multi-character shots.
- **Active Negative Space**: 60%+ uncluttered sky/wall/shadow amplifying solitude or reserving typography room.

### Lighting-by-Emotion Matrix

| Target Emotion | Lighting Geometry & Prompt Clause |
| :--- | :--- |
| **Warmth / Intimacy** | `warm 3200K practical key light, golden rim separating hair and shoulders, creamy bokeh` |
| **Authority / Epic** | `low-angle dramatic backlight, crisp rim silhouette, volumetric god rays through haze` |
| **Memory / Nostalgia** | `soft warm diffused window light, lifted shadows, low contrast, gentle halation` |
| **Mystery / Suspense** | `low-key chiaroscuro, single practical lamp lighting one side of face, deep shadow falloff` |
| **Tension / Unease** | `cool 6800K directional side light, hard shadow edges, high contrast` |

### Named Lighting Setups
- **Rembrandt Lighting**: Classic 45° key light forming an illuminated triangle on the shadow-side cheek (`classic Rembrandt key light, sculpted facial planes`).
- **Chiaroscuro / Low-Key**: High light-to-dark contrast with deep shadow falloff (`low-key chiaroscuro, single warm practical lamp, deep falloff`).
- **Golden Backlight + Rim**: Sun or warm lamp behind subject (`3200K golden backlight, crisp hair and shoulder rim separation`).
- **Split Lighting**: Half face lit, half in shadow for internal conflict or mystery.
- **Soft High-Key Window**: Large diffused overcast source (`soft diffused north-window daylight, gentle wrap, lifted shadows`).

### Film & Palette Signatures
- **Warm Amber Nostalgia (2800K–3500K)**: Honey highlights, subtle halation, intimate domestic warmth.
- **Cool Teal Introspection (6500K–8000K)**: Slate-blue shadows, rain-washed glass, quiet solitude.
- **Kodak Vision3 / Ektachrome**: Organic highlight roll-off, rich skin undertones, fine silver-halide grain.

---

## 6. Platform Aspect-Ratio & Safe-Zone Engineering

| Target Platform | Aspect Ratio | Framing & Safe-Zone Rules |
| :--- | :--- | :--- |
| **Vertical Reels / Shorts / Mobile** | `9:16` | Prefer `MCU`/`CU`; keep top 18% and bottom 22% free of critical faces/text (UI overlay zone). |
| **Editorial Portrait / Card / Book** | `3:4` or `2:3` | Top-to-bottom visual hierarchy; ideal for full-figure fashion, posters, and hanging scrolls. |
| **Square Feed / Avatar / Tile** | `1:1` | Centered or tight circular/diagonal balance; inspect corners for wasted clutter. |
| **Standard Cinema / Desktop** | `16:9` | Left-to-right eye flow; ideal for two-shots, landscapes, and narrative video clips. |
| **Anamorphic Trailer** | `21:9` | Extreme horizontal staging, oval anamorphic bokeh, architectural symmetry or vast horizons. |
