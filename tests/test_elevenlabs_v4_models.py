"""Exercise the preview and timestamped dubbing request without paid API calls."""
import base64
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

tts = import_module("core.tts_backend.elevenlabs_tts")
config = import_module("core.utils.config_utils")


class ElevenLabsV4ModelsTest(unittest.TestCase):
    def test_default_and_legacy_migration_use_turbo_without_clobbering_choices(self):
        self.assertEqual(tts.DEFAULT_ELEVENLABS_MODEL, "eleven_v4_turbo")
        self.assertIn("eleven_v4", tts.ELEVENLABS_MODELS)
        cases = (
            ("", False, "eleven_v4_turbo"),
            ("eleven_multilingual_v2", False, "eleven_v4_turbo"),
            ("eleven_multilingual_v2", True, "eleven_multilingual_v2"),
            ("eleven_v4", False, "eleven_v4"),
            ("eleven_v4", True, "eleven_v4"),
            ("eleven_v3", True, "eleven_v3"),
            ("eleven_v4_turbo", False, "eleven_v4_turbo"),
        )
        for old_value, migrated, expected in cases:
            with self.subTest(old_value=old_value, migrated=migrated):
                values = {
                    "elevenlabs_tts.model_id": old_value,
                    "elevenlabs_tts.v4_default_migrated": migrated,
                }
                with patch.object(tts, "load_key", side_effect=values.get), patch.object(
                    tts, "update_key", side_effect=values.__setitem__
                ):
                    self.assertEqual(tts.get_elevenlabs_model_id(), expected)
                    self.assertTrue(values["elevenlabs_tts.v4_default_migrated"])

    def test_selected_model_reaches_both_http_payloads(self):
        audio = bytes(480)
        response = Mock(status_code=200, headers={}, content=b"mock-preview")
        response.json.return_value = {
            "audio_base64": base64.b64encode(audio).decode("ascii"),
            "alignment": {
                "characters": ["你", "好"],
                "character_start_times_seconds": [0.0, 0.005],
                "character_end_times_seconds": [0.005, 0.010],
            },
        }
        with TemporaryDirectory() as d, patch.object(tts, "get_elevenlabs_api_key", return_value="mock-key"), patch.object(
            tts, "get_elevenlabs_base_url", return_value="https://api.example.invalid"
        ), patch.object(tts, "resolve_elevenlabs_voice", return_value="test-voice"), patch.object(
            tts, "_get_requests_proxies", return_value={}
        ), patch.object(tts.requests, "post", side_effect=AssertionError("real HTTP is disabled")), patch.object(
            tts, "guarded_post", return_value=response
        ) as post:
            for model in ("eleven_v4", "eleven_v4_turbo"):
                for timestamped in (False, True):
                    with self.subTest(model=model, timestamped=timestamped), config.runtime_config_overrides({
                        "elevenlabs_tts.model_id": model,
                        "elevenlabs_tts.v4_default_migrated": True,
                    }):
                        post.reset_mock()
                        path = Path(d) / ("processed.wav" if timestamped else "preview.mp3")
                        result = tts.elevenlabs_tts("你好", str(path), return_words=timestamped)
                        post.assert_called_once()
                        args, kwargs = post.call_args
                        self.assertEqual(kwargs["json"]["model_id"], model)
                        self.assertEqual(kwargs["json"]["text"], "你好")
                        self.assertEqual("/with-timestamps" in args[1], timestamped)
                        if timestamped:
                            self.assertEqual(result["model_id"], model)
                            self.assertEqual(result["sample_rate"], 24000)
                            self.assertTrue(result["words"])
                            self.assertEqual(path.read_bytes()[:4], b"RIFF")
                        else:
                            self.assertTrue(result)
                            self.assertEqual(path.read_bytes(), b"mock-preview")


if __name__ == "__main__":
    unittest.main()
