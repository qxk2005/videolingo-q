import importlib.metadata
import os
import subprocess
import sys
import unittest

from core import _1_ytdlp, _ytdlp_worker


def _ver_tuple(ver_str: str):
    parts = []
    for tok in ver_str.split("."):
        num = ""
        for ch in tok:
            if ch.isdigit():
                num += ch
            else:
                break
        if num:
            parts.append(int(num))
    return tuple(parts)


class TestYtdlpRuntime(unittest.TestCase):
    def test_sanitize_and_restore_ydl_opts(self):
        raw_opts = {
            "cookiesfrombrowser": ("chrome",),
            "remote_components": {"ejs:github", "ejs:npm"},
            "js_runtimes": {"deno": {}, "node": {}, "quickjs": {}},
            "progress_hooks": [lambda _d: None],
            "custom_cb": lambda x: x,
            "format": "bestvideo+bestaudio/best",
        }
        sanitized = _1_ytdlp._sanitize_ydl_opts_for_json(raw_opts)
        self.assertNotIn("progress_hooks", sanitized)
        self.assertNotIn("custom_cb", sanitized)
        self.assertEqual(sanitized["cookiesfrombrowser"], ["chrome"])
        self.assertCountEqual(sanitized["remote_components"], ["ejs:github", "ejs:npm"])

        restored_dl = _ytdlp_worker._restore_ydl_opts(sanitized, mode="download")
        self.assertEqual(restored_dl["cookiesfrombrowser"], ("chrome",))
        self.assertEqual(restored_dl["remote_components"], {"ejs:github", "ejs:npm"})
        self.assertTrue(restored_dl["progress_with_newline"])

        restored_info = _ytdlp_worker._restore_ydl_opts(sanitized, mode="extract_info")
        self.assertNotIn("progress_with_newline", restored_info)

    def test_isolated_python_and_versions(self):
        py_bin = _1_ytdlp._ensure_ytdlp_python()
        if sys.version_info < (3, 11):
            self.assertIsNotNone(py_bin)
            expected_venv = os.path.realpath(_1_ytdlp._venv_python_path(_1_ytdlp._YTDLP_VENV_DIR))
            self.assertEqual(os.path.realpath(py_bin), expected_venv)
            check_code = (
                "import importlib.metadata as m, yt_dlp, json; "
                "print(json.dumps({'yt_dlp': yt_dlp.version.__version__, 'ejs': m.version('yt-dlp-ejs')}))"
            )
            out = subprocess.check_output([py_bin, "-c", check_code], text=True, timeout=10).strip()
            import json
            info = json.loads(out)
            self.assertGreaterEqual(_ver_tuple(info["yt_dlp"]), (2026, 12, 12))
            self.assertGreaterEqual(_ver_tuple(info["ejs"]), (0, 9, 0))
        else:
            self.assertIsNone(py_bin)
            self.assertGreaterEqual(_ver_tuple(importlib.metadata.version("yt-dlp")), (2026, 12, 12))

    def test_worker_subprocess_error_passthrough(self):
        py_bin = _1_ytdlp._ensure_ytdlp_python() or sys.executable
        with self.assertRaises(RuntimeError) as ctx:
            _1_ytdlp._run_ytdlp_in_subprocess(py_bin, "unsupported_mode", "https://example.com", {})
        self.assertIn("Unsupported yt-dlp worker mode: unsupported_mode", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
