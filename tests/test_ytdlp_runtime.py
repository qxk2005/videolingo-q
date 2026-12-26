import importlib.metadata
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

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

    def test_inspect_youtube_cookiefile(self):
        now_ts = 1800000000
        future = now_ts + 3600
        past = now_ts - 3600

        def _write_cookies(lines):
            fd, path = tempfile.mkstemp(prefix="yt_cookie_test_", suffix=".txt")
            os.close(fd)
            with open(path, "w", encoding="utf-8") as f:
                f.write("# Netscape HTTP Cookie File\n")
                for line in lines:
                    f.write(line + "\n")
            self.addCleanup(lambda p=path: os.path.exists(p) and os.remove(p))
            return path

        missing_login = _write_cookies([
            f".youtube.com\tTRUE\t/\tTRUE\t{future}\t__Secure-3PAPISID\tdummy_api",
            f".youtube.com\tTRUE\t/\tTRUE\t{future}\t__Secure-3PSID\tdummy_sid",
        ])
        info_missing = _1_ytdlp.inspect_youtube_cookiefile(missing_login, now=now_ts)
        self.assertTrue(info_missing["file_exists"])
        self.assertFalse(info_missing["has_auth_cookie"])
        self.assertFalse(info_missing["has_login_info"])
        self.assertTrue(info_missing["has_sapisid"])
        self.assertTrue(info_missing["auth_issue"])

        expired_login = _write_cookies([
            f".youtube.com\tTRUE\t/\tTRUE\t{past}\tLOGIN_INFO\tdummy_login",
            f".youtube.com\tTRUE\t/\tTRUE\t{future}\tSAPISID\tdummy_api",
        ])
        info_expired = _1_ytdlp.inspect_youtube_cookiefile(expired_login, now=now_ts)
        self.assertFalse(info_expired["has_auth_cookie"])
        self.assertFalse(info_expired["has_login_info"])
        self.assertTrue(info_expired["has_sapisid"])
        self.assertTrue(info_expired["auth_issue"])

        valid_file = _write_cookies([
            f"#HttpOnly_.youtube.com\tTRUE\t/\tTRUE\t{future}\tLOGIN_INFO\tdummy_login",
            f".youtube.com\tTRUE\t/\tTRUE\t{future}\t__Secure-3PAPISID\tdummy_api",
        ])
        info_valid = _1_ytdlp.inspect_youtube_cookiefile(valid_file, now=now_ts)
        self.assertTrue(info_valid["has_auth_cookie"])
        self.assertTrue(info_valid["has_login_info"])
        self.assertTrue(info_valid["has_sapisid"])
        self.assertEqual(info_valid["auth_issue"], "")

    def test_add_cookies_options_fallback_and_non_youtube(self):
        future = 2000000000

        def _make_cookie_file(lines):
            fd, path = tempfile.mkstemp(prefix="yt_opts_test_", suffix=".txt")
            os.close(fd)
            with open(path, "w", encoding="utf-8") as f:
                f.write("# Netscape HTTP Cookie File\n" + "\n".join(lines) + "\n")
            self.addCleanup(lambda p=path: os.path.exists(p) and os.remove(p))
            return path

        stale_cookie = _make_cookie_file([
            f".youtube.com\tTRUE\t/\tTRUE\t{future}\t__Secure-3PAPISID\tdummy_api",
        ])
        valid_cookie = _make_cookie_file([
            f"#HttpOnly_.youtube.com\tTRUE\t/\tTRUE\t{future}\tLOGIN_INFO\tdummy_login",
            f".youtube.com\tTRUE\t/\tTRUE\t{future}\tSAPISID\tdummy_api",
        ])

        def _cfg_loader(cookie_path, browser="chrome"):
            def _load(key):
                return {
                    "youtube.cookies_path": cookie_path,
                    "youtube.cookies_from_browser": browser,
                    "proxy": "",
                }.get(key, "")
            return _load

        with mock.patch.object(_1_ytdlp, "load_key", side_effect=_cfg_loader(stale_cookie, "chrome")):
            yt_opts = {}
            _1_ytdlp._add_cookies_options(yt_opts, url="https://www.youtube.com/watch?v=uIYC_sSjw4M")
            self.assertNotIn("cookiefile", yt_opts)
            self.assertEqual(yt_opts.get("cookiesfrombrowser"), ("chrome",))

            bili_opts = {}
            _1_ytdlp._add_cookies_options(bili_opts, url="https://www.bilibili.com/video/BV1xx")
            self.assertEqual(bili_opts.get("cookiefile"), stale_cookie)
            self.assertNotIn("cookiesfrombrowser", bili_opts)

        with mock.patch.object(_1_ytdlp, "load_key", side_effect=_cfg_loader(valid_cookie, "chrome")):
            yt_opts_valid = {}
            _1_ytdlp._add_cookies_options(yt_opts_valid, url="https://youtu.be/uIYC_sSjw4M")
            self.assertEqual(yt_opts_valid.get("cookiefile"), valid_cookie)
            self.assertNotIn("cookiesfrombrowser", yt_opts_valid)

    def test_is_youtube_auth_error(self):
        self.assertTrue(_1_ytdlp._is_youtube_auth_error("Sign in to confirm you\u2019re not a bot."))
        self.assertTrue(_1_ytdlp._is_youtube_auth_error("Sign in to confirm you're not a bot."))
        self.assertTrue(_1_ytdlp._is_youtube_auth_error("player response playability status: LOGIN_REQUIRED"))
        self.assertTrue(_1_ytdlp._is_youtube_auth_error("The provided YouTube account cookies are no longer valid."))
        self.assertFalse(_1_ytdlp._is_youtube_auth_error("Video unavailable"))

    def test_runtime_browser_cookie_fallback(self):
        calls = []

        def _fake_subprocess(py_bin, mode, url, opts):
            calls.append((mode, dict(opts)))
            if opts.get("cookiefile"):
                raise RuntimeError("ERROR: [youtube] uIYC_sSjw4M: Sign in to confirm you\u2019re not a bot.")
            if opts.get("cookiesfrombrowser") == ("chrome",):
                return {"id": "uIYC_sSjw4M", "title": "ok"} if mode == "extract_info" else None
            raise RuntimeError("unexpected opts")

        def _load(key):
            return "chrome" if key == "youtube.cookies_from_browser" else ""

        with (
            mock.patch.object(_1_ytdlp, "_ensure_ytdlp_python", return_value="/fake/python"),
            mock.patch.object(_1_ytdlp, "_run_ytdlp_in_subprocess", side_effect=_fake_subprocess),
            mock.patch.object(_1_ytdlp, "load_key", side_effect=_load),
        ):
            info = _1_ytdlp.extract_info_ytdlp(
                "https://www.youtube.com/watch?v=uIYC_sSjw4M",
                {"cookiefile": "/tmp/stale.txt"},
            )
            self.assertEqual(info["title"], "ok")
            self.assertEqual(len(calls), 2)
            self.assertIn("cookiefile", calls[0][1])
            self.assertNotIn("cookiefile", calls[1][1])
            self.assertEqual(calls[1][1]["cookiesfrombrowser"], ("chrome",))

            calls.clear()
            _1_ytdlp.run_ytdlp_download(
                "https://www.youtube.com/watch?v=uIYC_sSjw4M",
                {"cookiefile": "/tmp/stale.txt"},
            )
            self.assertEqual(len(calls), 2)
            self.assertIn("cookiefile", calls[0][1])
            self.assertNotIn("cookiefile", calls[1][1])
            self.assertEqual(calls[1][1]["cookiesfrombrowser"], ("chrome",))

    def test_isolated_cookiefile_protects_source_file(self):
        original_content = "# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t2000000000\tLOGIN_INFO\tdummy\n"
        for label, ctx_fn in (
            ("worker", _ytdlp_worker._isolated_cookiefile_opts),
            ("core", _1_ytdlp._isolated_cookiefile_opts),
        ):
            with self.subTest(label=label):
                fd, src_path = tempfile.mkstemp(prefix=f"yt_src_{label}_", suffix=".txt")
                os.close(fd)
                with open(src_path, "w", encoding="utf-8") as f:
                    f.write(original_content)
                self.addCleanup(lambda p=src_path: os.path.exists(p) and os.remove(p))

                seen_tmp = ""
                with ctx_fn({"cookiefile": src_path, "skip_download": True}) as safe_opts:
                    seen_tmp = safe_opts["cookiefile"]
                    self.assertNotEqual(os.path.realpath(seen_tmp), os.path.realpath(src_path))
                    self.assertTrue(os.path.isfile(seen_tmp))
                    with open(seen_tmp, "w", encoding="utf-8") as f:
                        f.write("# overwritten by yt-dlp\n")

                self.assertFalse(os.path.exists(seen_tmp))
                with open(src_path, "r", encoding="utf-8") as f:
                    self.assertEqual(f.read(), original_content)

    def test_browser_cookie_db_missing_error_diagnostic(self):
        orig_err = 'ERROR: could not find chrome cookies database in "/Users/test/Library/Application Support/Google/Chrome"'

        with (
            mock.patch.object(_1_ytdlp, "_ensure_ytdlp_python", return_value="/fake/python"),
            mock.patch.object(_1_ytdlp, "_run_ytdlp_in_subprocess", side_effect=RuntimeError(orig_err)),
            mock.patch.object(_1_ytdlp, "load_key", return_value="chrome"),
        ):
            with self.assertRaises(RuntimeError) as ctx:
                _1_ytdlp.extract_info_ytdlp(
                    "https://www.youtube.com/watch?v=uIYC_sSjw4M",
                    {"cookiesfrombrowser": ("chrome",)},
                )
            err_msg = str(ctx.exception)
            self.assertIn("could not find chrome cookies database", err_msg)
            self.assertIn("沙盒", err_msg)
            self.assertIn("LOGIN_INFO", err_msg)
            self.assertIn("127.0.0.1:8502", err_msg)


if __name__ == "__main__":
    unittest.main()
