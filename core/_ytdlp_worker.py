"""Standalone yt-dlp worker executed in a Python 3.11+ interpreter (e.g., .ytdlp_venv)."""
import json
import sys
import traceback


def _configure_stdio():
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
            except Exception:
                pass


def _restore_ydl_opts(opts: dict, mode: str) -> dict:
    restored = dict(opts or {})
    if "cookiesfrombrowser" in restored and isinstance(restored["cookiesfrombrowser"], list):
        restored["cookiesfrombrowser"] = tuple(restored["cookiesfrombrowser"])
    if "remote_components" in restored and isinstance(restored["remote_components"], list):
        restored["remote_components"] = set(restored["remote_components"])
    if mode == "download":
        restored.setdefault("progress_with_newline", True)
    return restored


def _serialize_info(info: dict) -> dict:
    if not isinstance(info, dict):
        return {}
    keys = (
        "id",
        "title",
        "thumbnail",
        "uploader",
        "channel",
        "duration",
        "subtitles",
        "automatic_captions",
    )
    return {k: info.get(k) for k in keys if k in info}


def _write_result(result_file: str, payload: dict) -> None:
    if not result_file:
        return
    with open(result_file, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)


def main() -> int:
    _configure_stdio()
    result_file = ""
    try:
        raw = sys.stdin.read()
        req = json.loads(raw) if raw.strip() else {}
        mode = req.get("mode")
        url = req.get("url")
        result_file = req.get("result_file") or ""
        ydl_opts = _restore_ydl_opts(req.get("ydl_opts") or {}, mode=mode)

        from yt_dlp import YoutubeDL

        if mode == "extract_info":
            with YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
            _write_result(result_file, {"ok": True, "data": _serialize_info(info)})
            return 0
        elif mode == "download":
            with YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
            _write_result(result_file, {"ok": True, "data": None})
            return 0
        else:
            raise ValueError(f"Unsupported yt-dlp worker mode: {mode}")
    except Exception as e:
        try:
            _write_result(
                result_file,
                {"ok": False, "error": str(e), "error_type": type(e).__name__},
            )
        except Exception:
            pass
        traceback.print_exc(file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
