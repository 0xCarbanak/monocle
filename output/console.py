from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

from models import (
    ReconResult, MethodResult, ProbeResult, EmailResult,
    MethodHealth, DomainSummary, DomainType, EmailStatus, MethodReliability,
)


class ConsoleOutput:

    def __init__(self, verbose: bool = False):
        self.console = Console()
        self.verbose = verbose

    def print_banner(self):
        self.console.print(Panel(
            "[bold]monocle[/bold] — M365 User Enumeration\n"
            "[dim]RECON → PROBE → ENUMERATE → REPORT  |  "
            "Multi-domain  |  Auto-fallback  |  FP detection  |  FireProx[/dim]",
            border_style="blue",
        ))

    def print_recon(self, recon: ReconResult):
        table = Table(title="Infrastructure Recon", show_header=False)
        table.add_column("Field", style="bold")
        table.add_column("Value")

        table.add_row("Domain", recon.domain)

        dt_colors = {
            DomainType.MANAGED: "green",
            DomainType.FEDERATED: "yellow",
            DomainType.UNKNOWN: "red",
        }
        color = dt_colors.get(recon.domain_type, "white")
        table.add_row("Domain Type", f"[{color}]{recon.domain_type.value}[/{color}]")

        table.add_row("Tenant Name", recon.tenant_name or "Not found")
        table.add_row("Tenant ID", recon.tenant_id or "Not found")

        if recon.federation_url:
            table.add_row("Federation URL", recon.federation_url)
        if recon.brand_name:
            table.add_row("Brand Name", recon.brand_name)

        table.add_row("Desktop SSO", "Yes" if recon.desktop_sso_enabled else "No")

        self.console.print(table)

    def print_probe_result(self, probe: ProbeResult):
        if probe.reliable:
            self.console.print(
                f"[green][PASS] {probe.method.value} — "
                f"{probe.valid_count}/{probe.total} random emails returned valid[/green]"
            )
        else:
            self.console.print(
                f"[red][FAIL] {probe.method.value} — "
                f"{probe.valid_count}/{probe.total} random emails returned valid "
                f"— METHOD UNRELIABLE[/red]"
            )

    def print_method_switch(self, old_method, new_method, reason: str):
        self.console.print(
            f"[yellow]Switching from {old_method.value} to {new_method.value}: {reason}[/yellow]"
        )

    def print_phase(self, name: str):
        self.console.print(f"[cyan]── Phase: {name} ──[/cyan]")

    def print_result(self, result: MethodResult):
        if result.status == EmailStatus.VALID:
            self.console.print(f"[green][+] {result.email}[/green]")
        elif result.status == EmailStatus.INVALID:
            if self.verbose:
                self.console.print(f"[red][-] {result.email}[/red]")
        elif result.status == EmailStatus.THROTTLED:
            self.console.print(f"[yellow][!] THROTTLED: {result.email}[/yellow]")
        elif result.status == EmailStatus.ERROR:
            if self.verbose:
                self.console.print(f"[yellow][?] ERROR: {result.email}[/yellow]")
        elif result.status == EmailStatus.UNKNOWN:
            if self.verbose:
                self.console.print(f"[yellow][?] {result.email}[/yellow]")

    def print_summary(self, results: dict[str, EmailResult], method_health: dict, domain_summaries: list[DomainSummary] = None):
        if domain_summaries:
            dt = Table(title="Per-Domain Decisions", show_header=True)
            dt.add_column("Domain", style="bold")
            dt.add_column("Type")
            dt.add_column("Method Used", style="green")
            dt.add_column("Reason")
            dt.add_column("Skipped")
            dt.add_column("Emails")
            dt.add_column("Valid")

            for ds in domain_summaries:
                dt_colors = {
                    DomainType.MANAGED: "green",
                    DomainType.FEDERATED: "yellow",
                    DomainType.UNKNOWN: "red",
                }
                color = dt_colors.get(ds.domain_type, "white")
                skipped_str = ", ".join(ds.methods_skipped) if ds.methods_skipped else "-"
                dt.add_row(
                    ds.domain,
                    f"[{color}]{ds.domain_type.value}[/{color}]",
                    ds.method_used.value,
                    ds.reason,
                    f"[red]{skipped_str}[/red]" if ds.methods_skipped else skipped_str,
                    str(ds.email_count),
                    f"[green]{ds.valid_count}[/green]",
                )

            self.console.print(dt)
            self.console.print()

        valid = [r for r in results.values() if r.status == EmailStatus.VALID]
        invalid = [r for r in results.values() if r.status == EmailStatus.INVALID]
        unknown = [r for r in results.values()
                   if r.status not in (EmailStatus.VALID, EmailStatus.INVALID)]

        table = Table(title="Totals", show_header=False)
        table.add_column("Metric", style="bold")
        table.add_column("Value")

        table.add_row("Total Checked", str(len(results)))
        table.add_row("Valid", f"[green]{len(valid)}[/green]")
        table.add_row("Invalid", str(len(invalid)))
        table.add_row("Unknown", str(len(unknown)))

        self.console.print(table)

        unreliable = [
            h.method.value for h in method_health.values()
            if isinstance(h, MethodHealth) and h.reliability == MethodReliability.UNRELIABLE
        ]
        if unreliable:
            self.console.print(
                f"[yellow]Unreliable methods (failed probe): {', '.join(unreliable)}[/yellow]"
            )

        if valid:
            self.console.print("\n[green bold]Valid emails:[/green bold]")
            for r in valid:
                self.console.print(f"  {r.email}")
