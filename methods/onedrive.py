from models import MethodResult, MethodName, EmailStatus
from methods.base import EnumMethod


class OneDriveMethod(EnumMethod):
    name = MethodName.ONEDRIVE

    def __init__(self, session, timeout=10, tenant_name=None, **kwargs):
        super().__init__(session, timeout)
        self.tenant_name = tenant_name

    def requires_auth(self) -> bool:
        return False

    def generates_signin_logs(self) -> bool:
        return False

    def check_email(self, email: str) -> MethodResult:
        try:
            user_part, domain_part = email.split("@")
            user_part = user_part.replace(".", "_")
            domain_part = domain_part.replace(".", "_")

            url = (
                f"https://{self.tenant_name}-my.sharepoint.com"
                f"/personal/{user_part}_{domain_part}/_layouts/15/onedrive.aspx"
            )

            resp = self.session.get(
                url, timeout=self.timeout, allow_redirects=False
            )

            if resp.status_code in (200, 401, 403, 302):
                status = EmailStatus.VALID
            elif resp.status_code == 404:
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
