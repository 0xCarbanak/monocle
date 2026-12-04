```
                     _____
                   .'     '.
                  /  .-=-.  \
                 | (  C=C  ) |
                  \  '-=-'  /
                   '._____.'
                    /     \
                   /       \
                  /---M365--\
                      | |
                      | |
                      |_|

                  m o n o c l e
             M365 User Enumeration Tool
```

# monocle

Microsoft 365 user enumeration with smart infrastructure detection, false-positive mitigation, automatic method fallback, and AWS API Gateway IP rotation (FireProx) to avoid throttling.

## How it works

```
1. RECON      Detects domain type (Managed/Federated/ADFS), tenant name, tenant ID
2. PROBE      Tests each method with random bogus emails to catch false positives
3. ENUMERATE  Runs the validated method against the real email list
4. REPORT     Per-domain decision log showing which method was used and why
```

**Key features:**
- Multi-domain support — extracts all domains from the email list, runs independent pipelines
- ADFS/false-positive detection — probes with random bogus emails before trusting any method
- Automatic fallback — if a method is unreliable or throttled, falls back to the next validated one
- FireProx integration — route through AWS API Gateway so every request exits from a different IP
- Cross-validation — optionally confirm valid results with a second probed method

## Installation

```bash
git clone https://github.com/0xCarbanak/monocle.git
cd monocle
pip install -r requirements.txt
```

### Requirements

- Python 3.10+
- `requests` — HTTP client
- `rich` — colored terminal output
- `boto3` — AWS SDK (only needed for `--fireprox`)

### FireProx setup (optional, for IP rotation)

```bash
pip install boto3
aws configure
```

Your AWS IAM user needs `apigateway:*` permissions. Gateways are auto-created on start and auto-destroyed on exit. Cost: free tier covers 1M requests/month.

## Usage

The tool includes a `__main__.py` entry point, so you can run it as a Python module from the parent directory of the cloned repo:

```bash
# From the parent directory of the cloned repo
python -m monocle -f emails.txt
```

Or directly from within the repo:

```bash
python __main__.py -f emails.txt
```

```bash
# Multi-domain auto-detect (extracts domains from email list)
python -m monocle -f emails.txt

# Single email check
python -m monocle -e user@target.com

# Infrastructure recon only
python -m monocle -d target.com --recon-only

# Force a specific method
python -m monocle -f emails.txt -m onedrive

# Cross-validate valid results with a second method
python -m monocle -f emails.txt --cross-validate

# Save results
python -m monocle -f emails.txt -o results.json --valid-output valid.txt

# Route through AWS API Gateway (different IP per request)
python -m monocle -f emails.txt --fireprox

# Slow and stealthy
python -m monocle -f emails.txt --delay 1.5 -t 3
```

## Enumeration methods

| Method | Auth needed | Sign-in logs | Notes |
|---|---|---|---|
| `credential_type` | None | No | GetCredentialType API — fast, default for Managed domains |
| `onedrive` | None | No | SharePoint personal site probing — needs tenant name |
| `teams` | Bearer token | No | Teams external search — pass token via `--teams-token` |
| `autodiscover` | None | No | Autodiscover JSON endpoint |
| `activesync` | None | **Yes** | ActiveSync OPTIONS — last resort, generates logs |

Methods are auto-selected based on domain type (Managed vs Federated). Each method is validated with random bogus emails before use — if a method returns fake emails as valid (common with ADFS/federated domains), the tool detects it and falls back to the next one.

## Options

```
Target:
  -d, --domain          Target domain (auto-detected from email list)
  -e, --email           Single email to check
  -f, --file            Email list file (one per line, multi-domain supported)

Method:
  -m, --method          Force method: auto|credential_type|onedrive|teams|autodiscover|activesync
  --teams-token         Bearer token for Teams method

Performance:
  -t, --threads         Concurrent threads (default: 5)
  --delay               Base delay between requests in seconds (default: 0.3)
  --max-delay           Max backoff delay when throttled (default: 30)

Probing:
  --cross-validate      Confirm valid results with a second probed method
  --no-probe            Skip bogus email pre-test (not recommended)
  --probe-count         Random emails per probe (default: 10)

Network:
  --proxy               Proxy URL (e.g., socks5://127.0.0.1:1080)
  --timeout             HTTP timeout in seconds (default: 10)

FireProx:
  --fireprox            Route through AWS API Gateway (different IP per request)
  --fireprox-region     AWS region (default: us-east-1)
  --aws-profile         AWS CLI profile name

Output:
  -o, --output          JSON report file
  --valid-output        Save valid emails to txt file
  -v, --verbose         Show all results including invalid/unknown
  --recon-only          Only run infrastructure recon
```

## How the probe system works

Before running enumeration against real emails, the tool generates 10 random gibberish emails (e.g., `xkq93mzp7@target.com`) and tests them against the candidate method. If 3+ out of 10 come back as "valid", the method is flagged as unreliable and skipped — this catches ADFS false positives where federated domains return every email as valid through GetCredentialType.

This probe runs on every method before it touches real data, including throttle fallbacks and cross-validation methods.

## Throttle handling

When Microsoft rate-limits requests (IfExistsResult=2 or ThrottleStatus=1):

1. Detects consecutive throttles and queues affected emails
2. Waits 60 seconds, then retries at a slower pace (2s+ between requests)
3. If still throttled, probes fallback methods with bogus emails
4. Uses the first validated fallback for remaining emails
5. With `--fireprox`: each request gets a different AWS IP, largely avoiding throttling entirely

## Project structure

```
monocle/
├── __main__.py           Entry point
├── cli.py                CLI argument parsing
├── config.py             Constants, URLs, configuration
├── models.py             Data models and enums
├── runner.py             Main orchestrator (4-phase pipeline)
├── requirements.txt
├── core/
│   ├── confidence.py     Confidence scoring engine
│   ├── fireprox.py       AWS API Gateway IP rotation
│   ├── probe.py          Random email probe system
│   ├── session.py        HTTP session factory
│   └── throttle.py       Adaptive rate limiter
├── methods/
│   ├── base.py           Abstract method base class
│   ├── credential_type.py
│   ├── onedrive.py
│   ├── teams.py
│   ├── autodiscover.py
│   └── activesync.py
├── recon/
│   ├── userrealm.py      Domain type detection
│   ├── openid.py         Tenant ID extraction
│   └── tenant.py         Tenant name discovery
└── output/
    ├── console.py        Rich terminal output
    └── jsonfile.py       JSON report writer
```

## Disclaimer

This tool is intended for authorized security testing and red team engagements only. Only use against targets you have explicit permission to test. The authors are not responsible for misuse.
