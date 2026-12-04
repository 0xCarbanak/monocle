from abc import ABC, abstractmethod

from models import MethodResult, MethodName


class EnumMethod(ABC):
    name: MethodName

    def __init__(self, session, timeout=10, **kwargs):
        self.session = session
        self.timeout = timeout

    @abstractmethod
    def check_email(self, email: str) -> MethodResult:
        ...

    @abstractmethod
    def requires_auth(self) -> bool:
        ...

    @abstractmethod
    def generates_signin_logs(self) -> bool:
        ...
