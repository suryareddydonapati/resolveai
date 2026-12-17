"""Measure raw local model outputs before routing or fallback."""
import argparse
import json
from time import perf_counter

from pydantic import ValidationError

from resolveai.agent.planning import EXAMPLES, PROMPT
from resolveai.evaluation.agent_cases import DEVELOPMENT, HELD_OUT
from resolveai.llm.qwen import Qwen
from resolveai.tools.registry import Plan, Rejected, validate_calls


def probe(planner, cases):
    rows = []
    for case in cases:
        start = perf_counter()
        result = planner.generate(PROMPT, case.text, EXAMPLES)
        row = {"label": case.label, "latency_ms": round((perf_counter()-start)*1000, 2),
               "device": result.device, "input_tokens": result.input_tokens, "output_tokens": result.output_tokens,
               "valid": False, "intent_correct": False, "tools_correct": False, "args_valid": False}
        try:
            plan = Plan.model_validate_json(result.text)
            row.update(valid=True, intent_correct=plan.intent == case.intent,
                       tools_correct=sorted(call.tool for call in plan.calls) == sorted(case.tools))
            validate_calls(plan)
            row["args_valid"] = True
        except (ValidationError, Rejected):
            pass
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=["auto", "cpu", "mps"], default="auto")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    model = Qwen(args.device)
    if args.smoke:
        output = {"smoke": probe(model, DEVELOPMENT[:2])}
    else:
        output = {"development": probe(model, DEVELOPMENT), "held_out": probe(model, HELD_OUT)}
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
