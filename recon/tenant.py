import re

import requests

from config import URLS, AUTODISCOVER_SOAP_BODY


def discover_tenant(session: requests.Session, domain: str, timeout: int = 10) -> str | None:
    name = _autodiscover_soap(session, domain, timeout)
    if name:
        return name

    name = _sharepoint_redirect(session, domain, timeout)
    if name:
        return name

    return _pattern_probe(session, domain, timeout)


def _autodiscover_soap(session: requests.Session, domain: str, timeout: int) -> str | None:
    try:
        resp = session.post(
            URLS["autodiscover_soap"],
            data=AUTODISCOVER_SOAP_BODY.format(domain=domain),
            headers={
                "Content-Type": "text/xml; charset=utf-8",
                "SOAPAction": '"http://schemas.microsoft.com/exchange/2010/Autodiscover/Autodiscover/GetFederationInformation"',
                "User-Agent": "AutodiscoverClient",
            },
            timeout=timeout,
        )
        match = re.search(
            r"<Domain>([^<>]+)\.onmicrosoft\.com</Domain>",
            resp.text,
            re.IGNORECASE,
        )
        if match:
            return match.group(1)
    except Exception:
        pass
    return None


def _sharepoint_redirect(session: requests.Session, domain: str, timeout: int) -> str | None:
    try:
        prefix = domain.split(".")[0]
        resp = session.get(
            f"https://{prefix}-my.sharepoint.com",
            allow_redirects=False,
            timeout=timeout,
        )
        if resp.status_code == 302:
            location = resp.headers.get("Location", "")
            match = re.search(r"https://([^-]+)-my\.sharepoint\.com", location)
            if match:
                return match.group(1)
    except Exception:
        pass
    return None


def _pattern_probe(session: requests.Session, domain: str, timeout: int) -> str | None:
    parts = domain.rsplit(".", 1)
    base = parts[0] if len(parts) > 1 else domain

    patterns = [
        base,
        domain.replace(".", ""),
        base.split(".")[0],
    ]
    # Deduplicate while preserving order
    seen = set()
    unique = []
    for p in patterns:
        if p not in seen:
            seen.add(p)
            unique.append(p)

    for pattern in unique:
        try:
            resp = session.get(
                f"https://{pattern}-my.sharepoint.com",
                allow_redirects=False,
                timeout=timeout,
            )
            if resp.status_code in (200, 302, 401, 403):
                return pattern
        except Exception:
            continue
    return None
