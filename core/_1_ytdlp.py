import os,sys
import glob
import json
import re
import shutil
import subprocess
import tempfile
from core.utils import *
from core.utils.cancel_utils import check_task_cancelled, register_cancellable_process
from contextlib import contextmanager
from urllib.parse import urlparse
import base64
import hashlib
import time

try:
    from Crypto.Cipher import AES
    from Crypto.Util.Padding import pad
except ImportError:
    try:
        from Cryptodome.Cipher import AES
        from Cryptodome.Util.Padding import pad
    except ImportError:
        AES = None
        pad = None

def srt_time_to_sec(ts: str) -> float:
    ts = ts.strip().replace(',', '.')
    parts = ts.split(':')
    return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])

def sec_to_srt_time(sec: float) -> str:
    hours = int(sec // 3600)
    minutes = int((sec % 3600) // 60)
    seconds = int(sec % 60)
    milliseconds = int(round((sec - int(sec)) * 1000))
    if milliseconds == 1000:
        seconds += 1
        milliseconds = 0
        if seconds == 60:
            minutes += 1
            seconds = 0
            if minutes == 60:
                hours += 1
                minutes = 0
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{milliseconds:03d}"

def resolve_srt_overlaps_file(target_path):
    if not os.path.exists(target_path):
        return
    try:
        rprint("[cyan]Applying timeline de-overlapping to SRT subtitle...[/cyan]")
        with open(target_path, 'r', encoding='utf-8') as sf:
            srt_content = sf.read()
        
        # Split by double newline to get individual blocks
        blocks = re.split(r'\n\s*\n', srt_content.strip())
        items = []
        
        for block in blocks:
            lines = [l.strip() for l in block.strip().splitlines() if l.strip()]
            if not lines:
                continue
            ts_match = ts_idx = None
            for idx, line in enumerate(lines):
                m = re.match(r'([\d:,.]+)\s+-->\s+([\d:,.]+)', line)
                if m:
                    ts_match, ts_idx = m, idx
                    break
            if not ts_match:
                continue
                
            start_sec = srt_time_to_sec(ts_match.group(1))
            end_sec = srt_time_to_sec(ts_match.group(2))
            text = "\n".join(lines[ts_idx + 1:])
            
            items.append({
                'start': start_sec,
                'end': end_sec,
                'text': text
            })
            
        if not items:
            return
            
        # Resolve overlaps and inverted start times
        for i in range(len(items) - 1):
            curr = items[i]
            nxt = items[i+1]
            if nxt['start'] < curr['start']:
                nxt['start'] = curr['start']
                if nxt['end'] < nxt['start']:
                    nxt['end'] = nxt['start']
            if curr['end'] > nxt['start']:
                curr['end'] = nxt['start']
                
        # Format back to SRT string
        new_blocks = []
        for idx, item in enumerate(items):
            start_str = sec_to_srt_time(item['start'])
            end_str = sec_to_srt_time(item['end'])
            block_str = f"{idx + 1}\n{start_str} --> {end_str}\n{item['text']}"
            new_blocks.append(block_str)
            
        clean_srt = "\n\n".join(new_blocks) + "\n"
        with open(target_path, 'w', encoding='utf-8') as sf:
            sf.write(clean_srt)
        rprint("[green]Timeline de-overlapping applied successfully.[/green]")
    except Exception as e:
        rprint(f"[yellow]Warning: Failed to apply timeline de-overlapping: {e}[/yellow]")

def get_youtube_video_id(url):
    pattern = r'(?:https?://)?(?:www\.)?(?:youtube\.com/(?:watch\?v=|embed/)|youtu\.be/)([a-zA-Z0-9_-]{11})'
    match = re.search(pattern, url)
    if match:
        return match.group(1)
    return None

def download_subtitle_from_thirdparty(url, save_path='output'):
    import urllib.parse
    if AES is None or pad is None:
        rprint("[yellow]Crypto libraries are not installed. Skipping third-party download.[/yellow]")
        return None
        
    video_id = get_youtube_video_id(url)
    if not video_id:
        rprint("[yellow]Invalid YouTube URL for third-party downloader.[/yellow]")
        return None
    
    session = requests = None
    import requests # local import to ensure availability
    
    session = requests.Session()
    headers = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
    }
    session.headers.update(headers)
    
    # 1. Fetch main page
    page_url = f"https://www.downloadyoutubesubtitles.com/zh/?u=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3D{video_id}"
    
    try:
        r = session.get(page_url, timeout=10)
        if r.status_code != 200:
            rprint(f"[yellow]Failed to fetch third-party page: {r.status_code}[/yellow]")
            return None
        html = r.text
    except Exception as e:
        rprint(f"[yellow]Network error when fetching third-party page: {e}[/yellow]")
        return None
        
    # 2. Parse variables
    sid_match = re.search(r"var sid='([^']+)';", html)
    hash_match = re.search(r"var hash='([^']+)';", html)
    hl_match = re.search(r"var hl='([^']+)';", html)
    htoken_match = re.search(r"var htoken='([^']+)';", html)
    
    sid = sid_match.group(1) if sid_match else None
    hash_val = hash_match.group(1) if hash_match else None
    hl = hl_match.group(1) if hl_match else None
    htoken = htoken_match.group(1) if htoken_match else None
    tutoken = "" # Turnstile dynamic parameter, default to empty
    
    if not all([sid, hash_val, hl, htoken]):
        rprint("[yellow]Could not find essential parameters (sid/hash/hl/htoken) in third-party page HTML.[/yellow]")
        return None
        
    # Extract pwx from _$_9361 array
    array_match = re.search(r"var _\$_9361\s*=\s*(\[[^\]]+\]);", html)
    if not array_match:
        rprint("[yellow]Could not find obfuscated array in third-party page HTML.[/yellow]")
        return None
        
    try:
        arr = eval(array_match.group(1))
        pwx = urllib.parse.unquote(arr[11])
    except Exception as e:
        rprint(f"[yellow]Failed to parse pwx array: {e}[/yellow]")
        return None
        
    # 3. Encrypt token
    def encrypt_token(mss, password):
        salt = os.urandom(32)
        key = hashlib.pbkdf2_hmac('sha1', password.encode('utf-8'), salt, 100, dklen=32)
        iv = os.urandom(16)
        cipher = AES.new(key, AES.MODE_CBC, iv)
        ciphertext = cipher.encrypt(pad(mss.encode('utf-8'), AES.block_size))
        combined_hex = salt.hex() + iv.hex() + ciphertext.hex()
        return base64.b64encode(bytes.fromhex(combined_hex)).decode('utf-8')
        
    chrono = int(time.time() * 1000)
    mss = f"https://www.youtube.com/watch?v={video_id};;{chrono}"
    token = encrypt_token(mss, pwx)
    
    # 4. Post to api.php
    api_headers = {
        'Referer': page_url,
        'Origin': 'https://www.downloadyoutubesubtitles.com',
        'X-Requested-With': 'XMLHttpRequest'
    }
    
    api_data = {
        'token': token,
        'sid': sid,
        'hash': hash_val,
        'hl': hl,
        'tutoken': tutoken,
        'htoken': htoken
    }
    
    try:
        api_resp = session.post("https://www.downloadyoutubesubtitles.com/api.php", data=api_data, headers=api_headers, timeout=10)
        if api_resp.status_code != 200:
            rprint(f"[yellow]Third-party API post failed: {api_resp.status_code}[/yellow]")
            return None
        api_html = api_resp.text
    except Exception as e:
        rprint(f"[yellow]Network error when calling third-party API: {e}[/yellow]")
        return None
        
    # 5. Extract SRT link
    srt_links = re.findall(r"data-href='(/get2\.php\?[^']+format=srt[^']*)'", api_html)
    if not srt_links:
        srt_links = re.findall(r'data-href="(/get2\.php\?[^"]+format=srt[^"]*)"', api_html)
        
    if not srt_links:
        rprint("[yellow]No SRT links found in third-party API response.[/yellow]")
        return None
        
    best_link = None
    for link in srt_links:
        if "hl=a.en" in link or "hl=en" in link:
            best_link = link
            break
            
    if not best_link:
        best_link = srt_links[0]
        
    download_url = f"https://www.downloadyoutubesubtitles.com{best_link}"
    rprint(f"[green]Downloading clean SRT from third-party: {download_url}[/green]")
    
    # 6. Download the SRT file
    session.cookies.set('downloadToken', 'butaen', domain='downloadyoutubesubtitles.com', path='/')
    download_headers = {
        'Referer': page_url,
    }
    
    try:
        sub_resp = session.get(download_url, headers=download_headers, timeout=10)
        if sub_resp.status_code != 200:
            rprint(f"[yellow]Failed to download third-party subtitle content: {sub_resp.status_code}[/yellow]")
            return None
        
        os.makedirs(save_path, exist_ok=True)
        target_path = os.path.join(save_path, "youtube_subtitle.srt")
        with open(target_path, "w", encoding="utf-8") as sf:
            sf.write(sub_resp.text)
        rprint(f"[green]Successfully saved third-party subtitle to: {target_path}[/green]")
        return target_path
    except Exception as e:
        rprint(f"[yellow]Error downloading third-party SRT content: {e}[/yellow]")
        return None


def sanitize_filename(filename):
    # Remove or replace illegal characters
    filename = re.sub(r'[<>:"/\\|?*]', '', filename)
    # Ensure filename doesn't start or end with a dot or space
    filename = filename.strip('. ')
    # Use default name if filename is empty
    return filename if filename else 'video'

_APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_YOUTUBE_AUTH_SAPISID_NAMES = {"SAPISID", "__Secure-1PAPISID", "__Secure-3PAPISID"}


def _is_youtube_url(url):
    if not url:
        return True
    raw = str(url).strip()
    if not raw:
        return True
    try:
        parsed = urlparse(raw if "://" in raw else f"https://{raw}")
        host = (parsed.hostname or "").lower().lstrip(".")
    except Exception:
        host = ""
    if host:
        return (
            host == "youtu.be"
            or host == "youtube.com"
            or host.endswith(".youtube.com")
            or host == "youtube-nocookie.com"
            or host.endswith(".youtube-nocookie.com")
        )
    low = raw.lower()
    return "youtube.com" in low or "youtu.be" in low or "youtube-nocookie.com" in low


def _is_youtube_auth_error(err_text):
    if not err_text:
        return False
    norm = str(err_text).replace("\u2019", "'").replace("\u2018", "'").lower()
    if any(
        phrase in norm
        for phrase in (
            "confirm you're not a bot",
            "sign in to confirm",
            "login_required",
            "cookies are no longer valid",
            "use --cookies-from-browser or --cookies",
        )
    ):
        return True
    if "sign in" in norm and any(k in norm for k in ("youtube", "bot", "cookies")):
        return True
    return False


def _resolve_cookiefile_path(cookies_path):
    raw = str(cookies_path or "").strip()
    if not raw:
        return ""
    if os.path.exists(raw):
        return raw
    if not os.path.isabs(raw):
        alt = os.path.join(_APP_ROOT, raw)
        if os.path.exists(alt):
            return alt
    return raw


def inspect_youtube_cookiefile(cookies_path, now=None):
    now_ts = time.time() if now is None else float(now)
    target_path = _resolve_cookiefile_path(cookies_path)
    file_exists = bool(target_path and os.path.isfile(target_path) and os.path.getsize(target_path) > 0)

    size_bytes = 0
    updated_at = ""
    cookie_count = 0
    yt_cookie_count = 0
    has_login_info = False
    has_sapisid = False
    auth_issue = ""

    if file_exists:
        try:
            st = os.stat(target_path)
            size_bytes = st.st_size
            updated_at = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st.st_mtime))
            with open(target_path, "r", encoding="utf-8", errors="ignore") as f:
                for ln in f:
                    s = ln.strip()
                    if not s or (s.startswith("#") and not s.startswith("#HttpOnly_")):
                        continue
                    if s.startswith("#HttpOnly_"):
                        s = s[len("#HttpOnly_"):]
                    parts = s.split("\t")
                    if len(parts) < 7:
                        continue
                    domain = parts[0].strip()
                    dom_low = domain.lower()
                    exp_raw = parts[4].strip()
                    cname = parts[5].strip()
                    value = "\t".join(parts[6:]).strip()
                    cookie_count += 1
                    if "youtube.com" in dom_low or "google.com" in dom_low or "googlevideo.com" in dom_low:
                        yt_cookie_count += 1
                    if not cname or not value:
                        continue
                    expired = False
                    if exp_raw:
                        try:
                            exp_val = int(float(exp_raw))
                            if exp_val > 0 and exp_val <= now_ts:
                                expired = True
                        except Exception:
                            expired = False
                    if expired:
                        continue
                    if dom_low.lstrip(".") in ("youtube.com", "www.youtube.com"):
                        if cname == "LOGIN_INFO":
                            has_login_info = True
                        elif cname in _YOUTUBE_AUTH_SAPISID_NAMES:
                            has_sapisid = True
        except Exception as e:
            auth_issue = f"读取 Cookie 文件失败: {e}"

        if not auth_issue:
            if cookie_count == 0:
                auth_issue = "Cookie 文件中未解析到有效 Netscape Cookie 条目"
            elif not has_login_info:
                auth_issue = "Cookie 文件缺少有效的 LOGIN_INFO（可能已被 YouTube 轮换失效或导出不完整）"
            elif not has_sapisid:
                auth_issue = "Cookie 文件缺少有效的 SAPISID / __Secure-3PAPISID 登录凭证"

    has_auth_cookie = bool(has_login_info and has_sapisid)
    return {
        "file_exists": file_exists,
        "file_path": target_path,
        "size_bytes": size_bytes,
        "updated_at": updated_at,
        "cookie_count": cookie_count,
        "yt_cookie_count": yt_cookie_count,
        "has_login_info": has_login_info,
        "has_sapisid": has_sapisid,
        "has_auth_cookie": has_auth_cookie,
        "auth_issue": auth_issue,
    }


def _add_cookies_options(ydl_opts, url=None, prefer_browser=False):
    try:
        cookies_path = str(load_key("youtube.cookies_path") or "").strip()
    except Exception:
        cookies_path = ""
    try:
        cookies_from_browser = str(load_key("youtube.cookies_from_browser") or "").strip()
    except Exception:
        cookies_from_browser = ""

    if prefer_browser and cookies_from_browser:
        ydl_opts.pop("cookiefile", None)
        ydl_opts["cookiesfrombrowser"] = (cookies_from_browser,)
    elif cookies_path:
        resolved_path = _resolve_cookiefile_path(cookies_path)
        if os.path.exists(resolved_path) and os.path.getsize(resolved_path) > 0:
            if url is None or _is_youtube_url(url):
                info = inspect_youtube_cookiefile(resolved_path)
                if info["has_auth_cookie"]:
                    ydl_opts["cookiefile"] = info["file_path"]
                elif cookies_from_browser:
                    rprint(
                        f"[yellow]⚠️ {info['auth_issue']}（{cookies_path}），"
                        f"已自动回退到浏览器 Cookie ({cookies_from_browser})。[/yellow]"
                    )
                    ydl_opts.pop("cookiefile", None)
                    ydl_opts["cookiesfrombrowser"] = (cookies_from_browser,)
                else:
                    rprint(f"[yellow]⚠️ {info['auth_issue']}（{cookies_path}），继续尝试使用该文件。[/yellow]")
                    ydl_opts["cookiefile"] = info["file_path"]
            else:
                ydl_opts["cookiefile"] = resolved_path
        elif cookies_from_browser:
            ydl_opts["cookiesfrombrowser"] = (cookies_from_browser,)
    elif cookies_from_browser:
        ydl_opts["cookiesfrombrowser"] = (cookies_from_browser,)

    if "proxy" not in ydl_opts:
        try:
            proxy = str(load_key("proxy") or "").strip()
            if proxy:
                ydl_opts["proxy"] = proxy
        except Exception:
            pass

    if "js_runtimes" not in ydl_opts:
        ydl_opts["js_runtimes"] = {'deno': {}, 'node': {}, 'quickjs': {}}
    if "remote_components" not in ydl_opts:
        ydl_opts["remote_components"] = {'ejs:github', 'ejs:npm'}
    # Note: Do NOT override extractor_args['youtube']['player_client'] here.
    # Forcing legacy 'web'/'mweb' clients triggers YouTube GVS PO Token blocks and downgrades streams to format 18 (360p).
    # Letting modern yt-dlp negotiate its built-in default clients (tv_samsung / visionos / m3u8 + deno EJS) unlocks full 1080p/4K & Premium streams.

_YTDLP_VENV_DIR = os.path.join(_APP_ROOT, ".ytdlp_venv")
_YTDLP_WORKER_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_ytdlp_worker.py")
_YTDLP_UPDATE_TTL_SEC = 12 * 3600
_ytdlp_last_update_ts = 0.0
_ytdlp_python_bin = None
_ytdlp_python_checked = False


def _venv_python_path(venv_dir):
    if sys.platform.startswith("win"):
        return os.path.join(venv_dir, "Scripts", "python.exe")
    return os.path.join(venv_dir, "bin", "python")


def _is_python_311_plus(py_bin):
    if not py_bin or not os.path.exists(py_bin):
        return False
    try:
        subprocess.check_call(
            [py_bin, "-c", "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
        return True
    except Exception:
        return False


def _python_has_ytdlp(py_bin):
    if not py_bin or not os.path.exists(py_bin):
        return False
    try:
        subprocess.check_call(
            [py_bin, "-c", "import yt_dlp"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
        return True
    except Exception:
        return False


def _find_system_python311_plus():
    home = os.path.expanduser("~")
    candidates = []
    for minor in ("3.12", "3.11", "3.13"):
        candidates.extend(sorted(glob.glob(os.path.join(home, ".pyenv", "versions", f"{minor}.*", "bin", "python")), reverse=True))
    for p in (
        "/opt/homebrew/bin/python3.12",
        "/opt/homebrew/bin/python3.11",
        "/opt/homebrew/bin/python3.13",
    ):
        candidates.append(p)
    for name in ("python3.12", "python3.11", "python3.13", "python3"):
        found = shutil.which(name)
        if found:
            candidates.append(found)

    seen = set()
    for cand in candidates:
        real = os.path.realpath(cand)
        if real in seen:
            continue
        seen.add(real)
        if _is_python_311_plus(cand):
            return cand
    return None


def _ensure_ytdlp_python():
    global _ytdlp_python_bin, _ytdlp_python_checked
    if sys.version_info >= (3, 11):
        return None
    if _ytdlp_python_checked:
        if _ytdlp_python_bin and os.path.exists(_ytdlp_python_bin):
            return _ytdlp_python_bin
        _ytdlp_python_checked = False

    venv_py = _venv_python_path(_YTDLP_VENV_DIR)
    if os.path.exists(venv_py) and _is_python_311_plus(venv_py) and _python_has_ytdlp(venv_py):
        _ytdlp_python_bin = venv_py
        _ytdlp_python_checked = True
        return _ytdlp_python_bin

    sys_py = _find_system_python311_plus()
    if not sys_py:
        rprint("[yellow]Warning: No Python 3.11+ interpreter found for isolated yt-dlp runtime. Falling back to current Python.[/yellow]")
        _ytdlp_python_bin = None
        _ytdlp_python_checked = True
        return None

    try:
        rprint(f"[cyan]Setting up isolated Python 3.11+ yt-dlp runtime at {_YTDLP_VENV_DIR}...[/cyan]")
        subprocess.check_call(
            [sys_py, "-m", "venv", _YTDLP_VENV_DIR],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=60,
        )
        subprocess.check_call(
            [venv_py, "-m", "pip", "install", "--upgrade", "yt-dlp[default]"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=120,
        )
        if _is_python_311_plus(venv_py) and _python_has_ytdlp(venv_py):
            _ytdlp_python_bin = venv_py
            _ytdlp_python_checked = True
            return _ytdlp_python_bin
    except Exception as e:
        rprint(f"[yellow]Warning: Failed to bootstrap isolated yt-dlp runtime: {e}. Falling back to current Python.[/yellow]")

    _ytdlp_python_bin = None
    _ytdlp_python_checked = True
    return None


def _sanitize_ydl_opts_for_json(ydl_opts):
    def _convert(value):
        if callable(value):
            return None
        if isinstance(value, dict):
            cleaned = {}
            for k, v in value.items():
                if k == "progress_hooks":
                    continue
                if callable(v):
                    continue
                cleaned[k] = _convert(v)
            return cleaned
        if isinstance(value, (tuple, set)):
            return [_convert(item) for item in value if not callable(item)]
        if isinstance(value, list):
            return [_convert(item) for item in value if not callable(item)]
        return value

    return _convert(ydl_opts or {})


def _build_ytdlp_env():
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    brew_bin = "/opt/homebrew/bin"
    if os.path.isdir(brew_bin):
        path_parts = env.get("PATH", "").split(os.pathsep) if env.get("PATH") else []
        if brew_bin not in path_parts:
            env["PATH"] = os.pathsep.join([brew_bin] + path_parts)
    return env


def _run_ytdlp_in_subprocess(python_bin, mode, url, ydl_opts):
    fd, result_file = tempfile.mkstemp(prefix="ytdlp_res_", suffix=".json")
    os.close(fd)
    payload = {
        "mode": mode,
        "url": url,
        "ydl_opts": _sanitize_ydl_opts_for_json(ydl_opts),
        "result_file": result_file,
    }
    try:
        proc = subprocess.Popen(
            [python_bin, _YTDLP_WORKER_SCRIPT],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=_build_ytdlp_env(),
        )
        with register_cancellable_process(proc):
            if proc.stdin is not None:
                proc.stdin.write(json.dumps(payload, ensure_ascii=False))
                proc.stdin.close()
            if proc.stdout is not None:
                for line in proc.stdout:
                    sys.stdout.write(line)
                    sys.stdout.flush()
                    check_task_cancelled()
            ret = proc.wait()

        res = None
        if os.path.exists(result_file) and os.path.getsize(result_file) > 0:
            with open(result_file, "r", encoding="utf-8") as f:
                res = json.load(f)

        if ret != 0 or not isinstance(res, dict) or not res.get("ok"):
            err_msg = (res or {}).get("error") if isinstance(res, dict) else None
            if not err_msg:
                err_msg = f"yt-dlp worker failed with exit code {ret}"
            raise RuntimeError(err_msg)

        return res.get("data")
    finally:
        if os.path.exists(result_file):
            try:
                os.remove(result_file)
            except Exception:
                pass


@contextmanager
def _isolated_cookiefile_opts(opts):
    """Copy cookiefile to a temp path so yt-dlp never overwrites the user's source file."""
    prepared = dict(opts or {})
    tmp_cookie = ""
    cookiefile = prepared.get("cookiefile")
    if cookiefile and isinstance(cookiefile, str) and os.path.isfile(cookiefile):
        fd, tmp_cookie = tempfile.mkstemp(prefix="ytdlp_cookie_", suffix=".txt")
        os.close(fd)
        shutil.copy2(cookiefile, tmp_cookie)
        prepared["cookiefile"] = tmp_cookie
    try:
        yield prepared
    finally:
        if tmp_cookie and os.path.exists(tmp_cookie):
            try:
                os.remove(tmp_cookie)
            except Exception:
                pass


def _format_browser_cookie_error(err, opts):
    msg = str(err)
    low = msg.lower()
    if (
        opts
        and opts.get("cookiesfrombrowser")
        and "could not find" in low
        and "cookies database" in low
    ):
        hint = (
            "提示：当前进程无法读取浏览器 Cookie 数据库，常见原因是："
            "1) 当前命令在受限沙盒（如 Codex 沙盒终端）中直接运行，被 macOS 拦截读取浏览器目录；"
            "2) 所选浏览器未安装或未登录 YouTube。"
            "解决方案：① 通过 VideoLingo MCP 工具（videolingo_load_media / videolingo_one_shot_process）走有权限的本地后端 127.0.0.1:8502 执行；"
            "② 重新从已登录 YouTube 的浏览器导出包含 LOGIN_INFO 的 Cookie-Editor JSON 并上传到 output/youtube_cookies.txt。"
        )
        if hint not in msg:
            return f"{msg}\n{hint}"
    return msg


def _run_with_browser_cookie_fallback(url, opts, runner):
    try:
        return runner(opts)
    except Exception as e:
        try:
            browser = str(load_key("youtube.cookies_from_browser") or "").strip()
        except Exception:
            browser = ""
        if (
            opts.get("cookiefile")
            and not opts.get("cookiesfrombrowser")
            and _is_youtube_url(url)
            and _is_youtube_auth_error(str(e))
            and browser
        ):
            rprint(
                f"[yellow]⚠️ 使用 cookiefile 访问 YouTube 被登录/人机验证拦截，"
                f"正在自动回退到浏览器 Cookie ({browser}) 重试...[/yellow]"
            )
            fallback_opts = dict(opts)
            fallback_opts.pop("cookiefile", None)
            fallback_opts["cookiesfrombrowser"] = (browser,)
            try:
                return runner(fallback_opts)
            except Exception as fallback_err:
                formatted_fb = _format_browser_cookie_error(fallback_err, fallback_opts)
                raise RuntimeError(
                    f"使用 cookiefile 失败（{e}）；已自动回退到浏览器 Cookie ({browser}) 重试，仍失败（{formatted_fb}）"
                ) from fallback_err
        formatted = _format_browser_cookie_error(e, opts)
        if formatted != str(e):
            raise RuntimeError(formatted) from e
        raise


def extract_info_ytdlp(url, ydl_opts=None):
    opts = dict(ydl_opts or {})
    py_bin = _ensure_ytdlp_python()
    if py_bin:
        return _run_with_browser_cookie_fallback(
            url, opts, lambda o: _run_ytdlp_in_subprocess(py_bin, "extract_info", url, o)
        )
    from yt_dlp import YoutubeDL

    def _run_local(o):
        with _isolated_cookiefile_opts(o) as safe_opts:
            with YoutubeDL(safe_opts) as ydl:
                return ydl.extract_info(url, download=False)

    return _run_with_browser_cookie_fallback(url, opts, _run_local)


def run_ytdlp_download(url, ydl_opts):
    opts = dict(ydl_opts or {})
    py_bin = _ensure_ytdlp_python()
    if py_bin:
        _run_with_browser_cookie_fallback(
            url, opts, lambda o: _run_ytdlp_in_subprocess(py_bin, "download", url, o)
        )
        return
    from yt_dlp import YoutubeDL

    def _run_local(o):
        with _isolated_cookiefile_opts(o) as safe_opts:
            with YoutubeDL(safe_opts) as ydl:
                ydl.download([url])

    _run_with_browser_cookie_fallback(url, opts, _run_local)


def update_ytdlp(force=False):
    global _ytdlp_last_update_ts
    now = time.time()
    if force or (now - _ytdlp_last_update_ts) >= _YTDLP_UPDATE_TTL_SEC:
        target_py = _ensure_ytdlp_python() or sys.executable
        is_isolated = (target_py != sys.executable)
        try:
            rprint("[cyan]Checking and updating yt-dlp...[/cyan]")
            subprocess.check_call(
                [target_py, "-m", "pip", "install", "--upgrade", "yt-dlp[default]"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=60,
            )
            if not is_isolated:
                # Clear all cached yt_dlp modules and submodules to prevent version mismatches
                for mod in list(sys.modules.keys()):
                    if mod == 'yt_dlp' or mod.startswith('yt_dlp.'):
                        del sys.modules[mod]
            rprint("[green]yt-dlp updated[/green]")
            _ytdlp_last_update_ts = now
        except subprocess.TimeoutExpired:
            rprint("[yellow]Warning: Check for yt-dlp update timed out. Using local version.[/yellow]")
        except Exception as e:
            rprint(f"[yellow]Warning: Failed to update yt-dlp: {e}[/yellow]")

    from yt_dlp import YoutubeDL
    return YoutubeDL

def _save_video_meta_json(save_path, info, url):
    try:
        meta = {
            "title": str(info.get("title") or "").strip(),
            "uploader": str(info.get("uploader") or info.get("channel") or "").strip(),
            "duration": info.get("duration"),
            "url": str(url or "").strip(),
        }
        with open(os.path.join(save_path, "video_meta.json"), "w", encoding="utf-8") as mf:
            json.dump(meta, mf, ensure_ascii=False, indent=2)
    except Exception:
        pass


def download_video_ytdlp(url, save_path='output', resolution='1080'):
    os.makedirs(save_path, exist_ok=True)
    # Check/update yt-dlp (prefer isolated Python 3.11+ runtime)
    update_ytdlp()

    fmt_selector = (
        'bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best'
        if resolution == 'best'
        else f'bestvideo[height<={resolution}][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<={resolution}]+bestaudio/best[height<={resolution}]/bestvideo+bestaudio/best'
    )
    ydl_opts = {
        'format': fmt_selector,
        'format_sort': ['quality', 'res', 'proto:https', 'vcodec:h264', 'acodec:m4a'],
        'merge_output_format': 'mp4',
        'outtmpl': f'{save_path}/%(title)s.%(ext)s',
        'noplaylist': True,
        'writethumbnail': True,
        'postprocessors': [{'key': 'FFmpegThumbnailsConvertor', 'format': 'jpg'}],
        'retries': 20,
        'fragment_retries': 20,
        'nocheckcertificate': True,
        'progress_hooks': [lambda _d: check_task_cancelled()],
    }

    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path:
        ydl_opts['ffmpeg_location'] = ffmpeg_path

    _add_cookies_options(ydl_opts, url=url)

    # Fetch and save metadata (title and cover) first
    try:
        ydl_opts_info = {'skip_download': True, 'noplaylist': True, 'nocheckcertificate': True}
        _add_cookies_options(ydl_opts_info, url=url)
        info = extract_info_ytdlp(url, ydl_opts_info)
        title = info.get('title', 'video')
        thumbnail_url = info.get('thumbnail')

        with open(os.path.join(save_path, 'video_title.txt'), 'w', encoding='utf-8') as f:
            f.write(title)
        _save_video_meta_json(save_path, info, url)

        if thumbnail_url:
            import requests
            res = requests.get(thumbnail_url, timeout=10)
            if res.status_code == 200:
                with open(os.path.join(save_path, 'video_cover.jpg'), 'wb') as f:
                    f.write(res.content)
    except Exception as e:
        print(f"Warning: Failed to fetch metadata in download_video: {e}")
        if _is_youtube_auth_error(str(e)):
            rprint("[bold yellow]💡 提示: YouTube 触发了人机验证拦截。您可以在 config.yaml 中配置 'youtube.cookies_from_browser' (如 'chrome') 自动读取浏览器 cookies，或者配置 'cookies_path'。[/bold yellow]")

    try:
        run_ytdlp_download(url, ydl_opts)
    except Exception as e:
        err_text = str(e)
        if (
            ("Requested format is not available" in err_text or "n challenge solving failed" in err_text)
            and (time.time() - _ytdlp_last_update_ts) > 600
        ):
            rprint("[yellow]检测到格式或 JS 挑战解析失败，正在强制更新 yt-dlp 后重试一次...[/yellow]")
            update_ytdlp(force=True)
            run_ytdlp_download(url, ydl_opts)
        else:
            if _is_youtube_auth_error(err_text):
                rprint("[bold yellow]💡 提示: YouTube 触发了人机验证拦截。您可以在 config.yaml 中配置 'youtube.cookies_from_browser' (如 'chrome') 自动读取浏览器 cookies，或者配置 'cookies_path'。[/bold yellow]")
            raise e
    
    # Check and rename files after download
    for file in os.listdir(save_path):
        if os.path.isfile(os.path.join(save_path, file)):
            filename, ext = os.path.splitext(file)
            new_filename = sanitize_filename(filename)
            if new_filename != filename:
                os.rename(os.path.join(save_path, file), os.path.join(save_path, new_filename + ext))

def find_video_files(save_path='output'):
    video_files = [file for file in glob.glob(save_path + "/*") if os.path.splitext(file)[1][1:].lower() in load_key("allowed_video_formats")]
    # change \\ to /, this happen on windows
    if sys.platform.startswith('win'):
        video_files = [file.replace("\\", "/") for file in video_files]
    
    # First try to find original video files (not processed outputs)
    original_videos = [file for file in video_files if not file.startswith("output/output")]
    
    if len(original_videos) == 1:
        return original_videos[0]
    elif len(original_videos) == 0:
        # If no original videos, look for processed video files as fallback
        # Prioritize files with specific patterns: output_sub.mp4 > output_dub.mp4 > others
        processed_videos = [file for file in video_files if file.startswith("output/output")]
        if len(processed_videos) == 1:
            return processed_videos[0]
        elif len(processed_videos) > 1:
            # Try to find the most appropriate processed video file
            sub_videos = [f for f in processed_videos if "_sub" in f]
            if sub_videos:
                return sub_videos[0]
            dub_videos = [f for f in processed_videos if "_dub" in f]
            if dub_videos:
                return dub_videos[0]
            # Return the first one if no specific pattern matches
            return processed_videos[0]
    
    # If we have multiple original videos or no videos at all, raise the original error
    all_videos = original_videos if original_videos else video_files
    raise ValueError(f"Number of videos found {len(all_videos)} is not unique. Please check.")

def download_subtitle_from_youtube_transcript_api(url, save_path='output'):
    video_id = get_youtube_video_id(url)
    if not video_id:
        rprint("[yellow]Invalid YouTube URL for youtube-transcript-api.[/yellow]")
        return None, None

    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        from youtube_transcript_api.formatters import SRTFormatter
    except ImportError:
        try:
            rprint("[cyan]Installing youtube-transcript-api...[/cyan]")
            subprocess.check_call([sys.executable, "-m", "pip", "install", "youtube-transcript-api"])
            from youtube_transcript_api import YouTubeTranscriptApi
            from youtube_transcript_api.formatters import SRTFormatter
        except Exception as e:
            rprint(f"[yellow]Failed to install youtube-transcript-api: {e}[/yellow]")
            return None, None

    cookies_path = load_key("youtube.cookies_path")
    if cookies_path:
        cookie_info = inspect_youtube_cookiefile(cookies_path)
        if not cookie_info["file_exists"]:
            cookies_path = None
        elif not cookie_info["has_auth_cookie"]:
            rprint(f"[yellow]⚠️ [youtube-transcript-api] 跳过无效 Cookie 文件: {cookie_info['auth_issue']}[/yellow]")
            cookies_path = None
        else:
            cookies_path = cookie_info["file_path"]

    try:
        import requests
        session = requests.Session()
        if cookies_path:
            try:
                from http.cookiejar import MozillaCookieJar
                cj = MozillaCookieJar(cookies_path)
                cj.load(ignore_discard=True, ignore_expires=True)
                session.cookies = cj
                rprint(f"[cyan]Loaded cookies from {cookies_path} for youtube-transcript-api[/cyan]")
            except Exception as e:
                rprint(f"[yellow]Failed to load cookies: {e}[/yellow]")

        api = YouTubeTranscriptApi(http_client=session)
        transcript_list = api.list(video_id)
        
        manual_transcripts = {}
        generated_transcripts = {}
        for t in transcript_list:
            lang_code = t.language_code
            if t.is_generated:
                generated_transcripts[lang_code] = t
            else:
                manual_transcripts[lang_code] = t

        def get_best_en_track(tracks_dict):
            if 'en' in tracks_dict:
                return tracks_dict['en']
            en_langs = [l for l in tracks_dict.keys() if l.lower().startswith('en-') or l.lower().startswith('en_')]
            if en_langs:
                return tracks_dict[en_langs[0]]
            return None

        best_transcript = get_best_en_track(manual_transcripts)
        if best_transcript:
            sub_type = "original"
        else:
            best_transcript = get_best_en_track(generated_transcripts)
            if best_transcript:
                sub_type = "auto-generated"

        if not best_transcript:
            rprint("[yellow][youtube-transcript-api] No English subtitles found.[/yellow]")
            return None, None

        rprint(f"[green][youtube-transcript-api] Found {sub_type} English subtitle with language code: {best_transcript.language_code}[/green]")
        transcript_data = best_transcript.fetch()
        
        formatter = SRTFormatter()
        srt_formatted = formatter.format_transcript(transcript_data)
        
        os.makedirs(save_path, exist_ok=True)
        target_path = os.path.join(save_path, "youtube_subtitle.srt")
        with open(target_path, 'w', encoding='utf-8') as f:
            f.write(srt_formatted)
            
        rprint(f"[green][youtube-transcript-api] Subtitle successfully saved to: {target_path}[/green]")
        return target_path, sub_type
    except Exception as e:
        rprint(f"[yellow][youtube-transcript-api] Failed to download transcript: {e}[/yellow]")
        return None, None


def download_subtitle_ytdlp(url, save_path='output'):
    """
    Downloads English subtitles for the given YouTube URL.
    Prefers manual/original English subtitles, falls back to auto-generated English subtitles.
    If neither is found, returns None.
    Otherwise, returns a tuple (subtitle_file_path, subtitle_type).
    """
    os.makedirs(save_path, exist_ok=True)

    # Check/update yt-dlp (prefer isolated Python 3.11+ runtime)
    update_ytdlp()
    
    ydl_opts_info = {
        'skip_download': True,
        'noplaylist': True,
        'nocheckcertificate': True,
    }
    _add_cookies_options(ydl_opts_info, url=url)
        
    try:
        info = extract_info_ytdlp(url, ydl_opts_info)
    except Exception as e:
        rprint(f"[red]Failed to extract video info: {e}[/red]")
        if _is_youtube_auth_error(str(e)):
            rprint("[bold yellow]💡 提示: YouTube 触发了人机验证拦截。您可以在 config.yaml 中配置 'youtube.cookies_from_browser' (如 'chrome') 自动读取浏览器 cookies，或者配置 'cookies_path'。[/bold yellow]")
        return None, "extract_failed"

    # Save video title and cover
    try:
        title = info.get('title', 'video')
        thumbnail_url = info.get('thumbnail')
        
        with open(os.path.join(save_path, 'video_title.txt'), 'w', encoding='utf-8') as f:
            f.write(title)
        _save_video_meta_json(save_path, info, url)
            
        if thumbnail_url:
            import requests
            res = requests.get(thumbnail_url, timeout=10)
            if res.status_code == 200:
                with open(os.path.join(save_path, 'video_cover.jpg'), 'wb') as f:
                    f.write(res.content)
    except Exception as e:
        rprint(f"[yellow]Warning: Failed to save metadata: {e}[/yellow]")

    # 1. Try downloading clean srt using youtube-transcript-api first
    try:
        rprint("[cyan]尝试使用 youtube-transcript-api 获取干净的 SRT 字幕...[/cyan]")
        target_path, sub_type_str = download_subtitle_from_youtube_transcript_api(url, save_path)
        if target_path and os.path.exists(target_path):
            rprint("[green]成功使用 youtube-transcript-api 获取到干净的 SRT 字幕！[/green]")
            resolve_srt_overlaps_file(target_path)
            return target_path, sub_type_str
    except Exception as e:
        rprint(f"[yellow]youtube-transcript-api 字幕下载发生异常: {e}[/yellow]")

    # 2. Try downloading clean srt from third party website
    try:
        rprint("[cyan]尝试从第三方网站获取干净的 SRT 字幕...[/cyan]")
        thirdparty_path = download_subtitle_from_thirdparty(url, save_path)
        if thirdparty_path and os.path.exists(thirdparty_path):
            rprint("[green]成功从第三方获取到干净的 SRT 字幕！[/green]")
            resolve_srt_overlaps_file(thirdparty_path)
            return thirdparty_path, "clean-srt"
        rprint("[yellow]从第三方获取字幕验证未通过，将降级使用 yt-dlp...[/yellow]")
    except Exception as e:
        rprint(f"[yellow]第三方字幕下载发生异常: {e}，将降级使用 yt-dlp...[/yellow]")

    # 3. Fallback to yt-dlp download
    subtitles = info.get('subtitles', {}) or {}
    automatic_captions = info.get('automatic_captions', {}) or {}

    selected_lang = None
    is_original = False

    # Prefer 'en' exactly, then anything starting with 'en-' or 'en_'
    def get_best_en_lang(langs_keys):
        langs = list(langs_keys)
        if 'en' in langs:
            return 'en'
        en_langs = [l for l in langs if l.lower().startswith('en-') or l.lower().startswith('en_')]
        if en_langs:
            return en_langs[0]
        return None

    selected_lang = get_best_en_lang(subtitles.keys())
    if selected_lang:
        is_original = True
    else:
        selected_lang = get_best_en_lang(automatic_captions.keys())
        if selected_lang:
            is_original = False

    if not selected_lang:
        rprint("[yellow]No English subtitles (original or auto-generated) found.[/yellow]")
        return None, "no_subtitles"

    sub_type_str = "original" if is_original else "auto-generated"
    rprint(f"[green]Found {sub_type_str} English subtitle with language code: {selected_lang}[/green]")

    # Download options
    ydl_opts_download = {
        'skip_download': True,
        'writesubtitles': is_original,
        'writeautomaticsub': not is_original,
        'subtitleslangs': [selected_lang],
        'outtmpl': f'{save_path}/youtube_subtitle.%(ext)s',
        'noplaylist': True,
        'postprocessors': [{
            'key': 'FFmpegSubtitlesConvertor',
            'format': 'srt',
        }],
        'nocheckcertificate': True,
    }

    import shutil
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path:
        ydl_opts_download['ffmpeg_location'] = ffmpeg_path

    _add_cookies_options(ydl_opts_download, url=url)

    # Clean existing temp subtitle files to avoid collision
    for f in glob.glob(f"{save_path}/youtube_subtitle.*"):
        try:
            os.remove(f)
        except Exception:
            pass

    try:
        run_ytdlp_download(url, ydl_opts_download)
    except Exception as e:
        rprint(f"[red]Failed to download subtitle: {e}[/red]")
        if _is_youtube_auth_error(str(e)):
            rprint("[bold yellow]💡 提示: YouTube 触发了人机验证拦截。您可以在 config.yaml 中配置 'youtube.cookies_from_browser' (如 'chrome') 自动读取浏览器 cookies，或者配置 'cookies_path'。[/bold yellow]")
        return None, "download_failed"

    # Find the downloaded file
    downloaded_files = glob.glob(f"{save_path}/youtube_subtitle.*")
    if not downloaded_files:
        rprint("[red]Subtitle downloaded but file not found on disk.[/red]")
        return None, "file_not_found"

    sub_file = downloaded_files[0]
    ext = os.path.splitext(sub_file)[1].lower() # .vtt or .srt
    
    # Rename to a standard name
    target_path = f"{save_path}/youtube_subtitle{ext}"
    if os.path.exists(target_path):
        os.remove(target_path)
    os.rename(sub_file, target_path)

    if ext == '.srt':
        resolve_srt_overlaps_file(target_path)

    rprint(f"[green]Subtitle successfully saved to: {target_path}[/green]")
    return target_path, sub_type_str


if __name__ == '__main__':
    # Example usage
    url = input('Please enter the URL of the video you want to download: ')
    resolution = input('Please enter the desired resolution (360/480/720/1080, default 1080): ')
    resolution = int(resolution) if resolution.isdigit() else 1080
    download_video_ytdlp(url, resolution=resolution)
    print(f"🎥 Video has been downloaded to {find_video_files()}")
