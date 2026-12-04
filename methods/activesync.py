import base64

from models import MethodResult, MethodName, EmailStatus
from methods.base import EnumMethod


class ActiveSyncMethod(EnumMethod):
    name = MethodName.ACTIVESYNC

    def requires_auth(self) -> bool:
        return False

    def generates_signin_logs(self) -> bool:
        return True

    def check_email(self, email: str) -> MethodResult:
        url = "https://outlook.office365.com/Microsoft-Server-ActiveSync"
        credentials = base64.b64encode(
            f"{email}:FakePassword123!".encode()
        ).decode()
        headers = {
            "Authorization": f"Basic {credentials}",
            "MS-ASProtocolVersion": "14.0",
            "User-Agent": (
                "Microsoft Office/16.0 (Windows NT 10.0; "
                "Microsoft Outlook 16.0.12026; Pro)"
            ),
        }

        try:
            resp = self.session.options(
                url, headers=headers, timeout=self.timeout
            )

            if "X-MailboxGuid" in resp.headers:
                status = EmailStatus.VALID
            elif resp.headers.get("X-CasErrorCode") == "UserNotFound":
                status = EmailStatus.INVALID
            elif resp.status_code == 200:
                status = EmailStatus.VALID
            else:
                status = EmailStatus.UNKNOWN

            return MethodResult(
                email=email,
                method=self.name,
                status=status,
                raw_code=resp.status_code,
            )

        except Exception:
            return MethodResult(
                email=email,
                method=self.name,
                status=EmailStatus.ERROR,
            )
