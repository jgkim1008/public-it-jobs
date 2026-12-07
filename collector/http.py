from __future__ import annotations

import time

import requests

from collector.models import SourceError

DELAY = 1.0
TIMEOUT = 20
USER_AGENT = "Mozilla/5.0 (compatible; public-it-jobs/1.0)"


def make_session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    return s


def _request(session: requests.Session, method: str, url: str, **kw) -> str:
    time.sleep(DELAY)
    try:
        r = session.request(method, url, timeout=TIMEOUT, **kw)
    except requests.RequestException as e:
        raise SourceError(f"{method} {url} 실패: {e.__class__.__name__}") from e
    if r.status_code != 200:
        raise SourceError(f"{method} {url} → HTTP {r.status_code}")
    return r.content.decode("utf-8", errors="replace")


def get_html(session: requests.Session, url: str, params: dict | None = None) -> str:
    return _request(session, "GET", url, params=params)


def post_html(session: requests.Session, url: str, data: dict) -> str:
    return _request(session, "POST", url, data=data)
