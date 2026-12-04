import re

import requests

from config import URLS


def get_tenant_id(session: requests.Session, domain: str, timeout: int = 10) -> str | None:
    try:
        url = URLS["openid_config"].format(domain=domain)
        resp = session.get(url, timeout=timeout)
        if resp.status_code != 200:
            return None
        data = resp.json()
        issuer = data.get("issuer", "")
        match = re.search(r"https://sts\.windows\.net/([^/]+)/", issuer)
        if match:
            return match.group(1)
        return None
    except Exception:
        return None
