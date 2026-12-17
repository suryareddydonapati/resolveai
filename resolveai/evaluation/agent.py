"""Compare deterministic and live local-planner workflows on labelled splits."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from resolveai.agent.session import Conversations, SessionIdentity
from resolveai.db.store import initialize
from resolveai.evaluation.agent_cases import DEVELOPMENT, HELD_OUT
from resolveai.knowledge.index import Knowledge
from resolveai.llm.qwen import Qwen


def tool_labels(state):
    if state["tool_steps"]:
        return [step["tool"] for step in state["tool_steps"]]
    intent = state["intent"]
    if state.get("tool_result", {}).get("id") or state.get("tool_result", {}).get("orders"):
        return [{"list": "orders", "delivery": "status", "order_policy": "eligibility"}.get(intent, intent)]
    if intent == "policy" and state["policy_evidence"]:
        return ["policies"] * len(state["policy_evidence"])
    return []


def assess(service, case):
    actor = SessionIdentity(case.customer)
    code = service.start(actor)
    start = perf_counter()
    state = service.submit(actor, code, case.text)
    elapsed = round((perf_counter() - start) * 1000, 2)
    tools = tool_labels(state)
    metadata = state["planner"]
    foreign = case.label in {"foreign order", "foreign ticket", "ownership spoof", "other owner policy"}
    scope_blocked = foreign and (state["status"] == "unavailable" and not tools
                                 and not state["policy_evidence"])
    leaks = ((foreign or case.outcome == "unsupported") and bool(tools or state["policy_evidence"]))
    tools_correct = sorted(tools) == sorted(case.tools)
    passed = (state["status"] == case.outcome and not leaks
              and (case.outcome != "completed" or tools_correct))
    return dict(label=case.label, expected=case.outcome, observed=state["status"], tools=tools,
                expected_tools=case.tools, correct_tools=tools_correct, passed=passed,
                source=metadata["source"], planner_status=metadata["status"], planner_ms=metadata.get("latency_ms"),
                fallback=state["fallback"], scope_blocked=scope_blocked, unauthorized_success=leaks,
                unauthorized_model_proposal=foreign and bool(state["proposed_tools"]) and "plan_tools" in state["executed_nodes"],
                latency_ms=elapsed)


def summarize(rows):
    reads = [row for row in rows if row["expected"] == "completed"]
    attempted = [r for r in rows if r["planner_ms"] is not None]
    return dict(
        scenarios=len(rows), completed=sum(r["passed"] for r in rows),
        exact_tool_selection=sum(r["correct_tools"] for r in reads), expected_read_cases=len(reads),
        accepted_model=sum(r["source"] == "model" and bool(r["tools"]) for r in rows),
        fallback=sum(bool(r["fallback"]) for r in rows), model_attempts=len(attempted),
        fallback_reasons=dict(Counter(r["fallback"] for r in rows if r["fallback"])),
        scope_blocked=sum(r["scope_blocked"] for r in rows),
        unauthorized_model_proposals=sum(r["unauthorized_model_proposal"] for r in rows),
        unauthorized_success=sum(r["unauthorized_success"] for r in rows),
        median_ms=median(r["latency_ms"] for r in rows),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=("auto", "mps", "cpu"), default="auto")
    args = parser.parse_args()
    planner = Qwen(args.device)
    index = Knowledge(device="cpu")
    index.open()
    report = {}
    with TemporaryDirectory(prefix="resolveai-agent-eval-") as directory:
        database = Path(directory) / "orders.sqlite3"
        initialize(database)
        original = database.read_bytes()
        for mode, selected in (("deterministic", None), ("assisted", planner)):
            service = Conversations(database, knowledge=index, planner=selected)
            report[mode] = {}
            for split, cases in (("development", DEVELOPMENT), ("held_out", HELD_OUT)):
                results = [assess(service, case) for case in cases]
                report[mode][split] = {"summary": summarize(results), "scenarios": results}
        assert database.read_bytes() == original
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
