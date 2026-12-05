import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from atelier_imagine_mcp.contracts import DirectorBriefInput  # noqa: E402
from atelier_imagine_mcp.domain import compile_director_brief  # noqa: E402
from atelier_imagine_mcp.server import compile_director_brief as mcp_compile_brief  # noqa: E402


class TestDomainCompiler(unittest.TestCase):
    def test_literati_ink_defaults_to_authentic_ink_and_opts_in_watercolor_anti_muddy(
        self,
    ) -> None:
        native_ink = compile_director_brief(
            DirectorBriefInput(
                subject="colossal Kunpeng rising from deep ocean into clouds",
                modality="image",
                style="literati_ink",
                emotion="awe",
                emotion_intensity=7,
                camera_arc="ascending",
                visual_proxy="breaching blue whale",
            )
        )
        self.assertTrue(
            native_ink.prompt.startswith("Created by a master East Asian ink painter"),
            f"Painter identity must lead prompt, got: {native_ink.prompt[:80]}",
        )
        self.assertIn("breaching blue whale", native_ink.prompt)
        self.assertIn("xuan-paper ink wash", native_ink.prompt)
        self.assertNotIn("transparent watercolor wash", native_ink.prompt)
        self.assertNotIn("cloth/", native_ink.prompt)
        self.assertIn("muddy grey haze", native_ink.negative_guards)
        self.assertIn("visual_proxy_anchor", native_ink.applied_rules)
        self.assertNotIn("anti_muddy_wash_substitution", native_ink.applied_rules)
        self.assertIsNone(native_ink.recommended_duration_seconds)

        opt_in_watercolor = mcp_compile_brief(
            subject="colossal Kunpeng rising from deep ocean into clouds",
            modality="image",
            style="literati_ink",
            emotion="awe",
            emotion_intensity=8,
            camera_arc="ascending",
            visual_proxy="breaching blue whale",
            watercolor_anti_muddy=True,
        )
        prompt_str = str(opt_in_watercolor["prompt"])
        rules_list = opt_in_watercolor["applied_rules"]
        assert isinstance(rules_list, list)
        self.assertIn("transparent watercolor wash", prompt_str)
        self.assertIn("anti_muddy_wash_substitution", rules_list)

    def test_video_4_layer_kinematics_and_3_phase_timeline_sync(self) -> None:
        brief_in = DirectorBriefInput(
            subject="silver-haired young man in black shirt",
            modality="video",
            style="photoreal_candid",
            emotion="warmth",
            emotion_intensity=7,
            camera_arc="breath_in",
            timeline_phases=[
                "calm eye contact with softly relaxed shoulders loudly",
                "corners of mouth lifting into a warm genuine smile",
                "relaxed gaze with a small nod",
            ],
            duration_seconds=6,
        )
        compiled = compile_director_brief(brief_in)
        self.assertIn("[Action]", compiled.prompt)
        self.assertIn("[Emotion]", compiled.prompt)
        self.assertIn("[Atmosphere]", compiled.prompt)
        self.assertIn("[Camera]", compiled.prompt)
        self.assertIn("begins with", compiled.prompt)
        self.assertIn("around the middle", compiled.prompt)
        self.assertIn("then settles into", compiled.prompt)
        self.assertIn("7/10", compiled.prompt)
        # Vague adverbs and volume words must be stripped from visual prompt
        self.assertNotIn("loudly", compiled.prompt.lower())
        self.assertNotIn("softly", compiled.prompt.lower())
        self.assertEqual(compiled.recommended_duration_seconds, 6)
        self.assertIn("timeline_3_phase_audio_sync", compiled.applied_rules)


if __name__ == "__main__":
    unittest.main()
