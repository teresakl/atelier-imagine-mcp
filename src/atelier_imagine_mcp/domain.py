import re

from atelier_imagine_mcp.contracts import (
    CompiledBrief,
    DirectorBriefInput,
    PoseMode,
    StyleBranch,
)

__all__ = ["compile_director_brief"]

_BANNED_VIDEO_WORDS_RE = re.compile(
    r"\b(subtly|subtle|gently|slightly|softly|loudly|deafening|audibly)\b",
    flags=re.IGNORECASE,
)

_STYLE_LEAD_TABLE: dict[StyleBranch, tuple[str, str, str]] = {
    "cinematic": (
        "Cinematic 35mm anamorphic film frame",
        "natural halation, organic film grain, layered foreground-midground-background depth",
        "plastic skin smoothing, flat lighting, oversaturated neon, CGI game render, watermark",
    ),
    "photoreal_candid": (
        "Authentic handheld 35mm candid photograph",
        "natural skin micro-texture, natural ambient light falloff, creamy optical depth of field",
        "airbrushed plastic face, uncanny symmetry, harsh studio flash, CGI render, watermark",
    ),
    "editorial_portrait": (
        "High-craft studio & editorial portrait photograph",
        "sculpted facial planes, natural catchlights, fine skin/fabric micro-detail, creamy bokeh",
        "plastic airbrushed skin, extra fingers, distorted hands, passport stare, watermark",
    ),
    "stylized_illustration": (
        "Story-driven contemporary narrative illustration",
        "expressive gesture lines, cohesive color harmony, tactile brush and paper texture",
        "stiff card-like collage layout, disconnected characters, muddy shading, gibberish text",
    ),
    "poster_typography": (
        "Cinematic key-art poster composition with planned negative-space title zone",
        "strong diagonal visual hierarchy, crisp focal contrast, clean uncluttered typography area",
        "gibberish pseudo-text, cluttered stickers, cropped heads, competing focal points",
    ),
    "product_flat_texture": (
        "Orthographic top-down full-bleed flat 2D surface texture & stationery artwork",
        "uniform diffuse light, crisp edge-to-edge motif fidelity, clean four-corner geometry",
        (
            "product mockup, desk background, perspective distortion, cast shadow, "
            "paper edge thickness, directional specular glare"
        ),
    ),
    "literati_ink": (
        (
            "Created by a master East Asian ink painter with unified calligraphic brushwork, "
            "Literati Ink branch"
        ),
        (
            "iron-wire structural linework, diluted translucent xuan-paper ink wash, "
            "natural broken-ink pomo diffusion revealing raw warm xuan paper grain, "
            "65% active negative space"
        ),
        (
            "muddy grey haze, dense ink wash, heavy opaque ink blotches, 3D CGI render, "
            "anime cel shading, neon palette"
        ),
    ),
    "playful_ink": (
        (
            "Created by a master East Asian ink painter with unified calligraphic brushwork, "
            "Playful Qi-inspired Ink branch"
        ),
        (
            "rounded C-curve contours, clean wet-on-wet xuan-paper ink wash, expressive "
            "warm amber focal eyes, clean paper breathing room"
        ),
        (
            "muddy grey haze, dark ink patches, sharp aggressive angles, photorealistic 3D CGI, "
            "cluttered background"
        ),
    ),
    "mineral_heavy_color": (
        (
            "Created by a master East Asian painter with unified calligraphic brushwork, "
            "Tang & Dunhuang Mineral Heavy-Color branch"
        ),
        (
            "iron-wire and orchid-leaf brushwork, deep structural ink underpainting, granular "
            "azurite blue and malachite green sedimentation, delicate cinnabar focal accents, "
            "hairline gold leaf catchlights (5% max)"
        ),
        "flat digital bucket fill, neon rainbow saturation, 3D CGI plastic sheen, cluttered UI",
    ),
    "digital_oriental": (
        "Created by a master East Asian visual artist, Luminous Digital Oriental branch",
        (
            "calligraphic silhouette lines, translucent wash layers, fine drifting "
            "bioluminescent mist particles, atmospheric depth"
        ),
        "muddy grey haze, harsh Western comic outlines, cluttered sci-fi HUD, plastic 3D toy look",
    ),
}

_POSE_CLAUSE_TABLE: dict[PoseMode, tuple[str, str]] = {
    "auto": ("", ""),
    "supine": (
        (
            "lying supine on back, spine and shoulder blades resting on surface, "
            "chest and belly facing upward, limbs/paws visibly oriented upward"
        ),
        "not prone, not belly-down, not face-down",
    ),
    "prone": (
        ("lying prone stomach-down, chest and abdomen resting against surface, back facing upward"),
        "not supine, not belly-up",
    ),
    "two_subject_interaction": (
        (
            "two subjects in genuine emotional connection with mutual gaze or natural physical "
            "contact, slight torso turn toward each other under shared directional lighting"
        ),
        "stiff card-like side-by-side lineup, disconnected gazes, extra uninvited faces",
    ),
    "group_hierarchy": (
        (
            "triangular multi-subject composition with clear primary focal figure, varied "
            "head heights, and sightlines converging on the narrative action"
        ),
        "flat horizontal lineup, isolated static figures, card-collage layout",
    ),
}

_CAMERA_ARC_TABLE: dict[str, str] = {
    "breath_in": "glacial dolly push-in from medium shot to medium close-up, focus locked on eyes",
    "breath_out": "tight close framing pulling back smoothly to wide contextual view",
    "ascending": "low-angle framing tilting upward into a rising crane reveal of scale",
    "descending": "high overview craning smoothly downward into eye-level tracking",
    "orbit_survey": "continuous smooth 120-degree orbit around the subject maintaining crisp focus",
    "locked_tension": "tripod-locked static frame while subject moves within negative space",
}

_LIGHTING_BY_EMOTION: dict[str, str] = {
    "warmth": "warm 3400K practical key light with golden rim separation and creamy bokeh",
    "affection": "warm honey-amber window light, soft rim highlight, gentle shallow depth of field",
    "awe": "dramatic volumetric backlight breaking through atmospheric mist with crisp silhouette",
    "mystery": "low-key chiaroscuro lighting, single warm side lamp with deep shadow falloff",
    "tension": "cool 6800K directional side light with crisp shadow geometry",
}


def _intensity_descriptor(level: int) -> str:
    if level <= 2:
        return "micro-scale physical cues (measured blink shift, calm breathing rise)"
    if level <= 4:
        return "relaxed physical cues (gentle head tilt, unhurried posture, soft eye crinkle)"
    if level <= 6:
        return "clear expressive body language with steady, deliberate movement"
    if level <= 8:
        return (
            "strong whole-body engagement, heightened gaze focus, expressive silhouette momentum"
        )
    return "peak kinetic intensity across posture, expression, and surrounding atmosphere"


def _clean_kinematic_text(text: str) -> str:
    cleaned = _BANNED_VIDEO_WORDS_RE.sub("", text)
    return re.sub(r"\s{2,}", " ", cleaned).strip(" ,.")


def _recommended_image_ratio(style: StyleBranch) -> str:
    if style == "product_flat_texture":
        return "1:1"
    if "ink" in style or "mineral" in style or style in {"editorial_portrait", "poster_typography"}:
        return "3:4"
    return "16:9"


def compile_director_brief(data: DirectorBriefInput) -> CompiledBrief:
    lead, craft_tokens, base_neg = _STYLE_LEAD_TABLE[data.style]
    pose_pos, pose_neg = _POSE_CLAUSE_TABLE[data.pose_mode]
    neg_guards = f"{base_neg}, {pose_neg}" if pose_neg else base_neg

    camera_clause = _CAMERA_ARC_TABLE[data.camera_arc]
    if data.focal_length_mm is not None:
        camera_clause = f"{data.focal_length_mm}mm prime optic, {camera_clause}"

    lighting_clause = (
        "even orthographic shadowless illumination"
        if data.style == "product_flat_texture"
        else _LIGHTING_BY_EMOTION.get(
            data.emotion.strip().lower(),
            "motivated directional key light with natural shadow falloff and atmospheric depth",
        )
    )
    applied_rules = ["8_axis_director_model", f"style_{data.style}"]

    if data.pose_mode != "auto":
        applied_rules.append(f"mechanical_pose_{data.pose_mode}")
    if data.watercolor_anti_muddy and data.style in {"literati_ink", "playful_ink"}:
        craft_tokens = craft_tokens.replace(
            "diluted translucent xuan-paper ink wash", "transparent watercolor wash"
        ).replace(
            "clean wet-on-wet xuan-paper ink wash",
            "single-layer transparent watercolor wash",
        )
        applied_rules.append("anti_muddy_wash_substitution")
    if data.style == "product_flat_texture":
        applied_rules.append("flat_orthographic_texture_guard")

    subject_clause = data.subject.strip()
    if data.visual_proxy:
        subject_clause = (
            f"{subject_clause} (anchored on the massive recognizable silhouette and scale "
            f"of a {data.visual_proxy.strip()})"
        )
        applied_rules.append("visual_proxy_anchor")

    pose_segment = f" Pose & Staging: {pose_pos}." if pose_pos else ""
    ref_segment = ""
    cleaned_roles = [r.strip() for r in (data.reference_roles or []) if r.strip()]
    if cleaned_roles:
        applied_rules.append("multi_reference_role_binding")
        if data.modality == "image":
            role_clauses = "; ".join(
                f"Reference Image {idx} strictly governs {role}"
                for idx, role in enumerate(cleaned_roles, start=1)
            )
            ref_segment = (
                f" Reference Role Binding: {role_clauses} — do NOT blend facial features "
                "or identity traits from secondary outfit/lighting/prop references."
            )
        else:
            role_clauses = "; ".join(
                f"<IMAGE_{idx}> strictly governs {role}" for idx, role in enumerate(cleaned_roles)
            )
            ref_segment = (
                f" Reference Role Binding: {role_clauses} — keep each reference's role "
                "isolated with zero facial/feature cross-contamination."
            )

    if data.modality == "image":
        prompt = (
            f"{lead}. Subject: {subject_clause}.{pose_segment}{ref_segment} "
            f"Expression & Mood: {data.emotion} ({data.emotion_intensity}/10, "
            f"{_intensity_descriptor(data.emotion_intensity)}). "
            f"Craft & Materiality: {craft_tokens}. "
            f"Lighting: {lighting_clause}. "
            f"Framing & Lens: {camera_clause}. "
            f"Avoid: {neg_guards}."
        )
        return CompiledBrief(
            prompt=prompt,
            negative_guards=neg_guards,
            recommended_aspect_ratio=_recommended_image_ratio(data.style),
            recommended_duration_seconds=None,
            applied_rules=applied_rules,
        )

    applied_rules.append("4_layer_kinematics")
    raw_phases = data.timeline_phases or [
        f"{subject_clause} holding steady eye contact with calm breathing",
        "a distinct primary gesture and expression shift at midpoint",
        "a poised final hold with natural breathing",
    ]
    cleaned_phases = [_clean_kinematic_text(p) for p in raw_phases if _clean_kinematic_text(p)]
    while len(cleaned_phases) < 3:
        cleaned_phases.append("a calm poised hold with natural breathing rhythm")

    p1, p2, p3 = cleaned_phases[0], cleaned_phases[1], cleaned_phases[2]
    action_seq = (
        f"{lead} of {subject_clause}.{pose_segment}{ref_segment} The subject begins with {p1}; "
        f"around the middle of the clip, {p2}; "
        f"and then settles into {p3}. The sequence flows naturally across all three beats."
    )
    applied_rules.append("timeline_3_phase_audio_sync")

    video_prompt = (
        f"[Action] {action_seq}\n"
        f"[Emotion] {data.emotion.capitalize()} intensity {data.emotion_intensity}/10 — "
        f"{_intensity_descriptor(data.emotion_intensity)}.\n"
        f"[Atmosphere] {lighting_clause}; {craft_tokens}.\n"
        f"[Camera] {camera_clause}.\n"
        f"[Avoid] {neg_guards}."
    )
    return CompiledBrief(
        prompt=video_prompt,
        negative_guards=neg_guards,
        recommended_aspect_ratio="16:9",
        recommended_duration_seconds=data.duration_seconds,
        applied_rules=applied_rules,
    )
