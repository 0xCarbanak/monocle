import argparse
from config import ToolConfig


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="monocle",
        description=(
            "Microsoft 365 user enumeration with smart infrastructure detection, "
            "false-positive mitigation, automatic method fallback, and optional AWS\n"
            "API Gateway IP rotation (FireProx) to avoid throttling.\n\n"
            "How it works:\n"
            "  1. RECON    — Detects domain type (Managed/Federated/ADFS), tenant name, ID\n"
            "  2. PROBE    — Tests each method with random bogus emails to catch false positives\n"
            "  3. ENUMERATE — Runs the validated method; if throttled, waits and retries,\n"
            "                 then falls back to next probed method for unresolved emails\n"
            "                 With --fireprox: each request exits from a different AWS IP\n"
            "  4. REPORT   — Per-domain decision log showing method used and why\n"
        ),
        epilog=(
            "Examples:\n"
            "  monocle -f emails.txt                        Multi-domain auto-detect\n"
            "  monocle -f emails.txt -o out.json --valid-output valid.txt\n"
            "  monocle -f emails.txt -m onedrive            Force OneDrive method\n"
            "  monocle -f emails.txt --cross-validate       Confirm with 2nd method\n"
            "  monocle -d target.com --recon-only           Just infrastructure recon\n"
            "  monocle -e user@target.com                   Single email check\n"
            "  monocle -f emails.txt --delay 1.5 -t 3      Slow & stealthy\n"
            "  monocle -f emails.txt --fireprox             AWS IP rotation\n"
            "  monocle -f emails.txt --fireprox --fireprox-region eu-west-1\n"
            "\n"
            "Domains are auto-extracted from the email list. Each domain gets its own\n"
            "recon, probe, and enumeration cycle. Every method (including throttle\n"
            "fallbacks) is validated with random bogus emails before use.\n"
            "\n"
            "Methods (auto-selected per domain):\n"
            "  credential_type  GetCredentialType API (fast, no auth, no logs)\n"
            "  onedrive         SharePoint personal site probing (no auth, no logs)\n"
            "  teams            Teams external search (needs --teams-token)\n"
            "  autodiscover     Autodiscover JSON endpoint (no auth)\n"
            "  activesync       ActiveSync OPTIONS (generates sign-in logs!)\n"
            "\n"
            "FireProx setup (for --fireprox):\n"
            "  pip install boto3\n"
            "  aws configure  (needs apigateway:* permissions)\n"
            "  Gateways are auto-created on start and auto-destroyed on exit.\n"
            "  Each request gets a different AWS IP — effectively zero throttling.\n"
            "  Cost: free tier = 1M requests/month, then $3.50/million.\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument("-d", "--domain", help="Target domain (auto-detected from email list if omitted)")

    target = parser.add_mutually_exclusive_group()
    target.add_argument("-e", "--email", help="Single email to check")
    target.add_argument("-f", "--file", help="Email list file (multi-domain supported, one per line)")

    parser.add_argument(
        "-m", "--method",
        choices=["auto", "credential_type", "onedrive", "teams", "autodiscover", "activesync"],
        default="auto",
        help="Force enumeration method (default: auto-select based on domain type)",
    )
    parser.add_argument("--teams-token", help="Bearer token for Teams method (from browser dev tools)")

    parser.add_argument("-t", "--threads", type=int, default=5, help="Concurrent threads (default: 5)")
    parser.add_argument("--delay", type=float, default=0.3, help="Base delay between requests in seconds (default: 0.3)")
    parser.add_argument("--max-delay", type=float, default=30.0, help="Max backoff delay when throttled (default: 30)")

    parser.add_argument("--cross-validate", action="store_true", help="Run a second probed method on valid results to confirm")
    parser.add_argument("--no-probe", action="store_true", help="Skip bogus email pre-test (not recommended — disables FP detection)")
    parser.add_argument("--probe-count", type=int, default=10, help="Number of random bogus emails to test per method (default: 10)")

    parser.add_argument("--proxy", help="Proxy URL (e.g., socks5://127.0.0.1:1080)")
    parser.add_argument("--timeout", type=int, default=10, help="HTTP request timeout in seconds (default: 10)")

    fp_group = parser.add_argument_group("FireProx (AWS IP rotation)")
    fp_group.add_argument("--fireprox", action="store_true",
                          help="Route requests through AWS API Gateway — different IP per request")
    fp_group.add_argument("--fireprox-region", default="us-east-1",
                          help="AWS region for API Gateways (default: us-east-1)")
    fp_group.add_argument("--aws-profile", default=None,
                          help="AWS CLI profile name (default: use env vars or default profile)")

    parser.add_argument("-o", "--output", help="Full JSON report output file")
    parser.add_argument("--valid-output", help="Save valid emails to a plain txt file (one per line)")
    parser.add_argument("-v", "--verbose", action="store_true", help="Show all results including invalid/unknown")
    parser.add_argument("--recon-only", action="store_true", help="Only run infrastructure recon, skip enumeration")

    return parser


def parse_config() -> ToolConfig:
    parser = build_parser()
    args = parser.parse_args()

    if not args.recon_only and not args.email and not args.file:
        parser.error("Either -e/--email, -f/--file, or --recon-only is required")

    if args.recon_only and not args.domain:
        parser.error("--recon-only requires -d/--domain")

    if args.email and not args.domain:
        args.domain = args.email.split("@")[1] if "@" in args.email else None
        if not args.domain:
            parser.error("Could not extract domain from email, use -d/--domain")

    return ToolConfig(
        domain=args.domain,
        email=args.email,
        email_file=args.file,
        method=args.method,
        threads=args.threads,
        delay=args.delay,
        max_delay=args.max_delay,
        proxy=args.proxy,
        timeout=args.timeout,
        teams_token=args.teams_token,
        cross_validate=args.cross_validate,
        recon_only=args.recon_only,
        no_probe=args.no_probe,
        probe_count=args.probe_count,
        output=args.output,
        valid_output=args.valid_output,
        verbose=args.verbose,
        fireprox=args.fireprox,
        fireprox_region=args.fireprox_region,
        aws_profile=args.aws_profile,
    )
