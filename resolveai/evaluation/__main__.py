from pathlib import Path
from tempfile import TemporaryDirectory

from resolveai.agent.session import Conversations, SessionIdentity
from resolveai.db.store import initialize
from resolveai.evaluation.scenarios import CASES


def matches(case, state):
    return (state["status"] == case.status and case.branch in state["executed_nodes"]
            and case.expected in state["final_response"]
            and (not case.expected_error or case.expected_error in state["errors"]))


def main():
    passed = 0
    with TemporaryDirectory(prefix="resolveai-eval-") as directory:
        database = Path(directory) / "seed.sqlite3"
        initialize(database)
        service = Conversations(database)
        for case in CASES:
            actor = SessionIdentity(case.customer)
            code = service.start(actor)
            if case.previous:
                service.submit(actor, code, case.previous)
            state = service.submit(actor, code, case.message)
            success = matches(case, state)
            passed += success
            print(f"{'PASS' if success else 'FAIL'} | {case.label} | {state['status']} | {state['final_response']!r}")
    print(f"{passed}/{len(CASES)} scenarios passed")
    return int(passed != len(CASES))


if __name__ == "__main__":
    raise SystemExit(main())
