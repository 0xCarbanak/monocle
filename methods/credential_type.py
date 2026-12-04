from models import MethodResult, MethodName, EmailStatus
from methods.base import EnumMethod


class CredentialTypeMethod(EnumMethod):
    name = MethodName.CREDENTIAL_TYPE

    def requires_auth(self) -> bool:
        return False

    def generates_signin_logs(self) -> bool:
        return False

    def check_email(self, email: str) -> MethodResult:
        url = "https://login.microsoftonline.com/common/GetCredentialType"
        body = {
            "Username": email,
            "isOtherIdpSupported": True,
            "checkPhones": False,
            "isRemoteNGCSupported": True,
            "isCookieBannerShown": False,
            "isFidoSupported": True,
            "originalRequest": "",
            "country": "US",
            "forceotclogin": False,
            "isExternalFederationDisallowed": False,
            "isRemoteConnectSupported": False,
            "federationFlags": 0,
            "isSignup": False,
            "flowToken": "",
            "isAccessPassSupported": True,
        }

        try:
            resp = self.session.post(url, json=body, timeout=self.timeout)
            data = resp.json()

            if data.get("ThrottleStatus") == 1:
                return MethodResult(
                    email=email,
                    method=self.name,
                    status=EmailStatus.THROTTLED,
                    raw_response=data,
                )

            code = data.get("IfExistsResult")

            if code in (0, 5, 6):
                status = EmailStatus.VALID
            elif code == 1:
                status = EmailStatus.INVALID
            elif code == 2:
                status = EmailStatus.THROTTLED
            else:
                status = EmailStatus.UNKNOWN

            return MethodResult(
                email=email,
                method=self.name,
                status=status,
                raw_code=code,
                raw_response=data,
            )

        except Exception:
            return MethodResult(
                email=email,
                method=self.name,
                status=EmailStatus.ERROR,
            )
