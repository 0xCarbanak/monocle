from dataclasses import dataclass, field
from typing import Optional

URLS = {
    "getuserrealm": "https://login.microsoftonline.com/getuserrealm.srf",
    "openid_config": "https://login.microsoftonline.com/{domain}/.well-known/openid-configuration",
    "credential_type": "https://login.microsoftonline.com/common/GetCredentialType",
    "autodiscover_soap": "https://autodiscover-s.outlook.com/autodiscover/autodiscover.svc",
    "autodiscover_json": "https://outlook.office365.com/autodiscover/autodiscover.json/v1.0/{email}?Protocol=Autodiscoverv1",
    "activesync": "https://outlook.office365.com/Microsoft-Server-ActiveSync",
    "onedrive": "https://{tenant}-my.sharepoint.com/personal/{user_domain}/_layouts/15/onedrive.aspx",
    "teams_search": "https://teams.microsoft.com/api/mt/emea/beta/users/{email}/externalsearchv3?includeTFLUsers=true",
}

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15",
]

AUTODISCOVER_SOAP_BODY = """<?xml version="1.0" encoding="utf-8"?>
<soap:Envelope xmlns:exm="http://schemas.microsoft.com/exchange/services/2006/messages"
               xmlns:ext="http://schemas.microsoft.com/exchange/services/2006/types"
               xmlns:a="http://www.w3.org/2005/08/addressing"
               xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
               xmlns:xsd="http://www.w3.org/2001/XMLSchema">
  <soap:Header>
    <a:Action soap:mustUnderstand="1">http://schemas.microsoft.com/exchange/2010/Autodiscover/Autodiscover/GetFederationInformation</a:Action>
    <a:To soap:mustUnderstand="1">https://autodiscover-s.outlook.com/autodiscover/autodiscover.svc</a:To>
    <a:ReplyTo>
      <a:Address>http://www.w3.org/2005/08/addressing/anonymous</a:Address>
    </a:ReplyTo>
  </soap:Header>
  <soap:Body>
    <GetFederationInformationRequestMessage xmlns="http://schemas.microsoft.com/exchange/2010/Autodiscover">
      <Request>
        <Domain>{domain}</Domain>
      </Request>
    </GetFederationInformationRequestMessage>
  </soap:Body>
</soap:Envelope>"""


@dataclass
class ToolConfig:
    domain: Optional[str] = None
    email: Optional[str] = None
    email_file: Optional[str] = None
    method: str = "auto"
    threads: int = 5
    delay: float = 0.3
    max_delay: float = 30.0
    proxy: Optional[str] = None
    timeout: int = 10
    teams_token: Optional[str] = None
    cross_validate: bool = False
    recon_only: bool = False
    no_probe: bool = False
    probe_count: int = 10
    output: Optional[str] = None
    valid_output: Optional[str] = None
    verbose: bool = False
    fireprox: bool = False
    fireprox_region: str = "us-east-1"
    aws_profile: Optional[str] = None
