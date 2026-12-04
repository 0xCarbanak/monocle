import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from config import ToolConfig
from models import (
    DomainType, EmailStatus, MethodName, MethodReliability,
    ReconResult, EmailResult, MethodHealth, DomainSummary,
)
from core.session import create_session
from core.throttle import AdaptiveThrottle
from core.probe import ProbeManager
from core import confidence
from recon.userrealm import check_userrealm
from recon.openid import get_tenant_id
from recon.tenant import discover_tenant
from methods.credential_type import CredentialTypeMethod
from methods.onedrive import OneDriveMethod
from methods.teams import TeamsMethod
from methods.autodiscover import AutodiscoverMethod
from methods.activesync import ActiveSyncMethod
from output.console import ConsoleOutput
from output.jsonfile import write_json


METHOD_MAP = {
    "credential_type": MethodName.CREDENTIAL_TYPE,
    "onedrive": MethodName.ONEDRIVE,
    "teams": MethodName.TEAMS,
    "autodiscover": MethodName.AUTODISCOVER,
    "activesync": MethodName.ACTIVESYNC,
}


class O365Recon:

    def __init__(self, config: ToolConfig):
        self.config = config
        self.fireprox = None

        if config.fireprox:
            from core.fireprox import FireProx
            self.fireprox = FireProx(
                region=config.fireprox_region,
                profile=config.aws_profile,
            )

        self.session = create_session(config, fireprox=self.fireprox)
        self.throttle = AdaptiveThrottle(config.delay, config.max_delay)
        self.console = ConsoleOutput(config.verbose)
        self.recon: ReconResult | None = None
        self.recon_cache: dict[str, ReconResult] = {}
        self.results: dict[str, EmailResult] = {}
        self.method_health: dict[MethodName, MethodHealth] = {}
        self.domain_summaries: list[DomainSummary] = []

    def run(self):
        self.console.print_banner()

        if self.fireprox:
            self._setup_fireprox()

        try:
            self._run_pipeline()
        finally:
            if self.fireprox:
                self.console.console.print("\n[cyan]Cleaning up API Gateways...[/cyan]")
                self.fireprox.cleanup()
                self.console.console.print("[green]Gateways destroyed.[/green]")

    def _setup_fireprox(self):
        from core.fireprox import FireProx

        self.console.console.print("[cyan]Checking AWS credentials...[/cyan]")
        if not FireProx.check_credentials(
            region=self.config.fireprox_region,
            profile=self.config.aws_profile,
        ):
            self.console.console.print(
                "[red]AWS credentials not found or invalid.[/red]\n"
                "  Run: aws configure\n"
                "  Or set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY env vars\n"
                "  Needs permission: apigateway:* (create/deploy/delete REST APIs)"
            )
            raise SystemExit(1)

        self.console.console.print(
            f"[cyan]Creating API Gateways in {self.config.fireprox_region}...[/cyan]"
        )
        created = self.fireprox.setup(
            include_teams=bool(self.config.teams_token),
        )
        for name, url in created:
            self.console.console.print(f"  [green]{name}[/green] → {url}")
        self.console.console.print(
            f"[green]{len(created)} gateways active — "
            f"every request gets a different AWS IP[/green]\n"
        )

    def _run_pipeline(self):
        all_emails = self._load_emails()
        domains_emails = self._group_by_domain(all_emails)

        if self.config.recon_only:
            self.console.print_phase("Infrastructure Recon")
            recon = self._phase_recon(self.config.domain)
            self.recon = recon
            self.console.print_recon(recon)
            return

        if not domains_emails:
            self.console.console.print("[red]No emails to check.[/red]")
            return

        for domain, emails in domains_emails.items():
            self.console.console.print(f"\n[bold cyan]{'='*60}[/bold cyan]")
            self.console.console.print(f"[bold]Domain: {domain} ({len(emails)} emails)[/bold]")
            self.console.console.print(f"[bold cyan]{'='*60}[/bold cyan]")

            self.console.print_phase("Infrastructure Recon")
            recon = self._phase_recon(domain)
            self.recon = recon
            self.recon_cache[domain] = recon
            self.console.print_recon(recon)

            if recon.domain_type == DomainType.UNKNOWN:
                self.console.console.print(
                    f"[red]{domain} has no Microsoft 365 tenant. Skipping.[/red]"
                )
                continue

            if self.fireprox and recon.tenant_name:
                self._add_sharepoint_gateway(recon.tenant_name)

            self.method_health.clear()

            self.console.print_phase("Strategy Selection")
            methods = self._build_method_chain()

            if not methods:
                self.console.console.print("[red]No viable methods available.[/red]")
                continue

            self.console.console.print(
                f"Method chain: {' → '.join(m.name.value for m in methods)}"
            )

            self.console.print_phase("Enumeration")
            active_method, skipped, reason = self._select_reliable_method(methods, domain)

            if active_method is None:
                self.console.console.print(
                    "[red]All methods failed probe. Results may contain false positives.[/red]"
                )
                active_method = methods[0]
                reason = "All methods failed probe — using first as fallback (results unreliable)"

            fp_label = " via FireProx" if self.fireprox else ""
            self.console.console.print(
                f"Using: [bold]{active_method.name.value}[/bold] "
                f"({len(emails)} emails, {self.config.threads} threads{fp_label})"
            )

            raw_results, throttled_emails = self._run_method_threaded(active_method, emails)

            if throttled_emails:
                raw_results, throttled_emails = self._retry_throttled(
                    active_method, methods, throttled_emails, raw_results, domain
                )

            domain_valid = 0
            for r in raw_results:
                self.results[r.email] = EmailResult(
                    email=r.email,
                    status=r.status,
                    confidence=confidence.score([r], self.method_health),
                    methods_tested=[r],
                )
                if r.status == EmailStatus.VALID:
                    domain_valid += 1

            self.domain_summaries.append(DomainSummary(
                domain=domain,
                domain_type=recon.domain_type,
                method_used=active_method.name,
                reason=reason,
                methods_skipped=skipped,
                email_count=len(emails),
                valid_count=domain_valid,
            ))

            if self.config.cross_validate:
                self._phase_cross_validate(methods, active_method, emails, domain)

        self.console.print_phase("Results")
        self.console.print_summary(self.results, self.method_health, self.domain_summaries)

        valid_emails = [r.email for r in self.results.values() if r.status == EmailStatus.VALID]

        if self.config.output:
            write_json(self.config.output, self.recon_cache, self.method_health, self.results, self.domain_summaries)
            self.console.console.print(f"\nJSON saved to: {self.config.output}")

        if self.config.valid_output and valid_emails:
            with open(self.config.valid_output, "w") as f:
                for email in valid_emails:
                    f.write(email + "\n")
            self.console.console.print(f"Valid emails saved to: {self.config.valid_output}")
        elif self.config.valid_output:
            self.console.console.print("[yellow]No valid emails to write.[/yellow]")

    def _add_sharepoint_gateway(self, tenant_name: str):
        sp_target = f"https://{tenant_name}-my.sharepoint.com"
        if sp_target.rstrip("/") not in self.fireprox.url_map:
            self.console.console.print(
                f"[cyan]Adding SharePoint gateway for tenant: {tenant_name}[/cyan]"
            )
            url = self.fireprox.create_api(f"monocle-sp-{tenant_name}", sp_target)
            self.console.console.print(f"  [green]sharepoint[/green] → {url}")

    def _group_by_domain(self, emails: list[str]) -> dict[str, list[str]]:
        groups: dict[str, list[str]] = {}
        for email in emails:
            if "@" not in email:
                continue
            domain = email.split("@")[1].lower()
            groups.setdefault(domain, []).append(email)
        return groups

    def _phase_recon(self, domain: str) -> ReconResult:
        recon = check_userrealm(self.session, domain, self.config.timeout)
        recon.tenant_id = get_tenant_id(self.session, domain, self.config.timeout)
        recon.tenant_name = discover_tenant(self.session, domain, self.config.timeout)
        return recon

    def _load_emails(self) -> list[str]:
        if self.config.email:
            return [self.config.email]

        if self.config.email_file:
            with open(self.config.email_file) as f:
                return [line.strip() for line in f if line.strip() and "@" in line]

        return []

    def _build_method_chain(self) -> list:
        if self.config.method != "auto":
            return [self._instantiate_method(METHOD_MAP[self.config.method])]

        chain = []

        if self.recon.domain_type == DomainType.MANAGED:
            chain = [MethodName.CREDENTIAL_TYPE, MethodName.ONEDRIVE, MethodName.AUTODISCOVER]
        elif self.recon.domain_type == DomainType.FEDERATED:
            chain = [MethodName.CREDENTIAL_TYPE, MethodName.ONEDRIVE, MethodName.AUTODISCOVER, MethodName.ACTIVESYNC]
        else:
            chain = [MethodName.ONEDRIVE, MethodName.CREDENTIAL_TYPE, MethodName.AUTODISCOVER]

        if not self.recon.tenant_name:
            chain = [m for m in chain if m != MethodName.ONEDRIVE]

        if self.config.teams_token:
            chain.append(MethodName.TEAMS)

        return [self._instantiate_method(m) for m in chain]

    def _instantiate_method(self, name: MethodName):
        if name == MethodName.CREDENTIAL_TYPE:
            return CredentialTypeMethod(self.session, self.config.timeout)
        elif name == MethodName.ONEDRIVE:
            return OneDriveMethod(self.session, self.config.timeout, tenant_name=self.recon.tenant_name)
        elif name == MethodName.TEAMS:
            return TeamsMethod(self.session, self.config.timeout, token=self.config.teams_token)
        elif name == MethodName.AUTODISCOVER:
            return AutodiscoverMethod(self.session, self.config.timeout)
        elif name == MethodName.ACTIVESYNC:
            return ActiveSyncMethod(self.session, self.config.timeout)

    def _select_reliable_method(self, methods: list, domain: str = None):
        if self.config.no_probe:
            return methods[0], [], "Probe skipped (--no-probe)"

        probe_domain = domain or self.config.domain
        probe_mgr = ProbeManager(probe_domain, self.config.probe_count)
        probe_mgr.generate_emails()

        skipped = []

        for method in methods:
            self.console.console.print(f"\nProbing {method.name.value} with {self.config.probe_count} random emails...")
            probe = probe_mgr.run_probe(method, self.throttle)
            self.console.print_probe_result(probe)

            self.method_health[method.name] = MethodHealth(
                method=method.name,
                reliability=MethodReliability.RELIABLE if probe.reliable else MethodReliability.UNRELIABLE,
                probe_result=probe,
            )

            if probe.reliable:
                if skipped:
                    reason = (
                        f"Fell back from {' → '.join(skipped)} "
                        f"(returned fake emails as valid — ADFS/false positive)"
                    )
                else:
                    reason = "Passed probe — first choice"
                return method, skipped, reason

            skipped.append(method.name.value)

            if methods.index(method) < len(methods) - 1:
                next_method = methods[methods.index(method) + 1]
                self.console.print_method_switch(
                    method.name, next_method.name,
                    f"{probe.valid_count}/{probe.total} random emails returned valid"
                )

        return None, skipped, "All methods failed probe"

    def _run_method_threaded(self, method, emails: list[str]) -> tuple[list, list[str]]:
        results = []
        throttled = []
        consecutive_throttles = 0

        with ThreadPoolExecutor(max_workers=self.config.threads) as pool:
            future_map = {
                pool.submit(self._check_single, method, email): email
                for email in emails
            }

            for future in as_completed(future_map):
                try:
                    result = future.result()
                    if result.status == EmailStatus.THROTTLED:
                        throttled.append(result.email)
                        consecutive_throttles += 1
                        self.throttle.report_throttle()
                        if consecutive_throttles >= 5:
                            self.console.console.print(
                                f"[yellow][!] Heavy throttling detected "
                                f"({consecutive_throttles} consecutive) — "
                                f"queuing remaining for retry[/yellow]"
                            )
                    else:
                        consecutive_throttles = 0
                        self.throttle.report_success()
                        results.append(result)
                    self.console.print_result(result)
                except Exception:
                    pass

        return results, throttled

    def _check_single(self, method, email: str):
        self.throttle.wait()
        return method.check_email(email)

    def _retry_throttled(self, primary_method, all_methods, throttled_emails, existing_results, domain):
        self.console.console.print(
            f"\n[yellow][!] {len(throttled_emails)} emails were throttled. "
            f"Waiting 60s before retry...[/yellow]"
        )
        time.sleep(60)

        self.console.console.print(
            f"[cyan]Retrying {len(throttled_emails)} throttled emails "
            f"with {primary_method.name.value} (slower pace)...[/cyan]"
        )

        old_delay = self.throttle.base_delay
        self.throttle.base_delay = max(2.0, old_delay)
        self.throttle.current_delay = self.throttle.base_delay
        self.throttle.consecutive_throttles = 0

        retry_results, still_throttled = self._run_method_threaded(primary_method, throttled_emails)
        existing_results.extend(retry_results)

        self.throttle.base_delay = old_delay
        self.throttle.current_delay = old_delay

        if not still_throttled:
            return existing_results, []

        fallbacks = [m for m in all_methods if m.name != primary_method.name]
        if not fallbacks:
            self.console.console.print(
                f"[yellow][!] {len(still_throttled)} emails still throttled, "
                f"no fallback methods available[/yellow]"
            )
            return existing_results, still_throttled

        self.console.console.print(
            f"[yellow][!] {len(still_throttled)} emails still throttled after retry. "
            f"Testing fallback methods...[/yellow]"
        )

        probe_mgr = ProbeManager(domain, self.config.probe_count)
        probe_mgr.generate_emails()

        validated_fallback = None
        for fallback in fallbacks:
            if fallback.name in self.method_health and self.method_health[fallback.name].reliability == MethodReliability.UNRELIABLE:
                self.console.console.print(
                    f"[yellow]  Skipping {fallback.name.value} — already failed probe[/yellow]"
                )
                continue

            self.console.console.print(
                f"  Probing fallback {fallback.name.value} with {self.config.probe_count} random emails..."
            )
            probe = probe_mgr.run_probe(fallback, self.throttle)
            self.console.print_probe_result(probe)

            self.method_health[fallback.name] = MethodHealth(
                method=fallback.name,
                reliability=MethodReliability.RELIABLE if probe.reliable else MethodReliability.UNRELIABLE,
                probe_result=probe,
            )

            if probe.reliable:
                validated_fallback = fallback
                break

        if not validated_fallback:
            self.console.console.print(
                f"[red][!] No fallback method passed probe. "
                f"{len(still_throttled)} emails unresolved.[/red]"
            )
            return existing_results, still_throttled

        self.console.console.print(
            f"[cyan]Running {len(still_throttled)} throttled emails "
            f"through {validated_fallback.name.value}...[/cyan]"
        )

        fallback_results, final_throttled = self._run_method_threaded(validated_fallback, still_throttled)
        existing_results.extend(fallback_results)

        if final_throttled:
            self.console.console.print(
                f"[red][!] {len(final_throttled)} emails could not be resolved "
                f"(throttled on all methods)[/red]"
            )

        return existing_results, final_throttled

    def _phase_cross_validate(self, all_methods: list, primary_method, emails: list[str], domain: str = None):
        valid_emails = [e for e, r in self.results.items() if r.status == EmailStatus.VALID and e in emails]
        if not valid_emails:
            return

        validators = [m for m in all_methods if m.name != primary_method.name]
        if not validators:
            self.console.console.print("[yellow]No second method available for cross-validation.[/yellow]")
            return

        self.console.print_phase("Cross-Validation")

        validator = None
        probe_domain = domain or self.config.domain
        probe_mgr = ProbeManager(probe_domain, self.config.probe_count)
        probe_mgr.generate_emails()

        for candidate in validators:
            if candidate.name in self.method_health and self.method_health[candidate.name].reliability == MethodReliability.UNRELIABLE:
                continue

            probe = probe_mgr.run_probe(candidate, self.throttle)
            self.console.print_probe_result(probe)

            self.method_health[candidate.name] = MethodHealth(
                method=candidate.name,
                reliability=MethodReliability.RELIABLE if probe.reliable else MethodReliability.UNRELIABLE,
                probe_result=probe,
            )

            if probe.reliable:
                validator = candidate
                break

        if not validator:
            self.console.console.print("[yellow]No reliable second method for cross-validation.[/yellow]")
            return

        self.console.console.print(
            f"Cross-validating {len(valid_emails)} valid emails with {validator.name.value}"
        )

        cv_results, _ = self._run_method_threaded(validator, valid_emails)

        for r in cv_results:
            if r.email in self.results:
                self.results[r.email].methods_tested.append(r)
                self.results[r.email].confidence = confidence.score(
                    self.results[r.email].methods_tested, self.method_health
                )
                if r.status == EmailStatus.INVALID:
                    self.results[r.email].status = EmailStatus.UNKNOWN
