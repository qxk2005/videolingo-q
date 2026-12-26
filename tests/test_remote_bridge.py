import asyncio
import json
import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import httpx

from backend.remote_bridge import (
    RemoteRelayBridge,
    build_pairing_uri,
    compact_workspace_snapshot,
    generate_pairing_qr_svg,
    mask_relay_url,
    mask_secret,
    normalize_worker_url,
    resolve_safe_output_path,
    sync_token_to_cloudflare_worker,
    worker_http_to_ws,
)
from core.utils import bark_notifier


class TestRemoteBridgeHelpers(unittest.TestCase):
    def test_url_and_secret_masking(self):
        self.assertEqual(normalize_worker_url("https://relay.example.workers.dev/"), "https://relay.example.workers.dev")
        self.assertEqual(normalize_worker_url("ftp://bad.example.com"), "")
        self.assertEqual(
            worker_http_to_ws("https://relay.example.workers.dev", "home_mac"),
            "wss://relay.example.workers.dev/api/ws?role=mac&room=home_mac",
        )
        self.assertEqual(
            worker_http_to_ws("http://127.0.0.1:8787", "dev"),
            "ws://127.0.0.1:8787/api/ws?role=mac&room=dev",
        )
        masked_url = mask_relay_url("https://videolingo-relay.example.workers.dev")
        self.assertNotIn("videolingo-relay", masked_url)
        self.assertEqual(mask_secret("abcdefghijklmnop"), "abcd***mnop")
        self.assertEqual(mask_secret("short"), "***")

    def test_build_pairing_uri(self):
        uri = build_pairing_uri("https://relay.example.workers.dev/", "tok_123+abc", "my-room")
        self.assertTrue(uri.startswith("videolingoremote://pair?"))
        self.assertIn("url=https%3A%2F%2Frelay.example.workers.dev", uri)
        self.assertIn("token=tok_123%2Babc", uri)
        self.assertIn("room=my-room", uri)

    def test_generate_pairing_qr_svg_has_viewbox_and_quiet_zone(self):
        uri = build_pairing_uri("https://relay.example.workers.dev/", "a" * 64, "default")
        svg = generate_pairing_qr_svg(uri)
        self.assertIsNotNone(svg)
        assert svg is not None
        open_tag = svg.split(">", 1)[0]
        self.assertIn('viewBox="0 0 ', open_tag)
        self.assertNotIn('width="', open_tag)
        self.assertNotIn('height="', open_tag)
        self.assertIn("#fff", svg)
        self.assertIn("#000", svg)

    def test_resolve_safe_output_path_prevents_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = os.path.join(tmp, "output")
            os.makedirs(out_dir, exist_ok=True)
            safe_file = os.path.join(out_dir, "cover.jpg")
            with open(safe_file, "wb") as f:
                f.write(b"jpegdata")
            secret_file = os.path.join(tmp, "secret.txt")
            with open(secret_file, "wb") as f:
                f.write(b"nope")

            self.assertEqual(
                resolve_safe_output_path("/api/media/cover.jpg", output_dir=out_dir),
                os.path.realpath(safe_file),
            )
            self.assertIsNone(resolve_safe_output_path("/api/media/../secret.txt", output_dir=out_dir))
            self.assertIsNone(resolve_safe_output_path("../../etc/passwd", output_dir=out_dir))

    def test_compact_snapshot_trims_lines(self):
        lines = [{"number": i, "text": f"line {i}"} for i in range(260)]
        full = {
            "video": {"exists": True, "title": "Demo"},
            "stage_b": {"steps": []},
            "stage_c": {"steps": [], "speaker_review": {"available": True, "speakers": [], "lines": lines}},
            "task": {"running": False},
            "logs": [f"log {i}" for i in range(150)],
        }
        snap = compact_workspace_snapshot(full)
        self.assertEqual(len(snap["stage_c"]["speaker_review"]["lines"]), 200)
        self.assertEqual(snap["stage_c"]["speaker_review"]["total_lines"], 260)
        self.assertEqual(len(snap["logs"]), 120)

    def test_compute_log_delta_emits_first_batch_and_incremental(self):
        bridge = RemoteRelayBridge(
            get_state_fn=lambda: {},
            get_logs_fn=lambda: [],
            local_api_base="http://127.0.0.1:8502",
        )
        self.assertEqual(bridge._compute_log_delta([]), [])
        first = ["[01:00:01] line 1", "[01:00:02] line 2"]
        self.assertEqual(bridge._compute_log_delta(first), first)
        self.assertEqual(bridge._compute_log_delta(first), [])
        second = first + ["[01:00:03] line 3", "[01:00:04] line 4"]
        self.assertEqual(bridge._compute_log_delta(second), ["[01:00:03] line 3", "[01:00:04] line 4"])


class TestRemoteBridgeDispatch(unittest.TestCase):
    def _make_bridge(self, state=None):
        return RemoteRelayBridge(
            get_state_fn=lambda: state or {"video": {}, "stage_c": {"speaker_review": {"speakers": []}}},
            get_logs_fn=lambda: [],
            local_api_base="http://127.0.0.1:8502",
        )

    def test_reject_unknown_action(self):
        bridge = self._make_bridge()

        async def _run():
            async with httpx.AsyncClient() as client:
                return await bridge.dispatch_command(action="rm_rf", payload={}, local_http=client)

        res = asyncio.run(_run())
        self.assertFalse(res["ok"])
        self.assertEqual(res["status"], 400)

    def test_dispatch_download_and_save_speakers_continue(self):
        recorded = []

        def handler(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content.decode("utf-8")) if request.content else None
            recorded.append((request.method, str(request.url), body))
            return httpx.Response(200, json={"status": "started"})

        transport = httpx.MockTransport(handler)
        bridge = self._make_bridge()

        async def _run():
            async with httpx.AsyncClient(transport=transport) as client:
                r1 = await bridge.dispatch_command(
                    action="download_video",
                    payload={"url": "https://youtu.be/abc", "resolution": "720", "subtitle_only": False},
                    local_http=client,
                )
                r2 = await bridge.dispatch_command(
                    action="save_speakers",
                    payload={"speakers": [{"speaker_id": "SPEAKER_00", "gender": "male", "voice": ""}], "and_continue": True},
                    local_http=client,
                )
                return r1, r2

        r1, r2 = asyncio.run(_run())
        self.assertTrue(r1["ok"])
        self.assertTrue(r2["ok"])
        self.assertEqual(recorded[0][0], "POST")
        self.assertTrue(recorded[0][1].endswith("/api/video/download"))
        self.assertEqual(recorded[0][2]["resolution"], "720")
        self.assertTrue(recorded[1][1].endswith("/api/speakers/save"))
        self.assertIn("/api/pipeline/dubbing/start?force_continue=true", recorded[2][1])


class TestBarkAutoDeepLink(unittest.TestCase):
    def test_auto_deep_link_waiting_confirm_and_error(self):
        captured = []

        def fake_load_key(key, ignore_overrides=True):
            if key == "notifications.bark":
                return {"enabled": True, "server_url": "https://bark.example.test/key", "url": ""}
            if key == "remote_relay":
                return {"enabled": True, "auto_deep_link_bark": True}
            return None

        def fake_send(**kwargs):
            captured.append(kwargs)
            return {"ok": True, "status_code": 200, "message": "success", "via": "direct", "endpoint_masked": "masked"}

        with patch.object(bark_notifier, "load_key", side_effect=fake_load_key), patch.object(
            bark_notifier, "send_bark_notification", side_effect=fake_send
        ):
            bark_notifier.notify_task_event("waiting_confirm", "配音", title_text="Demo", async_send=False)
            bark_notifier.notify_task_event("error", "下载", title_text="Demo", error_detail="boom", async_send=False)

        self.assertEqual(captured[0]["url"], "videolingoremote://open?stage=dubbing")
        self.assertEqual(captured[1]["url"], "videolingoremote://open?tab=logs")


class TestSyncTokenToCloudflareWorker(unittest.TestCase):
    def test_sync_token_to_cloudflare_worker_success_and_redaction(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "wrangler.toml"), "w", encoding="utf-8") as f:
                f.write("name = 'test'\n")

            fake_token = "super_secret_test_token_987654"
            ok_proc = MagicMock(returncode=0, stdout=b"Success", stderr=b"")
            with patch("backend.remote_bridge.subprocess.run", return_value=ok_proc) as run_mock:
                ok, msg = sync_token_to_cloudflare_worker(fake_token, relay_worker_dir=tmp)
                self.assertTrue(ok)
                self.assertIn("已同步", msg)
                args, kwargs = run_mock.call_args
                self.assertEqual(args[0], ["npx", "wrangler", "secret", "put", "RELAY_TOKEN"])
                self.assertEqual(kwargs["input"], (fake_token + "\n").encode("utf-8"))
                self.assertEqual(kwargs["cwd"], tmp)

            fail_proc = MagicMock(returncode=1, stdout=b"", stderr=f"bad auth {fake_token}".encode("utf-8"))
            with patch("backend.remote_bridge.subprocess.run", return_value=fail_proc):
                ok, msg = sync_token_to_cloudflare_worker(fake_token, relay_worker_dir=tmp)
                self.assertFalse(ok)
                self.assertNotIn(fake_token, msg)
                self.assertIn("***", msg)


if __name__ == "__main__":
    unittest.main()
