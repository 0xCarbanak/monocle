from models import MethodName, MethodReliability, EmailStatus, MethodResult, MethodHealth

WEIGHTS = {
    MethodName.CREDENTIAL_TYPE: 0.6,
    MethodName.ONEDRIVE: 0.8,
    MethodName.TEAMS: 0.9,
    MethodName.AUTODISCOVER: 0.5,
    MethodName.ACTIVESYNC: 0.7,
}


def score(results: list[MethodResult], method_health: dict[MethodName, MethodHealth]) -> float:
    valid_methods = []
    invalid_methods = []

    for r in results:
        if r.status == EmailStatus.VALID:
            valid_methods.append(r.method)
        elif r.status == EmailStatus.INVALID:
            invalid_methods.append(r.method)

    if not valid_methods and not invalid_methods:
        return 0.0

    if not valid_methods:
        return 0.0

    def effective_weight(method: MethodName) -> float:
        w = WEIGHTS.get(method, 0.5)
        health = method_health.get(method)
        if health and health.reliability == MethodReliability.UNRELIABLE:
            w *= 0.3
        return w

    if invalid_methods and valid_methods:
        valid_w = sum(effective_weight(m) for m in valid_methods) / len(valid_methods)
        invalid_w = sum(effective_weight(m) for m in invalid_methods) / len(invalid_methods)
        if invalid_w >= valid_w:
            return 0.2
        return 0.4

    weights = [effective_weight(m) for m in valid_methods]
    avg = sum(weights) / len(weights)

    if len(valid_methods) == 1:
        return min(avg, 0.85)
    elif len(valid_methods) == 2:
        return min(avg * 1.15, 0.95)
    else:
        return min(avg * 1.2, 0.98)
