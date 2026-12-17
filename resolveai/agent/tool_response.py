"""Grounded formatting for validated read results."""
from resolveai.tools.registry import MAX_CALLS


def compose_reads(steps, money):
    lines = []
    evidence = {}
    ranked = []
    outcomes = []
    latency = 0.0
    device = None
    for step in steps[:MAX_CALLS]:
        tool, data = step["tool"], step["result"]
        if tool == "orders":
            lines.append("\n".join(f"{o['id']} · {o['status']}" for o in data["orders"]) or "You have no orders.")
        elif tool == "tickets":
            lines.append("\n".join(f"{t['id']} · {t['order_id']} · {t['status']} · {t['subject']}"
                                   for t in data["tickets"]) or "You have no support tickets.")
        elif tool == "details":
            lines.append(f"{data['id']} was placed on {data['placed_on']}. Status is {data['status']}. "
                         f"Item total is {money(data['total_paise'])} {data['currency']}.")
        elif tool == "status":
            lines.append(f"{data['id']} is {data['status']}. Tracking and estimated delivery are unavailable.")
        elif tool == "total":
            lines.append(f"{data['id']} item total is {money(data['total_paise'])} {data['currency']}.")
        elif tool == "items":
            lines.append(f"{data['id']} items\n" + "\n".join(
                f"{i['quantity']} × {i['product']}" for i in data["items"]))
        else:
            outcomes.append(data["outcome"])
            ranked.extend(data["ranked"])
            latency += data["retrieval_ms"]
            device = data["device"] or device
            if tool == "eligibility":
                assessment = {
                    "ineligible": "The cited cancellation rule excludes this order status.",
                    "needs_human_review": "Staff must verify order-specific eligibility.",
                    "insufficient_evidence": "There is insufficient verified evidence to check eligibility.",
                }[data["assessment"]]
                lines.append(f"{data['id']} is {data['status']}. {assessment}")
            for p in data["evidence"]:
                evidence[f"{p['id']}@{p['version']}"] = p
    if evidence:
        lines.append("Synthetic policy excerpts")
        for p in evidence.values():
            lines.append(f"{p['title']} [{p['id']} v{p['version']}, effective {p['effective']}]\n{p['passage']}")
    outcome = next((name for name in ("conflict", "index_unavailable", "missing") if name in outcomes),
                   "verified" if outcomes else "not_requested")
    if outcome not in {"not_requested", "verified"}:
        lines.append("Verified policy evidence is unavailable for part of this request. "
                     "A human support representative can review it.")
    return "\n\n".join(lines), dict(
        policy_evidence=list(evidence.values()),
        policy_candidates=[{**p, "key": f"{p['id']}@{p['version']}"} for p in ranked],
        evidence_status=outcome, retrieval_ms=round(latency, 3) if outcomes else None, embedding_device=device,
    )
