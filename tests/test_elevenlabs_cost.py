"""Offline tests for the list-price pre-synthesis prompt."""
from decimal import Decimal
from importlib import import_module
import unittest
from unittest.mock import patch

import pandas as pd

from core.tts_backend.elevenlabs_cost import (
    estimate_elevenlabs_cost,
    format_elevenlabs_cost,
)

audio = import_module("core._10_gen_audio")


class ElevenLabsCostTest(unittest.TestCase):
    def test_public_rate_and_unknown_model(self):
        self.assertEqual(estimate_elevenlabs_cost("eleven_v4", 1000), Decimal("0.08"))
        self.assertEqual(estimate_elevenlabs_cost("eleven_v4_turbo", 1000), Decimal("0.04"))
        self.assertIsNone(estimate_elevenlabs_cost("unknown", 1000))
        self.assertNotIn("US$", format_elevenlabs_cost("unknown", 1000))
        self.assertIn("US$0", format_elevenlabs_cost("eleven_v4_turbo", 0))

    def test_estimate_uses_cleaned_dubbing_lines(self):
        tasks = pd.DataFrame({"lines": ['["你好", "AI 你好", "（笑声）", "。。。"]']})
        with patch.object(audio, "get_elevenlabs_model_id", return_value="eleven_v4_turbo"):
            message = audio._elevenlabs_dubbing_cost_message(tasks)
        self.assertIn("eleven_v4_turbo", message)
        self.assertIn("7 字符", message)
        self.assertIn("US$0.00028", message)
        self.assertIn("实扣以账户为准", message)

    def test_estimate_is_delivered_before_synthesis_only_for_elevenlabs(self):
        for engine in ("elevenlabs_tts", "doubao_tts"):
            with self.subTest(engine=engine):
                tasks = pd.DataFrame({"lines": ['["你好"]']})
                events = []

                def synthesize(df):
                    events.append("synthesize")
                    return df, {}

                with patch.object(audio, "budget_guard_active", return_value=False), patch.object(
                    audio, "load_key", return_value=engine
                ), patch.object(audio, "get_elevenlabs_model_id", return_value="eleven_v4_turbo"), patch.object(
                    audio, "check_and_clear_audio_cache"
                ), patch.object(audio.os, "makedirs"), patch.object(
                    audio.pd, "read_excel", return_value=tasks
                ), patch.object(pd.DataFrame, "to_excel"), patch.object(
                    audio, "ensure_segment_hashes_initialized"
                ), patch.object(audio, "generate_doubao_paragraphs", side_effect=synthesize), patch.object(
                    audio, "align_paragraphs_bidirectionally", return_value=tasks
                ), patch.object(audio, "single_attempt_active", return_value=False):
                    audio.gen_audio(on_cost_estimate=lambda _: events.append("estimate"))

                self.assertEqual(events, ["estimate", "synthesize"] if engine == "elevenlabs_tts" else ["synthesize"])


if __name__ == "__main__":
    unittest.main()
