import random
import string

from models import EmailStatus, MethodResult, ProbeResult, MethodName


class ProbeManager:
    def __init__(self, domain: str, count: int = 10):
        self.domain = domain
        self.count = count
        self.probe_emails: list[str] = []

    def generate_emails(self) -> list[str]:
        chars = string.ascii_lowercase + string.digits
        self.probe_emails = [
            f"{''.join(random.choices(chars, k=random.randint(8, 12)))}@{self.domain}"
            for _ in range(self.count)
        ]
        return self.probe_emails

    def run_probe(self, method, throttle) -> ProbeResult:
        if not self.probe_emails:
            self.generate_emails()

        results: list[MethodResult] = []
        for email in self.probe_emails:
            throttle.wait()
            result = method.check_email(email)
            results.append(result)

        valid_count = sum(1 for r in results if r.status == EmailStatus.VALID)

        return ProbeResult(
            method=method.name,
            total=len(results),
            valid_count=valid_count,
            reliable=valid_count < 3,
            details=results,
        )
