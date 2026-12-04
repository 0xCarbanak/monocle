import requests

from models import DomainType, ReconResult
from config import URLS


def check_userrealm(session: requests.Session, domain: str, timeout: int = 10) -> ReconResult:
    try:
        url = URLS["getuserrealm"]
        resp = session.get(url, params={"login": f"user@{domain}"}, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        raw_text = resp.text

        ns_type = data.get("NameSpaceType", "").lower()
        if ns_type == "managed":
            domain_type = DomainType.MANAGED
        elif ns_type == "federated":
            domain_type = DomainType.FEDERATED
        else:
            domain_type = DomainType.UNKNOWN

        return ReconResult(
            domain=domain,
            domain_type=domain_type,
            federation_url=data.get("AuthURL"),
            brand_name=data.get("FederationBrandName"),
            desktop_sso_enabled="DesktopSsoEnabled" in raw_text,
        )
    except Exception:
        return ReconResult(domain=domain, domain_type=DomainType.UNKNOWN)
