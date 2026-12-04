from models import MethodResult, MethodName, EmailStatus
from methods.base import EnumMethod


class AutodiscoverMethod(EnumMethod):
    name = MethodName.AUTODISCOVER

    def requires_auth(self) -> bool:
        return False

    def generates_signin_logs(self) -> bool:
        return False

    def check_email(self, email: str) -> MethodResult:
        url = (
            f"https://outlook.office365.com/autodiscover/autodiscover.json"
            f"/v1.0/{email}?Protocol=Autodiscoverv1"
        )
        headers = {
            "User-Agent": (
                "Microsoft Office/16.0 (Windows NT 10.0; "
                "Microsoft Outlook 16.0.12026; Pro)"
            ),
        }

        try:
            resp = self.session.get(
                url,
                headers=headers,
                timeout=self.timeout,
                allow_redirects=False,
            )

            if resp.status_code == 200:
                status = EmailStatus.VALID
            elif resp.status_code == 302:
                if "Vary" in resp.headers:
                    status = EmailStatus.VALID
                else:
                    status = EmailStatus.INVALID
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
