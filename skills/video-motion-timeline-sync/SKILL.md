---
name: video-motion-timeline-sync
description: "Eliminate stiff or mushy AI video generation and out-of-sync audio tracks using 4-layer quantified kinematics, body-part motion vocabularies, 1-10 physical emotion scales, 3-phase timeline anchors, object turntable inspection, and dBFS loudness QC."
version: 1.1.0
license: MIT
---

# Video Motion Kinematics & Timeline Audio Sync

Modern image-to-video (I2V) and text-to-video pipelines (`grok-imagine-video-1.5` and peers) synthesize motion and audio from **explicit visible state transitions**, not vague adverbs (`subtly`, `gently`, `slightly`) or abstract mood nouns (`sweetness`, `tension`). Use this protocol to keep anatomy stable, pacing unhurried, and audio aligned.

---

## 1. The 4-Layer Kinematic Prompt Architecture

Every production video prompt should be organized into four explicit layers:

```text
[Action]     Quantified body-part / object movements across 3 temporal beats (Amplitude + Speed + Frequency)
[Emotion]    1–10 intensity score paired with observable facial & postural signs
[Atmosphere] Dynamic lighting, wind, depth-of-field, and particulate response tied to the action
[Camera]     Start shot size, single coherent movement vector, and focus lock target
[Avoid]      Temporal morphing, limb duplication, erratic camera whip, unintended text
```

### Forbidden Prompt Filler Words
Strip two classes of words before submitting a video prompt:
1. **Vague motion weakeners** (`subtly`, `subtle`, `slightly`, `gently`, `softly`) — models either freeze completely or jitter randomly. Replace with concrete amplitude (`a 5-degree head tilt`, `a slow measured blink`).
2. **Volume adjectives** (`loudly`, `deafening`, `audibly`) — visual generators misinterpret acoustic volume as exaggerated grimacing or chaotic shaking. Control audio loudness in dBFS after generation.

---

## 2. Quantified Body-Part & Prop Vocabulary

Name each active anatomical part independently with **Amplitude**, **Speed**, and **Frequency**:

| Region | Low-to-Moderate Kinematics (Levels 2–5) | High-Energy Kinematics (Levels 6–9) |
| :--- | :--- | :--- |
| **Eyes & Gaze** | `eyelids lower into a slow single blink then lift with steady focus`, `gaze shifts smoothly from off-camera left to lens` | `eyes widen sharply with rapid focus lock`, `quick double-blink followed by bright eye crinkles` |
| **Mouth & Jaw** | `corners of lips lift gradually into a warm closed-lip smile`, `lips part slightly with a calm exhale` | `mouth opens into a clear laugh or vocal call with visible tongue/teeth`, `jaw sets firmly` |
| **Hands & Paws** | `fingers uncurl slowly along the cup rim`, `front paws press rhythmically in alternating kneads` | `hand rises in a crisp wide wave`, `fingers spread decisively to catch falling fabric` |
| **Head & Torso** | `head tilts 10 degrees with a measured nod`, `chest rises and falls in an even breathing cadence` | `shoulders pivot 45 degrees toward camera`, `spine arches forward in an eager lean` |
| **Hair, Cloth & Tail** | `silver hair strands sway in a slow pendulum breeze`, `tail tip curls in a lazy S-arc` | `coat hem flares outward in a brisk gust`, `tail sweeps in wide rhythmic figure-eight arcs` |

---

## 3. Physical Emotion Intensity Scale (1–10)

| Score | Band | Observable Physical Manifestation |
| :--- | :--- | :--- |
| **1–2** | Micro / Meditative | Barely perceptible breathing rise, single slow blink, drifting mist or dust motes |
| **3–4** | Relaxed / Candid | Softened brow, gentle head tilt, natural eye crinkle, unhurried hand rest |
| **5–6** | Clear / Expressive | Deliberate turn toward camera, warm genuine smile, clear conversational gesture |
| **7–8** | Strong / Dramatic | Whole-body posture shift, heightened gaze intensity, pronounced environmental wind/light shift |
| **9–10** | Peak / Kinetic | Full-frame athletic or emotional surge across limbs, expression, drapery, and lighting |

---

## 4. 3-Phase Timeline Annotation for Audio-Visual Sync

Whether a model generates audio jointly or post-hoc from motion frames, monotonous single-action prompts yield flat or missing soundtracks. Drive accurate audio timing with **three visually distinct action phases**:

1. **Phase 1 — Opening Establish (`begins with...`)**: Initial posture, eye contact, or ambient contact (0%–30% of clip).
2. **Phase 2 — Midpoint Inflection (`around the middle of the clip, ...`)**: A clearly visible mouth, hand, or prop state change (e.g., laugh, chord strum, footsteps, meow, page turn) that anchors the primary acoustic event (30%–70% of clip).
3. **Phase 3 — Settling Hold (`and then settles into...`)**: Smooth return to a poised resting or resonant state so the clip loops or cuts cleanly (70%–100% of clip).

**Capacity Guardrail**: Never cram more than **3–4 phases** into a 5–6s clip; over-packing causes motion mushing and identity drift. For 10–15s clips, allow up to 4–5 measured beats or pin `last_frame` to lock compositional continuity.

---

## 5. Specialized I2V Workflows: Portrait Continuity & Object Turntables

### Character Reference Image-to-Video (I2V) & 14-Reference R2V (`grok-imagine-video-1.5`)
- **Locked Opening Frame (`source_image_path` / `image`)**: Animates directly from a single approved portrait; pair with `last_frame_path` (`last_frame`) when exact start-to-end framing is required.
- **Multi-Reference Consistency (`reference_image_paths` / `images`, up to 14 references)**: Pass up to **14 reference images** (e.g., `<IMAGE_0>` primary character, `<IMAGE_1>` room architecture, `<IMAGE_2>`..`<IMAGE_13>` props/wardrobe) without locking frame 0's exact camera crop. Always tag each index (`<IMAGE_0>`, `<IMAGE_1>`) in the prompt with isolated responsibilities so features never cross-contaminate.
- Keep lighting and wardrobe clauses consistent with the identity reference so facial bone structure remains stable mid-clip.

### Bounded Object / Furniture Turntable Inspection
When evaluating 3D form, silhouette, or texture attachment on a product or furniture design via I2V:
- Prompt a **bounded, constant-speed orbit** (`smooth constant-speed 90-degree orbital camera rotation around rigid stationary object on neutral studio cyclorama, zero object deformation`).
- Decode intermediate frames and inspect **rigid geometry, part count, occlusion order, and texture attachment** across frames. Treat a clean clip as helpful multi-angle visual reference—not as a metrologically calibrated CAD mesh.

---

## 6. Post-Generation Audio & Keyframe QC Standards

Run `inspect_media_qc` after downloading every clip:
- **Audio Presence & Loudness**: Target **`-18 dBFS` to `-12 dBFS`** mean loudness for foreground vocal/action clips, and **`>= -45 dBFS`** minimum for ambient scenes. Flag silent (`-99 dBFS`) or missing audio streams immediately.
- **Midpoint Keyframe Vision Audit**: Extract frame 0 and midpoint frame to verify facial likeness retention, finger/limb integrity, and absence of border cropping.

---

## 7. Temporal Transitions & Verified Multi-Scenario Prompt Templates

### Temporal Lighting & Scene Transition Phrases
- **Gradual Time Shift**: `ambient light shifts smoothly from warm 3200K sunset gold to cool twilight blue as shadows lengthen`
- **Portal / Foreground Wipe**: `camera glides forward through wooden doorway frame into sunlit courtyard`
- **Atmospheric Dissolve**: `morning mist drifts across frame and parts to reveal the clear shoreline`

### Verified Complete Prompt Examples

```text
[1. Photorealistic Character Reference I2V — 6s]
[Action] Authentic 35mm candid video of the reference character. The subject begins with calm eye contact and an even breath in, shoulders relaxed; around the middle of the clip, corners of the lips lift into a warm genuine smile while the right hand rises in a measured wave; and then settles into a poised warm gaze with a slight nod. The sequence flows naturally across all three beats.
[Emotion] Warmth intensity 6/10 — natural eye crinkles, softened brow, unhurried confidence.
[Atmosphere] Warm 3400K window key light with golden hair rim; fine dust motes drifting in shallow depth of field.
[Camera] Glacial dolly push-in from medium shot to medium close-up, focus locked on eyes.
[Avoid] Facial bone morphing, plastic skin smoothing, extra fingers, erratic camera shake.

[2. Animal Acoustic-Visual Sync — 5s]
[Action] Long-haired silver cat on sunlit linen. The cat begins with slow blinking and steady head rubbing against the cushion; around the middle of the clip, the mouth opens into a clear wide meow with tongue visible as the tail lifts in a smooth arc; and then settles into half-closed contented eyes with rhythmic chest purring sway.
[Emotion] Affection intensity 7/10 — ears relaxed forward, whiskers curved outward, relaxed posture.
[Atmosphere] Honey-golden domestic daylight, creamy background bokeh.
[Camera] Eye-level slow push-in from medium close-up to close-up, focus locked on face.
[Avoid] Aggressive flattened ears, sudden limb warping, cluttered background.
```
