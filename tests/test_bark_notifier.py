import os
import tempfile
import unittest
from unittest import mock

import requests

from core.utils import bark_notifier, config_utils


class TestBarkNotifier(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.cfg_path = os.path.join(self.tmpdir.name, "config.yaml")
        with open(self.cfg_path, "w", encoding="utf-8") as f:
            f.write("proxy: 'http://127.0.0.1:7890'\nnotifications:\n  bark:\n    enabled: true\n    server_url: 'https://example-bark.workers.dev/abcdef1234567890abcdef1234567890'\n")
        self.cfg_patcher = mock.patch.object(config_utils, "CONFIG_PATH", self.cfg_path)
        self.cfg_patcher.start()

    def tearDown(self):
        self.cfg_patcher.stop()
        self.tmpdir.cleanup()

    def test_mask_bark_url(self):
        masked = bark_notifier.mask_bark_url("https://demo-bark.example.dev/a1b2c3d4e5f67890a1b2c3d4e5f67890a1b2c3d4e5f67890")
        self.assertEqual(masked, "https://demo-bark.example.dev/a1b2***7890")
        self.assertNotIn("a1b2c3d4e5f67890a1b2c3d4e5f67890a1b2c3d4e5f67890", masked)
        masked_dual = bark_notifier.mask_bark_url("https://demo-bark.example.dev/a1b2c3d4e5f67890a1b2c3d4e5f67890a1b2c3d4e5f67890/FakeDeviceKey123456789/push")
        self.assertEqual(masked_dual, "https://demo-bark.example.dev/a1b2***7890/Fake***6789/push")
        self.assertNotIn("FakeDeviceKey123456789", masked_dual)
        self.assertEqual(bark_notifier.mask_bark_url(""), "")
        self.assertEqual(bark_notifier.mask_bark_url("https://api.day.app"), "https://api.day.app")

    def test_build_bark_payload(self):
        p = bark_notifier.build_bark_payload(
            title="t" * 150,
            body="b" * 1200,
            subtitle="s" * 150,
            group="VideoLingo",
            level="critical",
            sound="alarm",
            is_archive=True,
            icon="",
            url="",
        )
        self.assertLessEqual(len(p["title"]), 120)
        self.assertLessEqual(len(p["body"]), 1000)
        self.assertLessEqual(len(p["subtitle"]), 120)
        self.assertEqual(p["group"], "VideoLingo")
        self.assertEqual(p["level"], "critical")
        self.assertEqual(p["volume"], 5)
        self.assertEqual(p["sound"], "alarm")
        self.assertEqual(p["isArchive"], "1")
        self.assertNotIn("icon", p)
        self.assertNotIn("url", p)

        p2 = bark_notifier.build_bark_payload(
            title="done",
            body="ok",
            level="invalid_level",
            is_archive=False,
            icon="https://example.com/icon.png",
            url="https://example.com",
        )
        self.assertEqual(p2["level"], "active")
        self.assertEqual(p2["isArchive"], "0")
        self.assertNotIn("subtitle", p2)
        self.assertNotIn("volume", p2)
        self.assertEqual(p2["icon"], "https://example.com/icon.png")
        self.assertEqual(p2["url"], "https://example.com")

    def _make_resp(self, status_code=200, json_body=None):
        resp = mock.MagicMock(spec=requests.Response)
        resp.status_code = status_code
        resp.text = ""
        if json_body is not None:
            resp.json.return_value = json_body
        else:
            resp.json.side_effect = ValueError("no json")
        return resp

    def test_send_bark_proxy_success(self):
        with mock.patch("core.utils.bark_notifier.requests.post", return_value=self._make_resp(200, {"code": 200, "message": "success"})) as m_post:
            res = bark_notifier.send_bark_notification("Hello", "World", subtitle="Sub", level="active", sound="minuet")
        self.assertTrue(res["ok"])
        self.assertEqual(res["via"], "proxy")
        self.assertEqual(m_post.call_count, 1)
        kwargs = m_post.call_args.kwargs
        self.assertEqual(kwargs["proxies"], {"http": "http://127.0.0.1:7890", "https": "http://127.0.0.1:7890"})
        self.assertEqual(kwargs["json"]["sound"], "minuet")
        self.assertEqual(kwargs["json"]["subtitle"], "Sub")
        self.assertNotIn("device_key", kwargs["json"])

    def test_send_bark_with_device_key_uses_push_endpoint(self):
        with mock.patch("core.utils.bark_notifier.requests.post", return_value=self._make_resp(200, {"code": 200, "message": "success"})) as m_post:
            res = bark_notifier.send_bark_notification(
                "Hello",
                "World",
                config_override={
                    "server_url": "https://example-bark.workers.dev/prefix1234567890",
                    "device_key": "fakeDeviceKey987654",
                },
            )
        self.assertTrue(res["ok"])
        self.assertEqual(m_post.call_args.args[0], "https://example-bark.workers.dev/prefix1234567890/push")
        self.assertEqual(m_post.call_args.kwargs["json"]["device_key"], "fakeDeviceKey987654")
        self.assertIn("/pref***7890/push", res["endpoint_masked"])

    def test_send_bark_proxy_failure_falls_back_to_direct(self):
        with mock.patch(
            "core.utils.bark_notifier.requests.post",
            side_effect=[
                requests.ConnectionError("proxy down"),
                self._make_resp(200, {"code": 200, "message": "ok"}),
            ],
        ) as m_post:
            res = bark_notifier.send_bark_notification("Hello", "World")
        self.assertTrue(res["ok"])
        self.assertEqual(res["via"], "direct")
        self.assertEqual(m_post.call_count, 2)
        self.assertEqual(m_post.call_args_list[1].kwargs["proxies"], {"http": None, "https": None})

    def test_send_bark_direct_and_http_error(self):
        with open(self.cfg_path, "w", encoding="utf-8") as f:
            f.write("proxy: ''\nnotifications:\n  bark:\n    enabled: true\n    server_url: 'https://example-bark.workers.dev/abcdef1234567890abcdef1234567890'\n")
        with mock.patch.dict(os.environ, {}, clear=True):
            with mock.patch(
                "core.utils.bark_notifier.requests.post",
                return_value=self._make_resp(500, {"code": 500, "message": "server error"}),
            ) as m_post:
                res = bark_notifier.send_bark_notification("Hello", "World")
        self.assertFalse(res["ok"])
        self.assertEqual(res["status_code"], 500)
        self.assertEqual(res["via"], "direct")
        self.assertEqual(m_post.call_count, 1)

    def test_notify_task_event_levels_and_toggles(self):
        captured = []

        def _fake_send(**kwargs):
            captured.append(kwargs)
            return {"ok": True, "status_code": 200, "message": "success", "via": "direct", "endpoint_masked": "masked"}

        with mock.patch("core.utils.bark_notifier.send_bark_notification", side_effect=_fake_send):
            bark_notifier.notify_task_event("complete", "配音合成", title_text="Demo", detail="完成", elapsed_sec=75, async_send=False)
            bark_notifier.notify_task_event("waiting_confirm", "说话人确认", title_text="Demo", detail="请确认", async_send=False)
            bark_notifier.notify_task_event("error", "字幕生成", title_text="Demo", detail="boom", async_send=False)

        self.assertEqual(len(captured), 3)
        self.assertEqual((captured[0]["level"], captured[0]["sound"]), ("active", "minuet"))
        self.assertIn("1分15秒", captured[0]["body"])
        self.assertEqual((captured[1]["level"], captured[1]["sound"]), ("timeSensitive", "anticipate"))
        self.assertEqual((captured[2]["level"], captured[2]["sound"]), ("timeSensitive", "alarm"))

        with open(self.cfg_path, "w", encoding="utf-8") as f:
            f.write("notifications:\n  bark:\n    enabled: true\n    server_url: 'https://example-bark.workers.dev/abcdef1234567890abcdef1234567890'\n    notify_on_complete: false\n")
        captured.clear()
        with mock.patch("core.utils.bark_notifier.send_bark_notification", side_effect=_fake_send):
            res_skip = bark_notifier.notify_task_event("complete", "配音合成", async_send=False)
            self.assertIsNone(res_skip)
            self.assertEqual(len(captured), 0)

        with open(self.cfg_path, "w", encoding="utf-8") as f:
            f.write("notifications:\n  bark:\n    enabled: false\n    server_url: 'https://example-bark.workers.dev/abcdef1234567890abcdef1234567890'\n")
        with mock.patch("core.utils.bark_notifier.send_bark_notification", side_effect=_fake_send):
            res_off = bark_notifier.notify_task_event("error", "配音合成", async_send=False)
            self.assertIsNone(res_off)
            self.assertEqual(len(captured), 0)

    def test_notify_task_event_metadata_and_error_detail(self):
        captured = []

        def _fake_send(**kwargs):
            captured.append(kwargs)
            return {"ok": True, "status_code": 200, "message": "success", "via": "direct", "endpoint_masked": "masked"}

        with mock.patch("core.utils.bark_notifier.send_bark_notification", side_effect=_fake_send):
            bark_notifier.notify_task_event(
                "complete",
                "配音合成",
                elapsed_sec=125,
                async_send=False,
                metadata={
                    "title": "Sample Tech Video",
                    "uploader": "TechChannel",
                    "duration": "12:34",
                    "resolution": "1920x1080",
                    "size": "84.2 MB",
                    "mode": "字幕+配音",
                    "lang": "en→简体中文",
                    "tts": "doubao_tts",
                    "source": "https://youtu.be/dQw4w9WgXcQ",
                    "outputs": ["output_dub.mp4", "src_trans.srt"],
                },
                detail="多角色配音成片合成完成。",
            )
            bark_notifier.notify_task_event(
                "error",
                "视频下载",
                elapsed_sec=18,
                async_send=False,
                error_detail="Sign in to confirm you're not a bot.",
                metadata={
                    "title": "Blocked Video",
                    "failed_step": "下载视频 (1080p)",
                    "error_type": "RuntimeError",
                    "source": "https://www.youtube.com/watch?v=test1234567",
                },
            )
            bark_notifier.notify_task_event(
                "error",
                "字幕生成",
                async_send=False,
                detail="",
                error_detail="",
                metadata={"title": "Empty Err Video"},
            )

        self.assertEqual(len(captured), 3)
        c_body = captured[0]["body"]
        for expected in (
            "🎬 视频：Sample Tech Video",
            "📺 规格：TechChannel · 12:34 · 1920x1080 · 84.2 MB",
            "⚙️ 配置：字幕+配音 · en→简体中文 · doubao_tts",
            "🔗 来源：https://youtu.be/dQw4w9WgXcQ",
            "📦 产物：output_dub.mp4 / src_trans.srt",
            "📝 状态：多角色配音成片合成完成。",
            "⏱️ 耗时：2分05秒",
        ):
            self.assertIn(expected, c_body)

        e_body = captured[1]["body"]
        self.assertIn("🎬 视频：Blocked Video", e_body)
        self.assertIn("📍 失败步骤：下载视频 (1080p)", e_body)
        self.assertIn("⚠️ 错误详情：RuntimeError: Sign in to confirm you're not a bot.", e_body)
        self.assertIn("🔗 来源：https://www.youtube.com/watch?v=test1234567", e_body)
        self.assertIn("RuntimeError: Sign in to confirm you're not a bot.", captured[1]["copy_text"])

        empty_body = captured[2]["body"]
        self.assertIn("⚠️ 错误详情：任务执行异常（未捕获到具体错误文本，请查看后台控制台日志）", empty_body)

        payload_with_copy = bark_notifier.build_bark_payload("t", "b", copy_text="err detail here")
        self.assertEqual(payload_with_copy["copy"], "err detail here")
        self.assertNotIn("autoCopy", payload_with_copy)


if __name__ == "__main__":
    unittest.main()
