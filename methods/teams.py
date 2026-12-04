from models import MethodResult, MethodName, EmailStatus
from methods.base import EnumMethod


class TeamsMethod(EnumMethod):
    name = MethodName.TEAMS

    def __init__(self, session, timeout=10, token=None, **kwargs):
        super().__init__(session, timeout)
        self.token = token

    def requires_auth(self) -> bool:
        return True

    def generates_signin_logs(self) -> bool:
        return False

    def check_email(self, email: str) -> MethodResult:
        url = (
            f"https://teams.microsoft.com/api/mt/emea/beta/users"
            f"/{email}/externalsearchv3?includeTFLUsers=true"
        )
        headers = {
            "Authorization": f"Bearer {self.token}",
            "X-Ms-Client-Version": "27/1.0.0.2021011237",
        }

        try:
            resp = self.session.get(
                url, headers=headers, timeout=self.timeout
            )

            raw_response = None
            try:
                raw_response = resp.json()
            except Exception:
                pass

            if resp.status_code == 200:
                if isinstance(raw_response, list) and len(raw_response) > 0:
                    status = EmailStatus.VALID
                else:
                    status = EmailStatus.INVALID
            elif resp.status_code == 403:
                status = EmailStatus.VALID
            elif resp.status_code == 404:
                status = EmailStatus.INVALID
            elif resp.status_code == 401:
                status = EmailStatus.ERROR
            else:
                status = EmailStatus.UNKNOWN

            return MethodResult(
                email=email,
                method=self.name,
                status=status,
                raw_code=resp.status_code,
                raw_response=raw_response,
            )

        except Exception:
            return MethodResult(
                email=email,
                method=self.name,
                status=EmailStatus.ERROR,
            )
