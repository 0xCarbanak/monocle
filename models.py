from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import time


class DomainType(Enum):
    MANAGED = "Managed"
    FEDERATED = "Federated"
    UNKNOWN = "Unknown"


class EmailStatus(Enum):
    VALID = "valid"
    INVALID = "invalid"
    UNKNOWN = "unknown"
    THROTTLED = "throttled"
    ERROR = "error"


class MethodName(Enum):
    CREDENTIAL_TYPE = "GetCredentialType"
    ONEDRIVE = "OneDrive"
    TEAMS = "Teams"
    AUTODISCOVER = "Autodiscover"
    ACTIVESYNC = "ActiveSync"


class MethodReliability(Enum):
    RELIABLE = "reliable"
    UNRELIABLE = "unreliable"
    UNTESTED = "untested"


@dataclass
class ReconResult:
    domain: str
    domain_type: DomainType
    tenant_name: Optional[str] = None
    tenant_id: Optional[str] = None
    federation_url: Optional[str] = None
    brand_name: Optional[str] = None
    desktop_sso_enabled: bool = False


@dataclass
class MethodResult:
    email: str
    method: MethodName
    status: EmailStatus
    raw_code: Optional[int] = None
    raw_response: Optional[dict] = None
    timestamp: float = field(default_factory=time.time)


@dataclass
class ProbeResult:
    method: MethodName
    total: int
    valid_count: int
    reliable: bool
    details: list[MethodResult] = field(default_factory=list)

    @property
    def valid_rate(self) -> float:
        return self.valid_count / self.total if self.total > 0 else 0.0


@dataclass
class EmailResult:
    email: str
    status: EmailStatus
    confidence: float = 0.0
    methods_tested: list[MethodResult] = field(default_factory=list)


@dataclass
class MethodHealth:
    method: MethodName
    reliability: MethodReliability = MethodReliability.UNTESTED
    probe_result: Optional[ProbeResult] = None
    throttle_count: int = 0
    error_count: int = 0


@dataclass
class DomainSummary:
    domain: str
    domain_type: DomainType
    method_used: MethodName
    reason: str
    methods_skipped: list[str] = field(default_factory=list)
    email_count: int = 0
    valid_count: int = 0
