"""
Bark iPhone push notification helper for VideoLingo Q.

Reference: https://bark.day.app/#/params
"""

import os
import threading
from typing import Any, Dict, Optional
from urllib.parse import urlparse, urlunparse

import requests

from core.utils.config_utils import load_key

BARK_LEVEL_CHOICES = ("active", "timeSensitive", "passive", "critical")
BARK_SOUND_CHOICES = (
    "",
    "minuet",
    "anticipate",
    "alarm",
    "bell",
    "birdsong",
    "calypso",
    "chime",
    "electronic",
    "glass",
    "gotosleep",
    "healthnotification",
    "horn",
    "ladder",
    "mailsent",
    "multiwayinvitation",
    "newmail",
    "newsflash",
    "noir",
    "paymentsuccess",
    "shake",
    "sherwoodforest",
    "silence",
    "spell",
    "suspense",
    "telegraph",
    "tiptoes",
    "typewriters",
    "update",
)

DEFAULT_BARK_CONFIG: Dict[str, Any] = {
    "enabled": False,
    "server_url": "",
    "device_key": "",
    "notify_on_complete": True,
    "notify_on_error": True,
    "notify_on_waiting_confirm": True,
    "group": "VideoLingo",
    "is_archive": True,
    "icon": "",
    "url": "",
    "complete_level": "active",
    "complete_sound": "minuet",
    "waiting_level": "timeSensitive",
    "waiting_sound": "anticipate",
    "error_level": "timeSensitive",
    "error_sound": "alarm",
}


def mask_bark_url(url: str) -> str:
    """Mask sensitive path segments (proxy prefix and/or device key) in a Bark URL."""
    raw = str(url or "").strip()
    if not raw:
        return ""
    reserved = {"push", "ping", "healthz", "info"}
    try:
        parsed = urlparse(raw)
        segments = [seg for seg in parsed.path.split("/") if seg]
        if not segments:
            return raw
        masked_segments = []
        for idx, seg in enumerate(segments):
            is_last = idx == len(segments) - 1
            if seg.lower() in reserved:
                masked_segments.append(seg)
            elif len(seg) >= 8:
                masked_segments.append(f"{seg[:4]}***{seg[-4:]}")
            elif is_last and len(seg) >= 3:
                masked_segments.append(f"{seg[:1]}***{seg[-1:]}")
            elif is_last:
                masked_segments.append("***")
            else:
                masked_segments.append(seg)
        new_path = "/" + "/".join(masked_segments)
        return urlunparse((parsed.scheme, parsed.netloc, new_path, "", "", ""))
    except Exception:
        return "***REDACTED***"


def format_duration(seconds: Optional[float]) -> str:
    """Format elapsed seconds into concise Chinese text."""
    if seconds is None:
        return ""
    try:
        total = max(0, int(round(float(seconds))))
    except Exception:
        return ""
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}小时{minutes:02d}分"
    if minutes > 0:
        return f"{minutes}分{secs:02d}秒"
    return f"{secs}秒"


def _to_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().lower()
    if text in ("1", "true", "yes", "on"):
        return True
    if text in ("0", "false", "no", "off"):
        return False
    return default


def _truncate(text: Any, limit: int) -> str:
    s = str(text or "").strip()
    if len(s) <= limit:
        return s
    return s[: max(0, limit - 1)].rstrip() + "…"


def get_bark_config(override: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Read Bark notification settings merged with defaults and optional overrides."""
    merged = dict(DEFAULT_BARK_CONFIG)
    try:
        stored = load_key("notifications.bark", ignore_overrides=True)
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
    merged["notify_on_complete"] = _to_bool(merged.get("notify_on_complete"), True)
    merged["notify_on_error"] = _to_bool(merged.get("notify_on_error"), True)
    merged["notify_on_waiting_confirm"] = _to_bool(merged.get("notify_on_waiting_confirm"), True)
    merged["is_archive"] = _to_bool(merged.get("is_archive"), True)
    merged["server_url"] = str(merged.get("server_url") or "").strip()
    merged["device_key"] = str(merged.get("device_key") or "").strip()
    merged["group"] = str(merged.get("group") or "").strip()
    merged["icon"] = str(merged.get("icon") or "").strip()
    merged["url"] = str(merged.get("url") or "").strip()
    for lk in ("complete_level", "waiting_level", "error_level"):
        lv = str(merged.get(lk) or "active").strip()
        merged[lk] = lv if lv in BARK_LEVEL_CHOICES else "active"
    for sk in ("complete_sound", "waiting_sound", "error_sound"):
        merged[sk] = str(merged.get(sk) or "").strip()
    return merged


def build_bark_payload(
    title: str,
    body: str,
    subtitle: str = "",
    *,
    group: str = "",
    level: str = "active",
    sound: str = "",
    is_archive: bool = True,
    icon: str = "",
    url: str = "",
    copy_text: str = "",
) -> Dict[str, Any]:
    """Build a Bark POST JSON payload according to https://bark.day.app/#/params."""
    clean_level = str(level or "active").strip()
    if clean_level not in BARK_LEVEL_CHOICES:
        clean_level = "active"

    payload: Dict[str, Any] = {
        "title": _truncate(title or "VideoLingo Q", 120),
        "body": _truncate(body or "任务状态已更新", 1000),
        "level": clean_level,
        "isArchive": "1" if _to_bool(is_archive, True) else "0",
    }
    clean_subtitle = _truncate(subtitle, 120)
    if clean_subtitle:
        payload["subtitle"] = clean_subtitle
    clean_group = str(group or "").strip()
    if clean_group:
        payload["group"] = clean_group
    clean_sound = str(sound or "").strip()
    if clean_sound:
        payload["sound"] = clean_sound
    clean_icon = str(icon or "").strip()
    if clean_icon:
        payload["icon"] = clean_icon
    clean_url = str(url or "").strip()
    if clean_url:
        payload["url"] = clean_url
    clean_copy = _truncate(copy_text, 1000)
    if clean_copy:
        payload["copy"] = clean_copy
    if clean_level == "critical":
        payload["volume"] = 5
    return payload


def _resolve_proxy_url() -> str:
    try:
        cfg_proxy = str(load_key("proxy", ignore_overrides=True) or "").strip()
        if cfg_proxy:
            return cfg_proxy
    except Exception:
        pass
    for env_name in ("https_proxy", "http_proxy", "HTTPS_PROXY", "HTTP_PROXY"):
        val = str(os.environ.get(env_name) or "").strip()
        if val:
            return val
    return ""


def _parse_bark_response(resp: requests.Response) -> tuple:
    ok_http = 200 <= resp.status_code < 300
    msg = f"HTTP {resp.status_code}"
    try:
        data = resp.json()
        if isinstance(data, dict):
            code = data.get("code")
            api_msg = str(data.get("message") or "").strip()
            if code is not None and code != 200:
                return False, api_msg or f"Bark 返回错误 code={code}"
            if api_msg:
                msg = api_msg
            elif ok_http:
                msg = "success"
    except ValueError:
        if ok_http:
            msg = "success"
        else:
            snippet = _truncate(resp.text, 160)
            if snippet:
                msg = f"HTTP {resp.status_code}: {snippet}"
    return ok_http, msg


def send_bark_notification(
    title: str,
    body: str,
    subtitle: str = "",
    *,
    level: Optional[str] = None,
    sound: Optional[str] = None,
    url: Optional[str] = None,
    copy_text: str = "",
    config_override: Optional[Dict[str, Any]] = None,
    timeout: float = 10.0,
) -> Dict[str, Any]:
    """Send a Bark push notification via POST JSON, preferring proxy with automatic direct fallback."""
    cfg = get_bark_config(config_override)
    base_url = cfg["server_url"].rstrip("/")
    device_key = cfg.get("device_key", "")
    endpoint = base_url
    if device_key and base_url and not base_url.lower().endswith("/push"):
        endpoint = f"{base_url}/push"
    masked = mask_bark_url(endpoint)

    if not base_url:
        return {
            "ok": False,
            "status_code": 0,
            "message": "未配置 Bark 服务器地址 (notifications.bark.server_url)",
            "via": "",
            "endpoint_masked": "",
        }
    if not (endpoint.startswith("http://") or endpoint.startswith("https://")):
        return {
            "ok": False,
            "status_code": 0,
            "message": "Bark 服务器地址必须以 http:// 或 https:// 开头",
            "via": "",
            "endpoint_masked": masked,
        }

    eff_level = level if level is not None else cfg.get("complete_level", "active")
    eff_sound = sound if sound is not None else cfg.get("complete_sound", "")
    eff_url = url if url is not None else cfg.get("url", "")
    payload = build_bark_payload(
        title=title,
        body=body,
        subtitle=subtitle,
        group=cfg.get("group", "VideoLingo"),
        level=eff_level,
        sound=eff_sound,
        is_archive=cfg.get("is_archive", True),
        icon=cfg.get("icon", ""),
        url=eff_url,
        copy_text=copy_text,
    )
    if device_key:
        payload["device_key"] = device_key
    headers = {"Content-Type": "application/json; charset=utf-8"}

    proxy = _resolve_proxy_url()
    last_error = ""
    last_status = 0

    if proxy:
        try:
            resp = requests.post(
                endpoint,
                json=payload,
                headers=headers,
                proxies={"http": proxy, "https": proxy},
                timeout=timeout,
            )
            last_status = resp.status_code
            ok, msg = _parse_bark_response(resp)
            if ok:
                return {
                    "ok": True,
                    "status_code": resp.status_code,
                    "message": msg,
                    "via": "proxy",
                    "endpoint_masked": masked,
                }
            last_error = msg
            print(f"[Bark] 代理推送返回异常 ({masked}: {msg})，正在自动回退直连重试...")
        except requests.RequestException as e:
            last_error = str(e)
            print(f"[Bark] 代理推送失败 ({masked}: {e.__class__.__name__})，正在自动回退直连重试...")

    try:
        resp = requests.post(
            endpoint,
            json=payload,
            headers=headers,
            proxies={"http": None, "https": None},
            timeout=timeout,
        )
        last_status = resp.status_code
        ok, msg = _parse_bark_response(resp)
        return {
            "ok": ok,
            "status_code": resp.status_code,
            "message": msg,
            "via": "direct",
            "endpoint_masked": masked,
        }
    except requests.RequestException as e:
        err_msg = str(e) if not last_error else f"代理失败（{last_error}）；直连也失败（{e}）"
        return {
            "ok": False,
            "status_code": last_status,
            "message": err_msg,
            "via": "direct",
            "endpoint_masked": masked,
        }


def notify_task_event(
    event: str,
    stage_label: str,
    title_text: str = "",
    detail: str = "",
    elapsed_sec: Optional[float] = None,
    async_send: bool = True,
    metadata: Optional[Dict[str, Any]] = None,
    error_detail: str = "",
) -> Optional[Dict[str, Any]]:
    """
    Dispatch a Bark notification for a pipeline lifecycle event.

    Supported events: "complete", "error", "waiting_confirm".
    """
    event_map = {
        "complete": ("notify_on_complete", "✅", "完成", "complete_level", "complete_sound"),
        "waiting_confirm": ("notify_on_waiting_confirm", "⏸️", "待确认", "waiting_level", "waiting_sound"),
        "error": ("notify_on_error", "❌", "异常", "error_level", "error_sound"),
    }
    spec = event_map.get(event)
    if not spec:
        return None

    cfg = get_bark_config()
    if not cfg["enabled"] or not cfg["server_url"]:
        return None

    toggle_key, icon_emoji, suffix, level_key, sound_key = spec
    if not cfg.get(toggle_key, True):
        return None

    meta = metadata if isinstance(metadata, dict) else {}
    clean_stage = str(stage_label or "任务").strip()
    notif_title = f"{icon_emoji} {clean_stage}{suffix}"
    video_title = str(meta.get("title") or title_text or "").strip()
    notif_subtitle = _truncate(video_title, 120)

    body_lines = []
    if video_title:
        body_lines.append(f"🎬 视频：{_truncate(video_title, 140)}")

    failed_step = str(meta.get("failed_step") or "").strip()
    error_type = str(meta.get("error_type") or "").strip()
    clean_error = ""
    if event == "error":
        if failed_step:
            body_lines.append(f"📍 失败步骤：{_truncate(failed_step, 140)}")
        raw_err = str(error_detail or detail or "").strip()
        if not raw_err:
            raw_err = "任务执行异常（未捕获到具体错误文本，请查看后台控制台日志）"
        if error_type and not raw_err.lower().startswith(error_type.lower()):
            clean_error = f"{error_type}: {raw_err}"
        else:
            clean_error = raw_err
        body_lines.append(f"⚠️ 错误详情：{_truncate(clean_error, 450)}")

    specs = [
        str(meta.get(k) or "").strip()
        for k in ("uploader", "duration", "resolution", "size")
        if str(meta.get(k) or "").strip()
    ]
    if specs:
        body_lines.append(f"📺 规格：{' · '.join(specs)}")

    configs = [
        str(meta.get(k) or "").strip()
        for k in ("mode", "lang", "tts")
        if str(meta.get(k) or "").strip()
    ]
    if configs:
        body_lines.append(f"⚙️ 配置：{' · '.join(configs)}")

    source = str(meta.get("source") or "").strip()
    if source:
        body_lines.append(f"🔗 来源：{_truncate(source, 160)}")

    outputs = meta.get("outputs")
    if isinstance(outputs, (list, tuple)):
        out_items = [str(x).strip() for x in outputs if str(x).strip()]
        if out_items:
            body_lines.append(f"📦 产物：{' / '.join(out_items)}")
    elif isinstance(outputs, str) and outputs.strip():
        body_lines.append(f"📦 产物：{outputs.strip()}")

    if event != "error":
        clean_detail = _truncate(detail, 300)
        if clean_detail:
            body_lines.append(f"📝 状态：{clean_detail}")

    dur_text = format_duration(elapsed_sec)
    if dur_text:
        body_lines.append(f"⏱️ 耗时：{dur_text}")

    notif_body = "\n".join(body_lines) if body_lines else f"{clean_stage}{suffix}"

    copy_text = ""
    if event == "error":
        copy_lines = [notif_title]
        if video_title:
            copy_lines.append(f"视频：{video_title}")
        if failed_step:
            copy_lines.append(f"失败步骤：{failed_step}")
        if clean_error:
            copy_lines.append(f"错误详情：{clean_error}")
        if source:
            copy_lines.append(f"来源：{source}")
        copy_text = "\n".join(copy_lines)

    level = cfg.get(level_key, "active")
    sound = cfg.get(sound_key, "")

    auto_url: Optional[str] = None
    if not str(cfg.get("url") or "").strip():
        try:
            relay_cfg = load_key("remote_relay", ignore_overrides=True)
            if isinstance(relay_cfg, dict):
                relay_enabled = _to_bool(relay_cfg.get("enabled"), False)
                auto_deep_link = _to_bool(relay_cfg.get("auto_deep_link_bark"), True)
                if relay_enabled and auto_deep_link:
                    if event == "waiting_confirm":
                        auto_url = "videolingoremote://open?stage=dubbing"
                    elif event == "error":
                        auto_url = "videolingoremote://open?tab=logs"
                    else:
                        auto_url = "videolingoremote://open"
        except Exception:
            auto_url = None

    def _run():
        try:
            res = send_bark_notification(
                title=notif_title,
                body=notif_body,
                subtitle=notif_subtitle,
                level=level,
                sound=sound,
                url=auto_url,
                copy_text=copy_text,
                config_override=cfg,
            )
            if not res.get("ok"):
                print(f"[Bark] 推送未成功 ({res.get('endpoint_masked')}): {res.get('message')}")
            return res
        except Exception as exc:
            print(f"[Bark] 后台推送异常 ({mask_bark_url(cfg['server_url'])}): {exc}")
            return {"ok": False, "status_code": 0, "message": str(exc), "via": "", "endpoint_masked": mask_bark_url(cfg["server_url"])}

    if async_send:
        threading.Thread(target=_run, daemon=True, name=f"bark-notify-{event}").start()
        return None
    return _run()
