"""Provision one local demo reviewer credential."""
from resolveai.agent.session import Conversations
from resolveai.approvals.service import Approvals, ReviewDenied


if __name__ == "__main__":
    try:
        print(Approvals(Conversations()).setup_reviewer())
    except ReviewDenied as error:
        raise SystemExit(str(error)) from None
