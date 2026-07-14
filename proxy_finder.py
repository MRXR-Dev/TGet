"""
proxy_finder.py
----------------
This module is responsible for detecting whether the user has a proxy
client (V2Ray, Xray, Clash, Shadowsocks, etc.) currently running on
their system — without needing to know exactly which app they're using.

How it works:
1. First, check system environment variables (e.g. http_proxy) in case
   the user has already configured a system-wide proxy.
2. If nothing is found there, test a list of common local ports that
   most popular proxy clients on Linux tend to use.
3. For every port that appears open, actually send a real request
   through it to confirm it's a working proxy and not just an open
   port with nothing useful behind it.

The final output is a proxy URL ready to be passed directly to yt-dlp,
for example:
    socks5h://127.0.0.1:10808
"""

import os
import socket
import requests

# Common local SOCKS ports used by popular proxy clients on Linux.
# If you discover another client using a different port, just add it
# to this list.
COMMON_SOCKS_PORTS = [10808, 10809, 1080, 1086, 7891, 2080, 4780]

# Common local HTTP proxy ports (some clients, like Clash, expose an
# HTTP proxy in addition to SOCKS).
COMMON_HTTP_PORTS = [7890, 8080, 8118, 8889]

TEST_URL = "https://www.google.com/generate_204"
TIMEOUT = 3  # seconds — kept short so each port test is fast


def _is_port_open(host: str, port: int) -> bool:
    """Quickly checks whether a local port is open (accepting connections)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex((host, port)) == 0


def _test_proxy_works(proxy_url: str) -> bool:
    """Confirms the proxy actually forwards traffic, not just that the port is open."""
    try:
        r = requests.get(
            TEST_URL,
            proxies={"http": proxy_url, "https": proxy_url},
            timeout=TIMEOUT,
        )
        return r.status_code in (200, 204)
    except Exception:
        return False


def get_env_proxy() -> str | None:
    """Checks if the user has already set a system-wide proxy via env vars."""
    for var in ("https_proxy", "HTTPS_PROXY", "http_proxy", "HTTP_PROXY", "all_proxy", "ALL_PROXY"):
        val = os.environ.get(var)
        if val:
            return val
    return None


def find_working_proxy(manual_override: str | None = None) -> str | None:
    """
    Main entry point. If manual_override is provided (the user typed a
    proxy address into the app's settings themselves), it takes
    priority. Otherwise we auto-scan for a working proxy.
    Returns a ready-to-use proxy URL, or None if nothing was found.
    """
    if manual_override:
        return manual_override if _test_proxy_works(manual_override) else None

    # Step 1: system-configured proxy
    env_proxy = get_env_proxy()
    if env_proxy and _test_proxy_works(env_proxy):
        return env_proxy

    # Step 2: scan common SOCKS ports
    for port in COMMON_SOCKS_PORTS:
        if _is_port_open("127.0.0.1", port):
            proxy_url = f"socks5h://127.0.0.1:{port}"
            if _test_proxy_works(proxy_url):
                return proxy_url

    # Step 3: scan common HTTP ports
    for port in COMMON_HTTP_PORTS:
        if _is_port_open("127.0.0.1", port):
            proxy_url = f"http://127.0.0.1:{port}"
            if _test_proxy_works(proxy_url):
                return proxy_url

    return None
