import random

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config import ToolConfig, USER_AGENTS


class FireProxSession(requests.Session):

    def __init__(self, fireprox):
        super().__init__()
        self._fireprox = fireprox

    def request(self, method, url, **kwargs):
        url = self._fireprox.rewrite_url(url)
        return super().request(method, url, **kwargs)


def create_session(config: ToolConfig, fireprox=None) -> requests.Session:
    if fireprox:
        session = FireProxSession(fireprox)
    else:
        session = requests.Session()

    session.headers.update({
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "application/json",
        "Accept-Language": "en-US,en;q=0.9",
    })

    if config.proxy:
        session.proxies = {
            "http": config.proxy,
            "https": config.proxy,
        }

    retry = Retry(
        total=2,
        backoff_factor=0.5,
        status_forcelist=[500, 502, 503],
    )
    adapter = HTTPAdapter(
        pool_connections=10,
        pool_maxsize=config.threads,
        max_retries=retry,
    )
    session.mount("http://", adapter)
    session.mount("https://", adapter)

    return session
