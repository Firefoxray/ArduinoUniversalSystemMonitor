"""Read-only qBittorrent status, compatible with the existing QBT frame."""
from __future__ import annotations
import http.cookiejar
import json
import math
import os
import urllib.parse
import urllib.request
from .protocol import clean_field

KEYS = ("status", "active_downloads", "active_seeding", "down_speed", "up_speed", "top_torrent", "top_state", "progress", "eta")

def fallback(status):
    return dict(zip(KEYS, (status, *["--"] * 8)))

def truth(value):
    return str(value).strip().lower() in ("1", "true", "yes", "on")

def rate(value):
    value = max(0, float(value or 0))
    if value >= 1024**2:
        return f"{value/1024**2:.1f} MB/s"
    if value >= 1024:
        return f"{value/1024:.0f} KB/s"
    return f"{value:.0f} B/s"

def eta(value):
    try:
        seconds = int(value)
        if seconds < 0 or seconds >= 8640000:
            return "--"
        h, rem = divmod(seconds, 3600)
        m, s = divmod(rem, 60)
        return f"{h}h {m}m" if h else f"{m}m {s}s"
    except (TypeError, ValueError, OverflowError):
        return "--"

def summarize(payload):
    state = payload.get("server_state", {})
    torrents = payload.get("torrents", {})
    torrents = [t for t in torrents.values() if isinstance(t, dict)]
    downloads = [t for t in torrents if str(t.get("state","")).lower() in {"downloading","stalleddl","metadl","queueddl","forceddl","checkingdl"}]
    seeds = [t for t in torrents if str(t.get("state","")).lower() in {"uploading","stalledup","queuedup","forcedup"}]
    result = fallback("No active torrents")
    result.update(active_downloads=str(len(downloads)), active_seeding=str(len(seeds)),
                  down_speed=rate(state.get("dl_info_speed")), up_speed=rate(state.get("up_info_speed")))
    if downloads:
        top = max(downloads, key=lambda t: float(t.get("dlspeed") or 0))
        progress = float(top.get("progress") or 0)
        if not math.isfinite(progress):
            progress = 0
        result.update(status="Active downloads", top_torrent=clean_field(top.get("name","--"),60),
                      top_state="Downloading", progress=f"{max(0,min(1,progress))*100:.1f}%", eta=eta(top.get("eta")))
    elif seeds:
        top = max(seeds, key=lambda t: float(t.get("upspeed") or 0))
        result.update(status="Active seeding", top_torrent=clean_field(top.get("name","--"),60), top_state="Seeding", progress="100.0%")
    return result

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def poll(config):
    def value(key, default=""):
        return os.environ.get("ARDUINO_MONITOR_" + key.upper(), config.get(key, default))
    if not truth(value("qbittorrent_enabled", False)):
        return fallback("qBittorrent disabled")
    try:
        parsed = urllib.parse.urlsplit(str(value("qbittorrent_url","http://127.0.0.1:8080")))
        host = str(value("qbittorrent_host",parsed.hostname or "127.0.0.1"))
        port = int(value("qbittorrent_port",parsed.port or 8080))
        if parsed.scheme not in ("http","https") or not 1 <= port <= 65535 or any(c in host for c in "/@?# \r\n"):
            raise ValueError("Invalid endpoint")
        base = f"{parsed.scheme}://{host}:{port}"
        timeout = max(.5,min(5,float(value("qbittorrent_timeout",1.5))))
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(), urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        opener.addheaders = [("Referer",base),("User-Agent","UASM/13")]
        username = str(value("qbittorrent_username"))
        if username:
            body = urllib.parse.urlencode({"username":username,"password":str(value("qbittorrent_password"))}).encode()
            with opener.open(base+"/api/v2/auth/login",data=body,timeout=timeout) as response:
                if response.read(256).strip() != b"Ok.":
                    return fallback("qBittorrent login failed")
        with opener.open(base+"/api/v2/sync/maindata?rid=0",timeout=timeout) as response:
            return summarize(json.loads(response.read(8*1024*1024)))
    except (OSError, ValueError, TypeError, AttributeError, OverflowError):
        return fallback("qBittorrent unavailable")

def frame(status):
    limits = (36,6,6,18,18,60,12,10,18)
    return ("QBT|"+"|".join(clean_field(status.get(k,"--"),n) for k,n in zip(KEYS,limits))+"\n").encode("ascii",errors="replace")
