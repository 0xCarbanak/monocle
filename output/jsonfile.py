import json
import datetime

from models import ReconResult, EmailResult, MethodHealth, DomainSummary, EmailStatus


def write_json(
    path: str,
    recon_cache: dict[str, ReconResult],
    method_health: dict,
    results: dict[str, EmailResult],
    domain_summaries: list[DomainSummary] = None,
):
    valid = [r for r in results.values() if r.status == EmailStatus.VALID]
    invalid = [r for r in results.values() if r.status == EmailStatus.INVALID]
    unknown = [r for r in results.values()
               if r.status not in (EmailStatus.VALID, EmailStatus.INVALID)]

    domains_out = {}
    for domain, recon in recon_cache.items():
        domains_out[domain] = {
            "domain_type": recon.domain_type.value,
            "tenant_name": recon.tenant_name,
            "tenant_id": recon.tenant_id,
            "federation_url": recon.federation_url,
            "desktop_sso_enabled": recon.desktop_sso_enabled,
        }

    decisions_out = []
    for ds in (domain_summaries or []):
        decisions_out.append({
            "domain": ds.domain,
            "domain_type": ds.domain_type.value,
            "method_used": ds.method_used.value,
            "reason": ds.reason,
            "methods_skipped": ds.methods_skipped,
            "email_count": ds.email_count,
            "valid_count": ds.valid_count,
        })

    health_out = {}
    for key, h in method_health.items():
        method_key = h.method.value if isinstance(h, MethodHealth) else str(key)
        entry = {"reliability": h.reliability.value}
        if h.probe_result:
            entry["probe_valid_count"] = h.probe_result.valid_count
            entry["probe_total"] = h.probe_result.total
        else:
            entry["probe_valid_count"] = 0
            entry["probe_total"] = 0
        health_out[method_key] = entry

    results_out = []
    for r in results.values():
        methods = []
        for m in r.methods_tested:
            methods.append({
                "method": m.method.value,
                "status": m.status.value,
                "raw_code": m.raw_code,
            })
        results_out.append({
            "email": r.email,
            "status": r.status.value,
            "confidence": r.confidence,
            "methods": methods,
        })

    output = {
        "meta": {
            "tool": "monocle",
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "domains": list(recon_cache.keys()),
            "total_emails": len(results),
            "total_valid": len(valid),
            "total_invalid": len(invalid),
            "total_unknown": len(unknown),
        },
        "recon": domains_out,
        "decisions": decisions_out,
        "method_health": health_out,
        "results": results_out,
    }

    with open(path, "w") as f:
        json.dump(output, f, indent=2)
