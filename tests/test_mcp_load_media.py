import unittest
from unittest.mock import patch

from backend import mcp_server


class TestMcpLoadMediaNoAudio(unittest.TestCase):
    def _get_tool(self, name):
        for tool in mcp_server.MCP_TOOLS:
            if tool["name"] == name:
                return tool
        self.fail(f"未找到 MCP 工具: {name}")

    def test_schema_only_exposes_no_audio_on_load_media(self):
        load_media = self._get_tool("videolingo_load_media")
        props = load_media["inputSchema"]["properties"]
        self.assertIn("no_audio", props)
        self.assertEqual(props["no_audio"]["type"], "boolean")
        self.assertIs(props["no_audio"]["default"], False)

        for other_name in ("videolingo_one_shot_process", "videolingo_batch_add_tasks"):
            other = self._get_tool(other_name)
            self.assertNotIn("no_audio", other["inputSchema"]["properties"])

    @patch.object(mcp_server, "_wait_and_summarize_status", return_value={"ok": True})
    @patch.object(mcp_server, "_api_request", return_value={"status": "started"})
    def test_no_audio_true_echoes_without_forwarding_to_backend(self, mock_api, _mock_wait):
        res = mcp_server.execute_mcp_tool(
            "videolingo_load_media",
            {
                "url": "https://example.com/watch?v=test",
                "no_audio": True,
                "wait_seconds": 0,
            },
        )
        mock_api.assert_called_once_with(
            "POST",
            "/api/video/download",
            payload={
                "url": "https://example.com/watch?v=test",
                "resolution": "1080",
                "subtitle_only": False,
            },
        )
        self.assertEqual(res["results"]["download_video"], {"status": "started", "no_audio": True})

    @patch.object(mcp_server, "_wait_and_summarize_status", return_value={"ok": True})
    @patch.object(mcp_server, "_api_request", return_value={"status": "started"})
    def test_no_audio_omitted_or_false_preserves_response(self, mock_api, _mock_wait):
        for extra in ({}, {"no_audio": False}):
            mock_api.reset_mock()
            res = mcp_server.execute_mcp_tool(
                "videolingo_load_media",
                {
                    "url": "https://example.com/watch?v=test",
                    "wait_seconds": 0,
                    **extra,
                },
            )
            mock_api.assert_called_once_with(
                "POST",
                "/api/video/download",
                payload={
                    "url": "https://example.com/watch?v=test",
                    "resolution": "1080",
                    "subtitle_only": False,
                },
            )
            self.assertEqual(res["results"]["download_video"], {"status": "started"})
            self.assertNotIn("no_audio", res["results"]["download_video"])

    @patch.object(mcp_server, "_wait_and_summarize_status", return_value={"ok": True})
    @patch.object(mcp_server, "_api_request", return_value={"status": "started"})
    def test_subtitle_only_and_no_audio_together(self, mock_api, _mock_wait):
        res = mcp_server.execute_mcp_tool(
            "videolingo_load_media",
            {
                "url": "https://example.com/watch?v=test",
                "subtitle_only": True,
                "no_audio": True,
                "wait_seconds": 0,
            },
        )
        mock_api.assert_called_once_with(
            "POST",
            "/api/video/download",
            payload={
                "url": "https://example.com/watch?v=test",
                "resolution": "1080",
                "subtitle_only": True,
            },
        )
        self.assertEqual(res["results"]["download_video"], {"status": "started", "no_audio": True})


if __name__ == "__main__":
    unittest.main()
