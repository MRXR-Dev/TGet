"""
downloader.py
--------------
The core of the backend. Two main functions:
    - check_video(url)    : fetches video info (no download)
    - download_video(...) : actually downloads the video

Both functions automatically use proxy_finder to locate a working
proxy, so no VPN link ever needs to be hardcoded in this file.
"""

import yt_dlp
from proxy_finder import find_working_proxy


class VideoNotAccessibleError(Exception):
    """Raised when we couldn't reach YouTube either with or without a proxy."""
    pass


def _build_ydl_opts(proxy: str | None, cookies_browser: str | None = None, extra: dict | None = None) -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "http_headers": {
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        },
        "socket_timeout": 15,  # give slow proxies more room before timing out
        "retries": 3,
    }
    if proxy:
        opts["proxy"] = proxy
    if cookies_browser:
        # Pulls cookies straight from the user's own installed browser
        # (e.g. Chrome) so YouTube sees a real logged-in session
        # instead of flagging us as a bot. Each end user's app instance
        # uses THEIR OWN local browser cookies, never anything of ours.
        opts["cookiesfrombrowser"] = (cookies_browser,)
    if extra:
        opts.update(extra)
    return opts


def _attempt_list(primary_proxy: str | None):
    """
    Builds an ordered list of (proxy, cookies_browser) combinations to
    try. We start with the most likely to work and fall back from there.
    """
    attempts = []
    if primary_proxy:
        attempts.append((primary_proxy, None))
        attempts.append((primary_proxy, "chrome"))  # YouTube bot-check fallback
    attempts.append((None, None))  # direct connection, no proxy
    return attempts


def check_video(url: str, manual_proxy: str | None = None) -> dict:
    """
    Returns video info: title, thumbnail, duration, and the list of
    available formats (qualities).
    Raises VideoNotAccessibleError if we can't connect at all (neither
    directly nor through a proxy).
    """
    proxy = find_working_proxy(manual_proxy)
    attempts = _attempt_list(proxy)

    last_error = None
    all_errors = []  # keep EVERY attempt's error, not just the last one,
    # otherwise the real proxy-attempt failure gets silently overwritten
    # by the (expected) direct-connection failure that follows it.
    for p, cookies_browser in attempts:
        try:
            with yt_dlp.YoutubeDL(_build_ydl_opts(p, cookies_browser)) as ydl:
                info = ydl.extract_info(url, download=False)
                formats = [
                    {
                        "format_id": f["format_id"],
                        "ext": f.get("ext"),
                        "resolution": f.get("resolution") or f.get("format_note"),
                        "filesize": f.get("filesize") or f.get("filesize_approx"),
                        "vcodec": f.get("vcodec"),
                        "acodec": f.get("acodec"),
                    }
                    for f in info.get("formats", [])
                    if f.get("vcodec") != "none"  # only formats that include video
                ]
                return {
                    "title": info.get("title"),
                    "thumbnail": info.get("thumbnail"),
                    "duration": info.get("duration"),
                    "uploader": info.get("uploader"),
                    "formats": formats,
                    "proxy_used": p,
                    "cookies_browser_used": cookies_browser,
                }
        except Exception as e:
            last_error = e
            all_errors.append(f"[proxy={p or 'direct'}, cookies={cookies_browser or 'none'}] {e}")
            continue

    raise VideoNotAccessibleError(" || ".join(all_errors) if all_errors else str(last_error))


def download_video(
    url: str,
    output_dir: str,
    format_id: str = "best",
    manual_proxy: str | None = None,
    cookies_browser: str | None = None,
    progress_hook=None,
) -> str:
    """
    Downloads the video. progress_hook is a callback yt-dlp will call
    during download so we can report progress % back to the UI.
    Returns the final file path on disk.

    IMPORTANT: pass in manual_proxy AND cookies_browser using the values
    that already worked during check_video() (info["proxy_used"] and
    info["cookies_browser_used"]). Re-detecting from scratch here can
    behave inconsistently, so reusing what's already confirmed working
    is far more reliable.
    """
    extra = {
        "outtmpl": f"{output_dir}/%(title)s.%(ext)s",
        "format": f"{format_id}+bestaudio/best" if format_id != "best" else "best",
        "merge_output_format": "mp4",
    }
    if progress_hook:
        extra["progress_hooks"] = [progress_hook]

    # If the caller already knows exactly what worked (proxy + cookies),
    # use that as the one and only attempt. Otherwise fall back to the
    # full auto-detection attempt list.
    if manual_proxy or cookies_browser:
        attempts = [(manual_proxy, cookies_browser), (None, None)]
    else:
        attempts = _attempt_list(find_working_proxy())

    last_error = None
    all_errors = []  # keep every attempt's error so we can see what really happened
    for p, cb in attempts:
        try:
            opts = _build_ydl_opts(p, cb, extra)
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=True)
                return ydl.prepare_filename(info)
        except Exception as e:
            last_error = e
            all_errors.append(f"[proxy={p or 'direct'}, cookies={cb or 'none'}] {e}")
            continue

    raise VideoNotAccessibleError(" || ".join(all_errors) if all_errors else str(last_error))
