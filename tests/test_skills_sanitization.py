import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = REPO_ROOT / "skills"

EXPECTED_SKILLS = {
    "general-image-brief-and-qa": [
        "Provider & Resolution Routing Calibration",
        "Nano Banana",
        "De-Mottling",
        "Mechanical Pose Disambiguation",
        "Full-Bleed Flat Texture",
    ],
    "cinematic-director-brief": [
        "STORY BEAT",
        "Camera Choreography",
        "Lighting-by-Emotion",
    ],
    "video-motion-timeline-sync": [
        "Amplitude",
        "Frequency",
        "begins with",
        "around the middle",
    ],
    "oriental-ink-and-mineral-art": [
        "Painter Identity",
        "transparent watercolor wash",
        "Visual Proxy",
        "azurite",
    ],
}

FORBIDDEN_SECRET_PATTERNS = (
    (re.compile(r"\bxai-[A-Za-z0-9]{20,}\b"), "hardcoded xAI API key"),
    (re.compile(r"\bsk-(?:proj-|live-)?[A-Za-z0-9_-]{20,}\b"), "hardcoded OpenAI API key"),
    (
        re.compile(r"\beyJ[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}\b"),
        "hardcoded JWT / OAuth token",
    ),
    (re.compile(r"(?i)[A-Z]:\\Users\\[^\\\s]+\\"), "hardcoded Windows user profile path"),
    (re.compile(r"(?i)(?:D|E):\\[^\s\"']+"), "hardcoded local Windows drive path"),
)

FORBIDDEN_FILENAMES = {".env", ".env.local", "auth.json", "credentials.json"}


class TestSkillsSanitization(unittest.TestCase):
    def test_curated_english_skills_exist_and_cover_core_techniques(self) -> None:
        for skill_name, markers in EXPECTED_SKILLS.items():
            skill_file = SKILLS_DIR / skill_name / "SKILL.md"
            self.assertTrue(skill_file.is_file(), f"Missing skill: {skill_file}")
            content = skill_file.read_text(encoding="utf-8")
            self.assertTrue(
                content.startswith("---\nname: "), f"Missing frontmatter in {skill_name}"
            )
            for marker in markers:
                self.assertIn(marker, content, f"Missing marker '{marker}' in {skill_name}")

    def test_entire_public_repo_contains_zero_secrets_or_local_env_files(self) -> None:
        this_file = Path(__file__).resolve()
        for path in REPO_ROOT.rglob("*"):
            if (
                not path.is_file()
                or "__pycache__" in path.parts
                or ".ruff_cache" in path.parts
                or ".git" in path.parts
            ):
                continue
            self.assertNotIn(
                path.name.lower(),
                FORBIDDEN_FILENAMES,
                f"Local secret/env file must never exist in public repo: {path}",
            )
            if path == this_file:
                continue
            if path.suffix.lower() in {".py", ".md", ".toml", ".json", ".yaml", ".yml", ".txt"}:
                text = path.read_text(encoding="utf-8")
                for pattern, label in FORBIDDEN_SECRET_PATTERNS:
                    match = pattern.search(text)
                    self.assertIsNone(
                        match,
                        f"Forbidden {label} found in {path}",
                    )


if __name__ == "__main__":
    unittest.main()
