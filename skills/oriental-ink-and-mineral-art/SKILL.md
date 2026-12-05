---
name: oriental-ink-and-mineral-art
description: "Specialized East Asian visual family extension built on universal image generation: 8-layer brush control, five aesthetic branches, Eighteen Brushstrokes & Five-Pen Seven-Ink vocabularies, watercolor anti-muddy substitutions, visual proxy anchors, negative-space white subjects, and framing lenses."
version: 1.1.0
license: MIT
---

# Oriental Ink, Watercolor Fusion & Mineral Pigment Art

This skill is a **deeply battle-tested domain specialization** layered on top of `general-image-brief-and-qa`. Generic AI models routinely turn "Chinese ink painting" into muddy grey smoke, noisy fantasy CGI, or misproportioned creatures. The control architecture below enforces authentic brush bone structure, breathable paper grain, and museum-grade mineral color discipline.

---

## 1. The 8-Layer Painter Control Stack

Assemble East Asian art prompts strictly in priority order (highest structural authority first):

```text
Layer 0: Painter Identity (MUST lead prompt) -> Unified master brush hand + Aesthetic Branch
Layer 1: Subject & Visual Proxy              -> Creature/figure + training-dense scale proxy if needed
Layer 2: Silhouette Curve & Pose             -> S-curve, ascending L-curve, sweeping V-wings, or C-curve
Layer 3: Brush & Ink Physics (<=3 tokens)    -> Selected from Eighteen Brushstrokes & Seven-Ink tables
Layer 4: Spatial Composition & Viewing Lens  -> Ma Yuan one-corner, Ni Zan sparse, or Kuangjing/Jiejing
Layer 5: Habitat & Atmospheric Geography     -> Mist line, rock ledge, single branch, or dark water void
Layer 6: Pigment & Wash Philosophy           -> Translucent watercolor wash OR mineral pigment ratio
Layer 7: Anti-AI Negative Guards             -> Suppress muddy grey blotches, 3D CGI, neon, symmetry
```

---

## 2. Five Aesthetic Branches & Conversion Rules

| Branch | Visual Signature | Ideal Use Cases |
| :--- | :--- | :--- |
| **1. Literati Ink (*Wenren Shuimo*)** | Xuan paper grain, poetic negative space (60–70%), calligraphic restraint | Landscapes, birds, bamboo, contemplative scholarly scenes |
| **2. Playful Ink (*Tongqu*)** | Qi Baishi vitality, plump rounded C-curves, warm mischievous eyes | Charming creature cards, approachable stickers, editorial vignettes |
| **3. Mineral Heavy Color (*Qinglv Zhongcai*)** | Tang & Dunhuang azurite, malachite, cinnabar granulation, hairline gold leaf | Mythological epics, ornate collector pieces, ceremonial architecture |
| **4. Digital Luminous Oriental** | Translucent ink washes fused with fine bioluminescent mist and light bloom | Animated scroll videos, celestial dreamscapes, fantasy key art |
| **5. Contemporary Oriental Design** | Crisp editorial geometry, stationery borders, minimalist Negative Space | Book covers, letterpress stationery, modern brand identity |

### Literati-to-Playful Conversion Table
- `slender aristocratic silhouette` -> `plump rounded body built from lively C-curves`
- `reclining aloofly` -> `perched curiously with head tilted and bright warm amber eyes`
- `sharp dry-brush feibai` -> `clean wet-on-wet soft wash with minimal dry-brush roughness`

---

## 3. Classical Brush & Ink Lexicon (Prompt-Verified English Mapping)

Select **at most 2–3** stroke/ink descriptors per prompt so instructions never fight each other:

### Selected Eighteen Brushstrokes (*Shibamiao*)
| Traditional Method | Structural Character | Verified Prompt Phrase |
| :--- | :--- | :--- |
| **Iron-Wire (*Tiexian*)** | Confident, unyielding uniform tension | `confident iron-wire structural linework with steady chisel tension` |
| **Orchid-Leaf (*Lanye*)** | Press-and-lift variable stroke weight | `expressive orchid-leaf brushwork swelling and tapering gracefully` |
| **Silk-Thread (*Gaogu Yousi*)** | Hairline continuous archaic poise | `continuous fine silk-thread contour lines of archaic elegance` |
| **Reduced-Stroke (*Jianbi*)** | Maximum spirit in minimal strokes | `economical reduced-brushwork strokes capturing form in few gestures` |
| **Flowing Clouds & Water** | Effortless rhythmic drapery motion | `flowing-cloud-and-water rhythmic linework with organic momentum` |

### Five-Pen & Seven-Ink (*Wubi Qimo*) Essentials
- **Scorched / Concentrated Ink (*Jiao / Nong*)**: `scorched-black focal ink accents anchoring eyes and primary joints`
- **Diluted Wash (*Dan*)**: `diluted translucent wash letting raw warm xuan paper fibers breathe through`
- **Broken Ink (*Pomo*)**: `wet ink blooming naturally into a half-dry wash edge`
- **Flying-White (*Feibai*)**: `spirited flying-white dry brush at wingtips and tail extremities showing brush velocity`
- **Granular Aged Ink (*Sumo*)**: `subtle pigment granulation and organic water-bloom halos along wash borders`

---

## 4. Native Ink vs. Optional Anti-Muddy Watercolor Substitution

### When to Use Pure Xuan-Paper Ink vs. Watercolor Substitution
- **Flagship Native Models (`grok-imagine-image-2.0`, `gpt-image-2`) — Default (`watercolor_anti_muddy=False`)**:
  Modern flagship models handle authentic East Asian ink gradation (`diluted translucent xuan-paper ink wash`, `natural broken-ink pomo diffusion`, `five-pen seven-ink`) cleanly without smearing. Keep authentic ink vocabulary by default so brushwork retains real calligraphy spirit rather than looking like Western greeting-card watercolor.
- **Weak / Mid-Tier Diffusion Backends or Intentional Watercolor Cards — Opt-In (`watercolor_anti_muddy=True`)**:
  Weaker diffusion models often smear dense black ink tokens into dirty grey fog. Only when targeting a weaker backend—or when deliberately creating airy watercolor-fusion stationery—apply these substitutions:

| Avoid on Weak Backends (Muddy Grey Smears) | Opt-In Substitution (`watercolor_anti_muddy=True`) |
| :--- | :--- |
| `dense ink wash`, `heavy black ink shading` | `transparent watercolor wash`, `clean single-layer ink dilution` |
| `dark ink accumulation`, `opaque grey fog` | `luminous pigment diffusion revealing untouched warm paper grain` |
| `heavy chiaroscuro shadows` | `crisp calligraphic bone line paired with airy translucent wash` |

### Visual Proxy Anchoring for Mythological Creatures
When depicting culturally specific beasts that have sparse or noisy AI training data (e.g., *Kunpeng*, *Qilin*, *Bifang*):
- Pair the mythological name with a **high-training-density biological proxy** that locks mass and silhouette.
- *Verified Example*: Anchoring *Kunpeng* on a `"flying fish"` collapses into a tiny pond carp; anchoring on `"the colossal breaching silhouette and oceanic mass of a blue whale"` immediately delivers awe-inspiring deep-sea scale while cloud-like wings complete the transformation.

### Negative-Space Strategy for White Subjects (e.g., *Baize*, White Crane, Snow Fox)
Light subjects vanish against pale paper. Invert the ground:
`deep indigo-ink night water and mist filling the background so the pure white creature emerges as luminous untouched negative space, anchored only by silk-thread contours and warm amber eyes`.

---

## 5. Mineral Heavy-Color Ratio & Spatial Viewing Lenses

### 40 / 25 / 20 / 10 / 5 Mineral Color Discipline
Keep ornate *Qinglv* compositions regal rather than garish:
- **40% Structural Ink**: Calligraphic bone lines and rock/figure structure.
- **25% Active Negative Space**: Unpainted paper or mist breathing room.
- **20% Azurite & Malachite**: Granular mineral blues and greens with crystalline settling texture.
- **10% Cinnabar & Ochre**: Warm vermilion/earth focal anchors.
- **5% Gold Leaf**: Hairline rim catchlights and eye glints only—never flat-fill large regions.

### Traditional Spatial Lenses (Geometry as Viewing Medium)
Geometry is the *lens*, not the subject:
- **Framing (*Kuangjing*)**: `circular moon-gate or wooden window framing the distant landscape as a painting-within-a-painting`
- **Permeable Lattice (*Loujing*)**: `partially veiled view through carved geometric lattice screen creating poetic mystery`
- **Borrowed Scenery (*Jiejing*)**: `foreground pavilion opening seamlessly onto boundless distant mountains and mist`

### Three-Tier Complexity Scaling & Scroll Animation
- **Tier 1 (Minimal / Fast-Read)**: 2–3 colors, 70% white space, single plane, clean paper + watercolor wash.
- **Tier 2 (Refined Decorative)**: 3–4 colors, 60% white space, foreground hint + single hairline gold secret accent.
- **Tier 3 (Masterpiece Heavy-Color)**: 5–6 mineral colors, 3-plane depth (`foreground mineral rock -> midground S-curve subject -> distant sky wash`).
- **Living Scroll Video Protocol (8s)**: `0–2s Awakening` (ink edges softly diffuse, mist breathes) -> `2–5s Vitality` (tail/wingtips shift 3–5%, amber eyes pulse warmly) -> `5–8s Heaven-Earth Echo` (mineral dust glints and clouds drift).
