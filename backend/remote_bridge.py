"""
macOS <-> Cloudflare Worker (RelayRoom Durable Object) 主动出站桥接客户端。

职责：
1. 读取本地 config.yaml 的 remote_relay 配置（绝不向日志/接口泄露明文 Token）。
2. 通过 websockets 16.x 主动连接 Cloudflare Worker `/api/ws?role=mac&room=<room_id>`。
3. 监听 VideoLingo Q 本地工作台状态与 LOG_BUFFER，实时推送 state_snapshot 与 log_batch。
4. 接收来自 iPhone 客户端的白名单指令，转发至本机 http://127.0.0.1:8502 API（绕过系统代理）。
5. 自动同步封面图并在按需请求时上传说话人原声切片（严格校验路径在 output/ 下）。
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import mimetypes
import os
import re
import secrets
import subprocess
import threading
import time
import urllib.parse
from typing import Any, Callable, Dict, List, Optional, Tuple

import httpx
import websockets

from core.utils.config_utils import load_key

DEFAULT_REMOTE_RELAY_CONFIG: Dict[str, Any] = {
    "enabled": False,
    "worker_url": "",
    "access_token": "",
    "room_id": "default",
    "auto_deep_link_bark": True,
}

ALLOWED_COMMAND_ACTIONS = frozenset(
    {
        "refresh_state",
        "download_video",
        "delete_video",
        "start_subtitle",
        "reapply_terms",
        "reset_subtitles",
        "archive_history",
        "start_dubbing",
        "save_speakers",
        "delete_dubbing",
        "start_one_shot",
        "stop_task",
        "clear_error",
        "fetch_asset",
    }
)

ROOM_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
SAFE_SPEAKER_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
MAX_ASSET_BYTES = int(1.5 * 1024 * 1024)
MAX_SPEAKER_LINES_IN_SNAPSHOT = 200


def _to_bool(val: Any, default: bool = False) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return default
    if isinstance(val, (int, float)):
        return bool(val)
    text = str(val).strip().lower()
    if text in ("1", "true", "yes", "on"):
        return True
    if text in ("0", "false", "no", "off"):
        return False
    return default


def normalize_worker_url(raw_url: str) -> str:
    url = str(raw_url or "").strip().rstrip("/")
    if not url:
        return ""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return ""
    return urllib.parse.urlunparse((parsed.scheme, parsed.netloc, parsed.path.rstrip("/"), "", "", ""))


def worker_http_to_ws(worker_url: str, room_id: str) -> str:
    base = normalize_worker_url(worker_url)
    if not base:
        return ""
    parsed = urllib.parse.urlparse(base)
    ws_scheme = "wss" if parsed.scheme == "https" else "ws"
    path = f"{parsed.path.rstrip('/')}/api/ws"
    query = urllib.parse.urlencode({"role": "mac", "room": room_id or "default"})
    return urllib.parse.urlunparse((ws_scheme, parsed.netloc, path, "", query, ""))


def mask_relay_url(url: str) -> str:
    raw = str(url or "").strip()
    if not raw:
        return ""
    try:
        parsed = urllib.parse.urlparse(raw)
        if not parsed.netloc:
            return "***"
        host = parsed.netloc
        if "." in host:
            parts = host.split(".")
            first = parts[0]
            if len(first) > 6:
                parts[0] = f"{first[:3]}***{first[-2:]}"
            host = ".".join(parts)
        return urllib.parse.urlunparse((parsed.scheme, host, parsed.path, "", "", ""))
    except Exception:
        return "***"


def mask_secret(token: str) -> str:
    raw = str(token or "").strip()
    if not raw:
        return ""
    if len(raw) <= 8:
        return "***"
    return f"{raw[:4]}***{raw[-4:]}"


def generate_access_token() -> str:
    return secrets.token_urlsafe(32)


def sync_token_to_cloudflare_worker(
    token: str,
    relay_worker_dir: Optional[str] = None,
    timeout: float = 45.0,
) -> Tuple[bool, str]:
    """通过 stdin 调用 wrangler secret put RELAY_TOKEN 将新令牌安全同步到 Cloudflare Worker。"""
    clean_token = str(token or "").strip()
    if not clean_token:
        return False, "访问令牌为空，无法同步到 Cloudflare Worker"

    if not relay_worker_dir:
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        relay_worker_dir = os.path.join(root_dir, "relay_worker")

    wrangler_toml = os.path.join(relay_worker_dir, "wrangler.toml")
    if not os.path.isdir(relay_worker_dir) or not os.path.isfile(wrangler_toml):
        return False, f"未找到 relay_worker/wrangler.toml：{relay_worker_dir}"

    env = os.environ.copy()
    env["WRANGLER_HIDE_BANNER"] = "true"
    existing_path = env.get("PATH", "")
    extra_bins = "/opt/homebrew/bin:/usr/local/bin"
    env["PATH"] = f"{extra_bins}:{existing_path}" if existing_path else extra_bins

    try:
        res = subprocess.run(
            ["npx", "wrangler", "secret", "put", "RELAY_TOKEN"],
            cwd=relay_worker_dir,
            input=(clean_token + "\n").encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            timeout=timeout,
        )
    except FileNotFoundError:
        return False, "未找到 npx 命令，请确认 Node.js 已正确安装"
    except subprocess.TimeoutExpired:
        return False, "同步 Cloudflare Worker Secret 超时，请检查网络连接后重试"
    except Exception as exc:
        err = str(exc).replace(clean_token, "***")
        return False, f"调用 wrangler 失败：{err[:200]}"

    if res.returncode == 0:
        return True, "已同步至 Cloudflare Worker"

    raw_err = (
        res.stderr.decode("utf-8", errors="replace").strip()
        or res.stdout.decode("utf-8", errors="replace").strip()
        or f"wrangler 退出码 {res.returncode}"
    )
    sanitized = raw_err.replace(clean_token, "***").replace("\r", " ").replace("\n", " ")
    return False, sanitized[:280]


def build_pairing_uri(worker_url: str, access_token: str, room_id: str = "default") -> str:
    clean_url = normalize_worker_url(worker_url)
    clean_token = str(access_token or "").strip()
    clean_room = str(room_id or "default").strip() or "default"
    query = urllib.parse.urlencode(
        {
            "url": clean_url,
            "token": clean_token,
            "room": clean_room,
        }
    )
    return f"videolingoremote://pair?{query}"


def generate_pairing_qr_svg(pairing_uri: str) -> Optional[str]:
    """若环境安装了 segno 则生成 SVG 二维码，否则优雅降级返回 None。"""
    if not pairing_uri:
        return None
    try:
        import segno  # type: ignore

        buf = io.BytesIO()
        qr = segno.make(pairing_uri, error="m")
        qr.save(
            buf,
            kind="svg",
            scale=5,
            border=4,
            omitsize=True,
            light="#ffffff",
            dark="#000000",
            xmldecl=False,
            svgclass="vl-qr-svg",
        )
        return buf.getvalue().decode("utf-8")
    except Exception:
        return None


def get_remote_relay_config(override: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    merged = dict(DEFAULT_REMOTE_RELAY_CONFIG)
    try:
        stored = load_key("remote_relay", ignore_overrides=True)
        if isinstance(stored, dict):
            for k, v in stored.items():
                if v is not None:
                    merged[k] = v
    except Exception:
        pass
    if isinstance(override, dict):
        for k, v in override.items():
            if v is not None:
                merged[k] = v

    merged["enabled"] = _to_bool(merged.get("enabled"), False)
    merged["worker_url"] = normalize_worker_url(str(merged.get("worker_url") or ""))
    merged["access_token"] = str(merged.get("access_token") or "").strip()
    raw_room = str(merged.get("room_id") or "default").strip() or "default"
    merged["room_id"] = raw_room if ROOM_ID_RE.match(raw_room) else "default"
    merged["auto_deep_link_bark"] = _to_bool(merged.get("auto_deep_link_bark"), True)
    return merged


def resolve_safe_output_path(media_url_or_rel: str, output_dir: str = "output") -> Optional[str]:
    """将 /api/media/... 或相对路径安全解析到 output_dir 内，严防路径穿越。"""
    raw = str(media_url_or_rel or "").strip()
    if not raw:
        return None
    if raw.startswith("/api/media/"):
        rel = raw[len("/api/media/") :]
    else:
        rel = raw.lstrip("/")
    rel = urllib.parse.unquote(rel)
    if not rel or "\x00" in rel:
        return None
    base_abs = os.path.realpath(output_dir)
    target_abs = os.path.realpath(os.path.join(base_abs, rel))
    try:
        if os.path.commonpath([base_abs, target_abs]) != base_abs:
            return None
    except ValueError:
        return None
    if target_abs == base_abs or not os.path.isfile(target_abs):
        return None
    return target_abs


def prepare_asset_bytes(file_path: str) -> Tuple[bytes, str]:
    """读取图片或音频文件；若图片超过 300KB 且 Pillow 可用则压缩为宽 ≤ 800px 的 JPEG。"""
    ext = os.path.splitext(file_path)[1].lower()
    mime_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".m4a": "audio/mp4",
        ".mp4": "audio/mp4",
    }
    content_type = mime_map.get(ext) or (mimetypes.guess_type(file_path)[0] or "application/octet-stream")

    with open(file_path, "rb") as f:
        data = f.read()

    if content_type.startswith("image/") and len(data) > 300 * 1024:
        try:
            from PIL import Image  # type: ignore

            with Image.open(io.BytesIO(data)) as img:
                img = img.convert("RGB")
                if img.width > 800:
                    new_h = max(1, int(round(img.height * (800.0 / img.width))))
                    img = img.resize((800, new_h), Image.Resampling.LANCZOS)
                out = io.BytesIO()
                img.save(out, format="JPEG", quality=82, optimize=True)
                compressed = out.getvalue()
                if 0 < len(compressed) <= MAX_ASSET_BYTES:
                    return compressed, "image/jpeg"
        except Exception:
            pass

    if len(data) > MAX_ASSET_BYTES:
        raise ValueError(f"资源文件过大（{len(data)} 字节），超过 1.5 MB 限制")

    return data, content_type


def compact_workspace_snapshot(full_state: Dict[str, Any], output_dir: str = "output") -> Dict[str, Any]:
    """将 /api/workspace/state 精简为适合实时同步的快照结构。"""
    video = dict(full_state.get("video") or {})
    stage_b = dict(full_state.get("stage_b") or {})
    raw_stage_c = dict(full_state.get("stage_c") or {})
    raw_review = dict(raw_stage_c.get("speaker_review") or {})

    raw_lines = raw_review.get("lines")
    if isinstance(raw_lines, list):
        compact_lines = raw_lines[:MAX_SPEAKER_LINES_IN_SNAPSHOT]
        total_lines = len(raw_lines)
    else:
        compact_lines = []
        total_lines = 0

    raw_review["lines"] = compact_lines
    raw_review["total_lines"] = total_lines
    raw_stage_c["speaker_review"] = raw_review

    cover_version = ""
    cover_url = str(video.get("cover_url") or "")
    if cover_url:
        cover_path = resolve_safe_output_path(cover_url, output_dir=output_dir)
        if cover_path:
            try:
                st = os.stat(cover_path)
                cover_version = hashlib.sha1(f"{cover_path}:{int(st.st_mtime_ns)}:{st.st_size}".encode("utf-8")).hexdigest()[:16]
            except OSError:
                cover_version = ""

    raw_logs = full_state.get("logs")
    logs = list(raw_logs)[-120:] if isinstance(raw_logs, list) else []

    return {
        "video": video,
        "stage_b": stage_b,
        "stage_c": raw_stage_c,
        "task": dict(full_state.get("task") or {}),
        "encoding": list(full_state.get("encoding") or []),
        "logs": logs,
        "cover_version": cover_version,
        "server_time": int(time.time()),
    }


def _safe_json_preview(resp: httpx.Response) -> Any:
    try:
        return resp.json()
    except Exception:
        text = resp.text.strip()
        return {"text": text[:500]} if text else {}


def _extract_error_message(resp: httpx.Response, data: Any) -> str:
    if isinstance(data, dict):
        for key in ("detail", "error", "message"):
            val = data.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    return f"HTTP {resp.status_code}"


class RemoteRelayBridge:
    """运行在后台 daemon 线程内的 asyncio 远程桥接器。"""

    def __init__(
        self,
        get_state_fn: Callable[[], Dict[str, Any]],
        get_logs_fn: Callable[[], List[str]],
        local_api_base: str = "http://127.0.0.1:8502",
        output_dir: str = "output",
        config_loader: Optional[Callable[[], Dict[str, Any]]] = None,
    ):
        self._get_state_fn = get_state_fn
        self._get_logs_fn = get_logs_fn
        self._local_api_base = local_api_base.rstrip("/")
        self._output_dir = output_dir
        self._config_loader = config_loader or get_remote_relay_config

        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._stop_event: Optional[asyncio.Event] = None
        self._reload_event: Optional[asyncio.Event] = None
        self._running = False

        # 状态指标（脱敏后通过 /api/remote/status 暴露）
        self._connected = False
        self._last_connected_at: Optional[float] = None
        self._last_push_at: Optional[float] = None
        self._last_error = ""
        self._reconnect_count = 0
        self._config_revision = 0

        # 缓存
        self._last_cover_version = ""
        self._last_log_tail: List[str] = []

    def start(self) -> None:
        with self._lock:
            if self._running and self._thread and self._thread.is_alive():
                return
            self._running = True
            self._thread = threading.Thread(target=self._run_thread, daemon=True, name="remote-relay-bridge")
            self._thread.start()

    def stop(self) -> None:
        with self._lock:
            self._running = False
            loop = self._loop
            stop_ev = self._stop_event
        if loop and stop_ev:
            try:
                loop.call_soon_threadsafe(stop_ev.set)
            except Exception:
                pass
        thread = self._thread
        if thread and thread.is_alive():
            thread.join(timeout=3.0)

    def reload_config(self) -> None:
        with self._lock:
            self._config_revision += 1
            loop = self._loop
            reload_ev = self._reload_event
            running = self._running
        if not running:
            self.start()
            return
        if loop and reload_ev:
            try:
                loop.call_soon_threadsafe(reload_ev.set)
            except Exception:
                pass

    def get_status(self) -> Dict[str, Any]:
        cfg = self._config_loader()
        with self._lock:
            return {
                "enabled": bool(cfg.get("enabled")),
                "configured": bool(cfg.get("worker_url") and cfg.get("access_token")),
                "worker_url": cfg.get("worker_url", ""),
                "worker_url_masked": mask_relay_url(cfg.get("worker_url", "")),
                "room_id": cfg.get("room_id", "default"),
                "has_token": bool(cfg.get("access_token")),
                "token_masked": mask_secret(cfg.get("access_token", "")),
                "auto_deep_link_bark": bool(cfg.get("auto_deep_link_bark", True)),
                "connected": self._connected,
                "last_connected_at": self._last_connected_at,
                "last_push_at": self._last_push_at,
                "last_error": self._last_error,
                "reconnect_count": self._reconnect_count,
            }

    def _set_status(
        self,
        *,
        connected: Optional[bool] = None,
        last_error: Optional[str] = None,
        mark_connected: bool = False,
        mark_push: bool = False,
        inc_reconnect: bool = False,
    ) -> None:
        with self._lock:
            if connected is not None:
                self._connected = connected
            if last_error is not None:
                self._last_error = last_error
            if mark_connected:
                self._last_connected_at = time.time()
            if mark_push:
                self._last_push_at = time.time()
            if inc_reconnect:
                self._reconnect_count += 1

    def _run_thread(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self._loop = loop
        self._stop_event = asyncio.Event()
        self._reload_event = asyncio.Event()
        try:
            loop.run_until_complete(self._supervisor())
        finally:
            try:
                pending = asyncio.all_tasks(loop)
                for task in pending:
                    task.cancel()
                if pending:
                    loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            except Exception:
                pass
            loop.close()

    async def _wait_stop_or_reload(self, timeout: float) -> bool:
        assert self._stop_event is not None and self._reload_event is not None
        stop_task = asyncio.create_task(self._stop_event.wait())
        reload_task = asyncio.create_task(self._reload_event.wait())
        try:
            done, pending = await asyncio.wait(
                [stop_task, reload_task],
                timeout=timeout,
                return_when=asyncio.FIRST_COMPLETED,
            )
            for p in pending:
                p.cancel()
            if self._reload_event.is_set():
                self._reload_event.clear()
            return self._stop_event.is_set()
        except Exception:
            return self._stop_event.is_set()

    async def _supervisor(self) -> None:
        assert self._stop_event is not None and self._reload_event is not None
        backoff = 2.0
        while not self._stop_event.is_set():
            cfg = self._config_loader()
            enabled = bool(cfg.get("enabled"))
            worker_url = str(cfg.get("worker_url") or "")
            token = str(cfg.get("access_token") or "")
            room_id = str(cfg.get("room_id") or "default")

            if not enabled:
                self._set_status(connected=False, last_error="")
                backoff = 2.0
                if await self._wait_stop_or_reload(3.0):
                    break
                continue

            if not worker_url or not token:
                self._set_status(connected=False, last_error="请先配置 Worker URL 与 Access Token")
                backoff = 2.0
                if await self._wait_stop_or_reload(5.0):
                    break
                continue

            ws_url = worker_http_to_ws(worker_url, room_id)
            if not ws_url:
                self._set_status(connected=False, last_error="Worker URL 格式无效")
                if await self._wait_stop_or_reload(5.0):
                    break
                continue

            rev_before = self._config_revision
            try:
                await self._connect_and_serve(ws_url, worker_url, token, room_id)
                backoff = 2.0
            except asyncio.CancelledError:
                break
            except Exception as exc:
                self._set_status(connected=False, last_error=f"连接中断：{str(exc)[:180]}", inc_reconnect=True)

            if self._stop_event.is_set():
                break
            if self._config_revision != rev_before:
                backoff = 2.0
                continue
            if await self._wait_stop_or_reload(backoff):
                break
            backoff = min(30.0, backoff * 2.0)

        self._set_status(connected=False)

    async def _connect_and_serve(self, ws_url: str, worker_url: str, token: str, room_id: str) -> None:
        assert self._stop_event is not None and self._reload_event is not None
        headers = {"Authorization": f"Bearer {token}"}

        async with websockets.connect(
            ws_url,
            additional_headers=headers,
            ping_interval=None,
            max_size=4 * 1024 * 1024,
            open_timeout=15,
        ) as ws:
            self._set_status(connected=True, last_error="", mark_connected=True)
            self._last_cover_version = ""
            self._last_log_tail = []

            send_lock = asyncio.Lock()
            push_now_event = asyncio.Event()
            push_now_event.set()
            force_log_sync = False

            async def _send_json(payload: Dict[str, Any]) -> None:
                raw = json.dumps(payload, ensure_ascii=False)
                async with send_lock:
                    await ws.send(raw)
                self._set_status(mark_push=True)

            async with httpx.AsyncClient(trust_env=False, timeout=20.0) as local_http, httpx.AsyncClient(
                timeout=20.0
            ) as relay_http:

                async def _upload_cover_if_needed(snapshot: Dict[str, Any]) -> None:
                    cover_ver = str(snapshot.get("cover_version") or "")
                    cover_url = str((snapshot.get("video") or {}).get("cover_url") or "")
                    if not cover_ver or not cover_url or cover_ver == self._last_cover_version:
                        return
                    cover_path = resolve_safe_output_path(cover_url, output_dir=self._output_dir)
                    if not cover_path:
                        return
                    try:
                        data, content_type = await asyncio.to_thread(prepare_asset_bytes, cover_path)
                        put_url = f"{worker_url}/api/asset?{urllib.parse.urlencode({'room': room_id, 'key': 'cover'})}"
                        resp = await relay_http.put(
                            put_url,
                            content=data,
                            headers={"Authorization": f"Bearer {token}", "Content-Type": content_type},
                        )
                        if 200 <= resp.status_code < 300:
                            self._last_cover_version = cover_ver
                    except Exception:
                        pass

                async def _push_loop() -> None:
                    nonlocal force_log_sync
                    last_snap_hash = ""
                    last_ping_at = time.monotonic()
                    while not self._stop_event.is_set() and not self._reload_event.is_set():
                        try:
                            full_state = await asyncio.to_thread(self._get_state_fn)
                            snapshot = compact_workspace_snapshot(full_state, output_dir=self._output_dir)
                            is_running = bool((snapshot.get("task") or {}).get("running"))

                            # 计算快照哈希（忽略 server_time）
                            hash_basis = dict(snapshot)
                            hash_basis.pop("server_time", None)
                            snap_hash = hashlib.sha1(
                                json.dumps(hash_basis, sort_keys=True, ensure_ascii=False).encode("utf-8")
                            ).hexdigest()

                            if snap_hash != last_snap_hash or push_now_event.is_set():
                                push_now_event.clear()
                                await _send_json({"type": "state_snapshot", "snapshot": snapshot})
                                last_snap_hash = snap_hash
                                if not self._last_log_tail:
                                    snap_logs = snapshot.get("logs")
                                    if isinstance(snap_logs, list) and snap_logs:
                                        self._last_log_tail = list(snap_logs)[-120:]
                                await _upload_cover_if_needed(snapshot)

                            # 推送增量日志
                            current_logs = await asyncio.to_thread(self._get_logs_fn)
                            if force_log_sync:
                                force_log_sync = False
                                if current_logs:
                                    tail_logs = list(current_logs)[-120:]
                                    self._last_log_tail = tail_logs
                                    await _send_json({"type": "log_batch", "lines": tail_logs[-100:]})
                            elif current_logs:
                                delta = self._compute_log_delta(current_logs)
                                if delta:
                                    await _send_json({"type": "log_batch", "lines": delta[-100:]})

                            # 心跳保活
                            if time.monotonic() - last_ping_at >= 25.0:
                                await _send_json({"type": "ping", "ts": int(time.time() * 1000)})
                                last_ping_at = time.monotonic()

                            interval = 1.0 if is_running else 4.0
                        except Exception:
                            interval = 3.0

                        try:
                            await asyncio.wait_for(push_now_event.wait(), timeout=interval)
                        except asyncio.TimeoutError:
                            pass

                async def _recv_loop() -> None:
                    async for raw in ws:
                        if not isinstance(raw, str):
                            continue
                        try:
                            msg = json.loads(raw)
                        except Exception:
                            continue
                        if not isinstance(msg, dict):
                            continue
                        mtype = msg.get("type")
                        if mtype == "ping":
                            await _send_json({"type": "pong", "ts": int(time.time() * 1000)})
                        elif mtype == "request_state":
                            nonlocal force_log_sync
                            force_log_sync = True
                            push_now_event.set()
                        elif mtype == "command":
                            cmd_id = str(msg.get("id") or "")
                            action = str(msg.get("action") or "").strip()
                            payload = msg.get("payload") if isinstance(msg.get("payload"), dict) else {}
                            result = await self.dispatch_command(
                                action=action,
                                payload=payload,
                                local_http=local_http,
                                relay_http=relay_http,
                                worker_url=worker_url,
                                token=token,
                                room_id=room_id,
                            )
                            result["type"] = "command_result"
                            result["id"] = cmd_id
                            result["action"] = action
                            await _send_json(result)
                            push_now_event.set()

                async def _control_wait() -> None:
                    stop_t = asyncio.create_task(self._stop_event.wait())
                    reload_t = asyncio.create_task(self._reload_event.wait())
                    done, pending = await asyncio.wait([stop_t, reload_t], return_when=asyncio.FIRST_COMPLETED)
                    for p in pending:
                        p.cancel()
                    if self._reload_event.is_set():
                        self._reload_event.clear()

                tasks = [
                    asyncio.create_task(_push_loop()),
                    asyncio.create_task(_recv_loop()),
                    asyncio.create_task(_control_wait()),
                ]
                done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for p in pending:
                    p.cancel()
                if pending:
                    await asyncio.gather(*pending, return_exceptions=True)
                # 传播接收循环的异常以触发重连
                for d in done:
                    exc = d.exception()
                    if exc is not None:
                        raise exc

    def _compute_log_delta(self, current_logs: List[str]) -> List[str]:
        tail = list(current_logs)[-120:]
        if not tail:
            return []
        if not self._last_log_tail:
            self._last_log_tail = tail
            return tail
        if tail == self._last_log_tail:
            return []
        prev = self._last_log_tail
        overlap = 0
        max_k = min(len(prev), len(tail))
        for k in range(max_k, 0, -1):
            if prev[-k:] == tail[:k]:
                overlap = k
                break
        delta = tail[overlap:]
        self._last_log_tail = tail
        return delta

    async def dispatch_command(
        self,
        *,
        action: str,
        payload: Dict[str, Any],
        local_http: httpx.AsyncClient,
        relay_http: Optional[httpx.AsyncClient] = None,
        worker_url: str = "",
        token: str = "",
        room_id: str = "default",
    ) -> Dict[str, Any]:
        """白名单指令分发到本机 FastAPI API 或资源上传器。"""
        if action not in ALLOWED_COMMAND_ACTIONS:
            return {"ok": False, "status": 400, "error": f"不支持的指令: {action}"}

        try:
            if action == "refresh_state":
                return {"ok": True, "status": 200, "data": {"refreshed": True}}

            if action == "download_video":
                url = str(payload.get("url") or "").strip()
                if not url:
                    return {"ok": False, "status": 400, "error": "缺少视频链接 url"}
                body = {
                    "url": url,
                    "resolution": str(payload.get("resolution") or "1080"),
                    "subtitle_only": bool(payload.get("subtitle_only", False)),
                }
                resp = await local_http.post(f"{self._local_api_base}/api/video/download", json=body)

            elif action == "delete_video":
                resp = await local_http.delete(f"{self._local_api_base}/api/video")

            elif action == "start_subtitle":
                burn_only = bool(payload.get("burn_only", False))
                resp = await local_http.post(
                    f"{self._local_api_base}/api/pipeline/subtitle/start",
                    params={"burn_only": "true" if burn_only else "false"},
                )

            elif action == "reapply_terms":
                resp = await local_http.post(f"{self._local_api_base}/api/pipeline/subtitle/reapply-terms")

            elif action == "reset_subtitles":
                resp = await local_http.post(f"{self._local_api_base}/api/pipeline/subtitle/reset")

            elif action == "archive_history":
                resp = await local_http.post(f"{self._local_api_base}/api/pipeline/archive")

            elif action == "start_dubbing":
                force_continue = bool(payload.get("force_continue", False))
                resp = await local_http.post(
                    f"{self._local_api_base}/api/pipeline/dubbing/start",
                    params={"force_continue": "true" if force_continue else "false"},
                )

            elif action == "save_speakers":
                body = {
                    "speakers": payload.get("speakers") if isinstance(payload.get("speakers"), list) else [],
                    "lines": payload.get("lines") if isinstance(payload.get("lines"), list) else [],
                    "incremental_rebuild": bool(payload.get("incremental_rebuild", False)),
                    "force_sync_numbers": (
                        payload.get("force_sync_numbers") if isinstance(payload.get("force_sync_numbers"), list) else []
                    ),
                }
                resp = await local_http.post(f"{self._local_api_base}/api/speakers/save", json=body)
                data = _safe_json_preview(resp)
                if not (200 <= resp.status_code < 300):
                    return {"ok": False, "status": resp.status_code, "error": _extract_error_message(resp, data), "data": data}
                if bool(payload.get("and_continue", False)):
                    cont_resp = await local_http.post(
                        f"{self._local_api_base}/api/pipeline/dubbing/start",
                        params={"force_continue": "true"},
                    )
                    cont_data = _safe_json_preview(cont_resp)
                    if not (200 <= cont_resp.status_code < 300):
                        return {
                            "ok": False,
                            "status": cont_resp.status_code,
                            "error": _extract_error_message(cont_resp, cont_data),
                            "data": {"save": data, "continue": cont_data},
                        }
                    return {"ok": True, "status": 200, "data": {"save": data, "continue": cont_data}}
                return {"ok": True, "status": resp.status_code, "data": data}

            elif action == "delete_dubbing":
                resp = await local_http.delete(f"{self._local_api_base}/api/pipeline/dubbing")

            elif action == "start_one_shot":
                body = {
                    "url": payload.get("url"),
                    "mode": str(payload.get("mode") or "dub_video"),
                    "resolution": str(payload.get("resolution") or "1080"),
                    "prefer_official_sub": bool(payload.get("prefer_official_sub", True)),
                    "pause_before_dub": bool(payload.get("pause_before_dub", True)),
                }
                for opt in ("source_lang", "target_lang", "tts_method", "male_voice", "female_voice"):
                    if payload.get(opt):
                        body[opt] = payload[opt]
                resp = await local_http.post(f"{self._local_api_base}/api/pipeline/one-shot", json=body)

            elif action == "stop_task":
                resp = await local_http.post(f"{self._local_api_base}/api/task/stop")

            elif action == "clear_error":
                resp = await local_http.post(f"{self._local_api_base}/api/task/clear-error")

            elif action == "fetch_asset":
                return await self._handle_fetch_asset(
                    payload=payload,
                    relay_http=relay_http,
                    worker_url=worker_url,
                    token=token,
                    room_id=room_id,
                )
            else:
                return {"ok": False, "status": 400, "error": f"不支持的指令: {action}"}

            data = _safe_json_preview(resp)
            if 200 <= resp.status_code < 300:
                return {"ok": True, "status": resp.status_code, "data": data}
            return {"ok": False, "status": resp.status_code, "error": _extract_error_message(resp, data), "data": data}
        except Exception as exc:
            return {"ok": False, "status": 500, "error": str(exc)[:300]}

    async def _handle_fetch_asset(
        self,
        *,
        payload: Dict[str, Any],
        relay_http: Optional[httpx.AsyncClient],
        worker_url: str,
        token: str,
        room_id: str,
    ) -> Dict[str, Any]:
        if not relay_http or not worker_url or not token:
            return {"ok": False, "status": 503, "error": "中继上传通道未就绪"}

        kind = str(payload.get("kind") or "").strip()
        state = await asyncio.to_thread(self._get_state_fn)

        if kind == "cover":
            cover_url = str((state.get("video") or {}).get("cover_url") or "")
            asset_key = "cover"
            target_path = resolve_safe_output_path(cover_url, output_dir=self._output_dir)
        elif kind == "speaker_clip":
            speaker_id = str(payload.get("speaker_id") or "").strip()
            if not SAFE_SPEAKER_ID_RE.match(speaker_id):
                return {"ok": False, "status": 400, "error": "无效的 speaker_id"}
            speakers = ((state.get("stage_c") or {}).get("speaker_review") or {}).get("speakers") or []
            clip_url = ""
            for spk in speakers:
                if isinstance(spk, dict) and str(spk.get("speaker_id") or "") == speaker_id:
                    clip_url = str(spk.get("clip_url") or "")
                    break
            asset_key = f"clip_{speaker_id}"
            target_path = resolve_safe_output_path(clip_url, output_dir=self._output_dir)
        else:
            return {"ok": False, "status": 400, "error": f"不支持的资源类型: {kind}"}

        if not target_path:
            return {"ok": False, "status": 404, "error": "本地资源文件不存在"}

        data, content_type = await asyncio.to_thread(prepare_asset_bytes, target_path)
        put_url = f"{worker_url}/api/asset?{urllib.parse.urlencode({'room': room_id, 'key': asset_key})}"
        resp = await relay_http.put(
            put_url,
            content=data,
            headers={"Authorization": f"Bearer {token}", "Content-Type": content_type},
        )
        if 200 <= resp.status_code < 300:
            return {"ok": True, "status": 200, "data": {"key": asset_key, "content_type": content_type, "size": len(data)}}
        return {"ok": False, "status": resp.status_code, "error": f"资源上传失败: HTTP {resp.status_code}"}
