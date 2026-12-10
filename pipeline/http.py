import time

import requests


class FetchError(Exception):
    pass


def get(url, params=None, headers=None, tries=3):
    """GET with retry on 429/5xx. Error messages never include params (they may hold API keys)."""
    err = "unknown"
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers=headers, timeout=30)
        except requests.RequestException as e:
            err = f"network {type(e).__name__}"
        else:
            if r.status_code == 200:
                return r
            err = f"HTTP {r.status_code}"
            if r.status_code not in (429, 500, 502, 503, 504):
                break
        if i < tries - 1:
            time.sleep(2 ** (i + 1))
    raise FetchError(f"{url} -> {err}")
